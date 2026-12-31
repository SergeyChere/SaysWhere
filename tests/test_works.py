# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Cited works, against stand-ins of Crossref, doi.org, Europe PMC, PubMed Central, arXiv, DataCite, OpenAlex and Open Library on this computer: identifiers,
a paper's text, notices, made-up references, references without a title, and services that cannot be reached."""

import re
import threading
import time
import unittest
from unittest import mock
from urllib.parse import unquote_plus

from sayswhere.catalogues.questions import phrases, sent
from sayswhere.catalogues.records import in_words, without_tags
from sayswhere.catalogues.service import Service
from sayswhere.catalogues.works import Works
from sayswhere.files.xml import paper_text
from sayswhere.references.comparing.differences import differs, heavy
from sayswhere.references.reading.numbers import identifiers, link_of, mended, of_physics
from sayswhere.references.telling.doubts import slips, wrong_with
from sayswhere.references.telling.wording import near
from sayswhere.sources.cutting import cut
from sayswhere.text.marks import GAP, REF
from tests.sites import CONTACT, JATS, PREPRINTS, TEI, Services, record


class TextTests(unittest.TestCase):
    def test_identifiers(self):
        for entry, ids in (
            (
                "Smith J. Lancet 2020. https://doi.org/10.1016/S0140-6736(20)30183-5.",
                {"doi": "10.1016/s0140-6736(20)30183-5"},
            ),
            (
                "Doe J. Nature 2001 (doi:10.1038/35012345). PMID: 12345678; PMCID: PMC7654321",
                {"doi": "10.1038/35012345", "pmid": "12345678", "pmcid": "PMC7654321"},
            ),
            ("https://arxiv.org/abs/2104.12345v6", {"arxiv": "2104.12345"}),
            ("https://doi.org/10.48550/arXiv.2104.12345", {"arxiv": "2104.12345"}),
            ("https://pubmed.ncbi.nlm.nih.gov/31415926/", {"pmid": "31415926"}),
            ("A book of 2001, pages 10.1 to 12.", {}),
        ):
            self.assertEqual(identifiers(entry), ids)
        self.assertEqual(link_of({"pmcid": "PMC111"}), "https://pmc.ncbi.nlm.nih.gov/articles/PMC111/")

    def test_a_doi_in_an_address_or_with_more_behind_it(self):
        """Taken as it stands there it would not exist, and a right reference would be told as wrong."""
        for said in (
            "https://boats.example/doi/10.1000/pond.777/abstract",
            "https://boats.example/doi/full/10.1000/pond.777?scroll=top&needAccess=true",
            "https://boats.example/doi/pdf/10.1000/pond.777?download=true",
            "https://boats.example/article/10.1000/pond.777#Sec2",
            "https://boats.example/article/10.1000/pond.777/meta",
            "https://doi.org/10.1000%2Fpond.777",
            "doi:10.1000/pond.777.Epub 2021 Mar 29",
            "doi:10.1000/pond.777;PMID:",
            "doi:10.1000/pond.777PMID: ",
            "doi:10.1000/pond\u200b.777.",
            "https://doi.org/10.1000/pond.777.",
        ):
            self.assertEqual(identifiers(said).get("doi"), "10.1000/pond.777", said)
        for said, doi in (
            ("https://doi.org/10.1016/S0140-6736%2820%2930183-5", "10.1016/s0140-6736(20)30183-5"),
            ("doi:10.1007/978\u20133\u2013540\u20101234_5", "10.1007/978-3-540-1234_5"),
            (
                "doi:10.1002/(SICI)1097-0258(19980430)17:8<857::AID-SIM777>3.0.CO;2-E.",
                "10.1002/(sici)1097-0258(19980430)17:8<857::aid-sim777>3.0.co;2-e",
            ),
            (
                "10.1002/(SICI)1097(1998)17:8&lt;857::AID-SIM777&gt;3.0.CO;2-#",
                "10.1002/(sici)1097(1998)17:8<857::aid-sim777>3.0.co;2-#",
            ),
            (
                "doi: 10.1000/1520-0493(2001)129\u27e80569:BTAL\u27e92.0.CO;2",
                "10.1000/1520-0493(2001)129<0569:btal>2.0.co;2",
            ),
            ("10.1000/0012-9658(2001)082[0290:BOTP]2.0.CO;2, 2001.", "10.1000/0012-9658(2001)082[0290:botp]2.0.co;2"),
            ("https://www.biorxiv.org/content/10.1101/2020.01.02.123456v1.full.pdf", "10.1101/2020.01.02.123456"),
            ("doi:10.26434/chemrxiv-2021-abcde-v2", "10.26434/chemrxiv-2021-abcde-v2"),
            ("doi:10.21203/rs.3.rs-123456/v1", "10.21203/rs.3.rs-123456/v1"),
        ):
            self.assertEqual(identifiers(said).get("doi"), doi, said)

    def test_a_number_of_arxiv_that_stands_alone(self):
        """As particle physicists write it: in brackets, or at the end, with nothing to say what it is. A DOI may end so
        as well."""
        for said, number in (
            ("JHEP 10 (2021) 190, [2104.12345].", "2104.12345"),
            ("Phys. Lett. B 81 (2021) 13, [2104.12345v2]. [Erratum: Phys.Lett.B 81, 333 (2021)].", "2104.12345"),
            ("J. Ponds D74 (2006) 015007, [hep-ph/0603188].", "hep-ph/0603188"),
            ("2104.12345.", "2104.12345"),
            ("2104.12345 [hep-ph]", "2104.12345"),
            ("astro-ph/9903123", "astro-ph/9903123"),
            ("J. Ponds 5 (2010) 1999.12345.", None),
            ("J. Ponds 5, 2104.123 (2021).", None),
            ("doi:10.1000/film. 2104.12345.", None),
        ):
            self.assertEqual(
                identifiers(f"M. Lindqvist and Y. Brandt, Boats of the ponds, {said}").get("arxiv"), number, said
            )

    def test_numbers_that_a_line_has_cut(self):
        for said in (
            "ArXiv, abs/2405.02345, 2024.",
            "CoRR, abs/2405.02345, 2024.",
            "CoRR abs/2405.02345 (2024)",
            "arXiv, 2405.02345, 2024.",
            "arXiv preprint 2405.02345, 2024.",
            "arXiv preprint arXiv:2405.02345, 2024.",
        ):
            self.assertEqual(identifiers(f"Roe A. Sleep. {said}"), {"arxiv": "2405.02345"}, said)
        self.assertEqual(identifiers("Roe A. Sleep. arXiv, 2024. J Ponds 2023.1234:5"), {})
        for entry, ids in (
            ("Tarr R. A long walk. arXiv:math/ 0211159, 2002.", {"arxiv": "math/0211159"}),
            ("Roe A. Sleep. arXiv:2104. 12345 [cs]", {"arxiv": "2104.12345"}),
            ("Roe A. Sleep. doi: 10.48550/arXiv. 2104. 12345 .", {"arxiv": "2104.12345"}),
            ("Roe A. Sleep. URL https://arxiv.org/ abs/2104.12345", {"arxiv": "2104.12345"}),
            ("doi:10.48550/arXiv", {}),
        ):
            self.assertEqual(identifiers(entry), ids)
        for entry, doi, whole in (
            (
                "Bell J. Boards. Disc Math 2009. doi:10.1016/j.disc. 2007.12.043.",
                "10.1016/j.disc",
                "10.1016/j.disc.2007.12.043",
            ),
            ("doi: 10.1007/978-3- 540-1234_5, p. 7", "10.1007/978-3-", "10.1007/978-3-540-1234_5"),
            ("doi:10.1000/one. Accessed in May.", "10.1000/one", ""),
            ("doi:10.1000/one", "10.1000/one", ""),
            ("Roe A. Sleep. 2004.", "10.1000/one", ""),
        ):
            self.assertEqual(mended(entry, doi), whole, entry)

    def test_the_words_that_go_out(self):
        """No more than 400 characters: of a reference with a long list of authors the first of them and the title, not
        the list alone."""
        people = ", ".join(
            f"{first} {family}"
            for first in ("Ann", "Bo", "Cy", "Dee", "Eli")
            for family in ("Lindqvist", "Brandt", "Fernsby", "Ostrom", "Quist", "Berg")
        )
        said = sent(f"{people}, and Wei Zhou. Paper boats that cross a lake by themselves. J Ponds 2021;3:4-9.")
        self.assertTrue(
            said.startswith("Ann Lindqvist, Ann Brandt")
            and said.endswith("\u2026 Paper boats that cross a lake by themselves. J Ponds 2021;3:4-9.")
            and len(said) <= 400,
            said,
        )
        self.assertEqual(sent("Roe A.  Paper boats.\nJ Ponds 2021."), "Roe A. Paper boats. J Ponds 2021.")
        self.assertEqual(
            (phrases("Paper boats of the north"), phrases("Paper boats that cross a lake by themselves")),
            (
                ["Paper boats of the north"],
                ["Paper boats that cross a lake by themselves", "Paper boats that cross", "a lake by themselves"],
            ),
        )
        self.assertEqual(
            (phrases("Let\u2019s cross the lake"), phrases("A lake isn't a pond for paper boats")),
            (["cross the lake"], ["a pond for paper boats"]),
        )

    def test_a_papers_text(self):
        """The numbers of references and the formulas go, and a gap stands where each was; the name of a table stays."""
        title, text = paper_text(JATS.encode())
        self.assertEqual(title, "Aspirin and stroke: a trial")
        self.assertIn(
            f"by a fifth over five years{REF}. Bleeding was more common in the aspirin group{REF}, see Table 2.", text
        )
        self.assertIn(f"The dose was{GAP} x{GAP} a day.", text)
        self.assertTrue(text.startswith("We tested aspirin in 1,200 adults.\n\nResults\n\nDaily aspirin"))
        for absent in ("not text", "An older trial", "A journal"):
            self.assertNotIn(absent, text)
        reviews = JATS.replace(
            "</article>",
            "<sub-article><front-stub><article-title>A review</article-title></front-stub><body><p>The trial is "
            "badly told, says who has read it.</p></body></sub-article>"
            "<response><body><p>We have told it anew.</p></body></response></article>",
        )
        self.assertEqual(paper_text(reviews.encode()), (title, text))  # what reviewers said is not what the paper says
        typed = (
            b'<?xml version="1.0"?><!DOCTYPE article PUBLIC "-//NLM//DTD JATS v1.2//EN" "JATS.dtd">'
            b"<article><body><p>Fish &amp; chips cost 5&nbsp;&euro;, a &beta;-test &unknown; said.</p></body></article>"
        )
        self.assertEqual(paper_text(typed)[1], "Fish & chips cost 5 \u20ac, a β-test said.")  # named characters
        powers = (
            "<article><body><p>We gave 5 \u00d7 10<sup>5</sup> cells per m<sup>2</sup> in "
            "8<sup><italic>n</italic></sup> ways<sup>{}</sup>.</p></body></article>"
        )
        self.assertEqual(
            paper_text(powers.format('<xref ref-type="bibr">12</xref>').encode())[1],
            f"We gave 5 \u00d7 10{GAP}^5{GAP} cells per m{GAP}^2{GAP} in 8{GAP}^n{GAP} ways{REF}.",
        )
        # a paper that does not mark its references
        self.assertIn(f"ways{REF}.", paper_text(powers.format("12").encode())[1])
        self.assertEqual(
            without_tags("About 10<sup>5</sup> cells, the 5<jats:sup>th</jats:sup> time."),
            f"About 10{GAP}^5{GAP} cells, the 5th time.",
        )
        # as Europe PMC writes
        self.assertEqual(
            without_tags("<h4>Aim</h4>  To help. <h4>Methods</h4>  We <i>asked</i>. "),
            "Aim\n\nTo help.\n\nMethods\n\nWe asked.",
        )

    def test_a_box_inside_a_paragraph(self):
        """PubMed Central puts a box, a list or a longer quotation inside the paragraph beside which it stands: its
        headings and its paragraphs are none of that paragraph's sentences."""
        box = (
            "<boxed-text><sec><title>Research in short</title><sec><title>What was known</title><p>A study<xref "
            "ref-type='bibr'>3</xref> has claimed it.</p></sec>"
            "<sec><title>What this study adds</title><p>It is so in <italic>five</italic> "
            "towns.</p></sec></sec></boxed-text>"
        )
        points = (
            "<list><list-item><p>Who walks lives longer.</p></list-item><list-item><p>Who sits does "
            "not.</p></list-item></list>"
        )
        for inside, said in (
            (f"<p>{box}</p>", []),
            (f"<p>We asked in five towns. {box} They told us.</p>", ["We asked in five towns.", "They told us."]),
            (box, []),
        ):
            want = [
                *said[:1],
                "Research in short",
                "What was known",
                f"A study{REF} has claimed it.",
                "What this study adds",
                "It is so in five towns.",
                *said[1:],
            ]
            self.assertEqual(
                paper_text(f"<article><body><sec>{inside}</sec></body></article>".encode())[1].split("\n\n"), want
            )
        listed = paper_text(
            f"<article><body><sec><p>We found two things: {points}</p></sec></body></article>".encode()
        )[1]
        self.assertEqual(
            [one["text"] for one in cut(listed)],
            ["We found two things:", "Who walks lives longer.", "Who sits does not."],
        )

    def test_formulas(self):
        def maths(inside):
            return f'<math xmlns="http://www.w3.org/1998/Math/MathML"><mrow>{inside}</mrow></math>'

        for inside, said in (
            (maths("<mi>p</mi><mo>&lt;</mo><mn>0.05</mn>"), "p<0.05"),
            (maths("<msup><mi>n</mi><mn>2</mn></msup>"), "n^2"),
            (maths("<mfrac><mn>1</mn><mn>2</mn></mfrac><mo>\u2062</mo><mi>n</mi>"), "1/2n"),
            (maths("<msup><mn>2</mn><mrow><mi>n</mi><mo>-</mo><mn>1</mn></mrow></msup>"), "2^(n-1)"),
            (maths("<mi>n</mi><mi>log</mi><mi>n</mi>"), "n log n"),
            (maths("<munderover><mo>\u2211</mo><mi>i</mi><mi>n</mi></munderover>"), "\u2026"),
            (
                "<tex-math>\\documentclass[12pt]{minimal} \\usepackage{amsmath} \\begin{document}$$p\\leq "
                "0.05$$\\end{document}</tex-math>" + maths("<mi>x</mi>"),
                "p\u22640.05",
            ),
            ("<italic>x</italic> = 3", "x=3"),
            ("<graphic/>", "\u2026"),
        ):
            for name in ("inline-formula", "disp-formula"):
                xml = f"<article><body><p>It was <{name}>{inside}</{name}> there.</p></body></article>"
                self.assertEqual(paper_text(xml.encode())[1], f"It was{GAP} {said}{GAP} there.", xml)

    def test_a_paper_out_of_a_pdf(self):
        """In TEI, as GROBID writes it: it marks the sentences, and leaves out the space between two of them. An older
        one is in small letters, inside a page of HTML."""
        said = (
            f"We asked who walks.\n\nResults\n\nWalking for half an hour a day helped many people to recover their speech{REF}, as Poe{REF} had said, see Figure 2. "
            f"They were asked in Lyon{REF}. Nobody was asked twice."
        )
        self.assertEqual(paper_text(TEI.encode()), ("A study whose open copy is a file", said))
        older = re.sub(r"</?\w+", lambda m: m.group().lower(), TEI.split("?>", 1)[1])
        self.assertEqual(paper_text(f"<html><body>{older}</body></html>".encode())[1], said)

    def test_the_title_of_a_record(self):
        """What is left in it of HTML and of LaTeX says nothing: "its title has \u201cmathcal\u201d as well"."""
        for given, title in (
            ("&lt;title&gt;Boats of paper&lt;/title&gt;", "Boats of paper"),
            ("Boats &amp;amp; Ponds", "Boats & Ponds"),
            ("The boats of<i>E. coli</i>in ponds", "The boats of E. coli in ponds"),
            ("Boats of n&lt;sup&gt;&amp;#x00BD;&lt;/sup&gt; metres", "Boats of n\u00bd metres"),
            ("Boats on H<sub>2</sub>O<sup>1</sup>", "Boats on H2O1"),
            ("An $\\mathcal{O}$-boat of $\\sqrt{n}$ metres", "An O -boat of n metres"),
            ("$\\log n$ boats", "log n boats"),
            ("de Rham-&thinspace;Witt", "de Rham- Witt"),
            ("\\square u+u_t=|u|^{1+\\varepsilon} on $H^2$", "u+ut=|u|^ 1+ε on H2"),
            ("a file_name", "a file_name"),
            ("Boats of $$\\upgamma \\upgamma b\\overline{b}$$ and \\(\\Lambda_b\\)", "Boats of γ γ b b and Λb"),
            (
                "Boats in\n$$\\gamma WW^*$$\nγ\n<mi>W</mi>\nW\n\u2217 and\n$$pp$$\npp ponds at $$\\sqrt{s}$$ s "
                "$$=13$$ = 13 TeV",
                "Boats in γ W W \u2217 and pp ponds at s = 13 TeV",
            ),
            ("The $s$ ships", "The s ships"),
            ("Boats with p < 0.05 and n > 7", "Boats with p < 0.05 and n > 7"),
            ("TNF-$\\alpha$ boats", "TNF- α boats"),
        ):
            self.assertEqual(in_words(given), title, given)


class WorksTests(unittest.TestCase):
    def setUp(self):
        self.services = Services()
        self.addCleanup(self.services.close)
        self.works = self.services.works()

    def resolved(self, entry: str, titled: bool = False) -> dict:
        return self.works.resolve(identifiers(entry), entry, titled)

    def test_notices(self):
        retracted, again, corrected = (
            self.resolved(f"Roe. doi:10.1000/{doi}") for doi in ("retracted", "reinstated", "closed")
        )
        self.assertEqual(
            (retracted["retracted"], retracted["notices"]),
            (
                True,
                [
                    {
                        "type": "retraction",
                        "label": "Retraction",
                        "date": "2019-07-26",
                        "url": "https://doi.org/10.1000/notice",
                    }
                ],
            ),
        )
        self.assertEqual(
            (again["retracted"], [n["type"] for n in again["notices"]]), (False, ["retraction", "reinstatement"])
        )
        self.assertEqual((corrected["retracted"], [n["type"] for n in corrected["notices"]]), (False, ["correction"]))
        self.assertTrue(all(CONTACT in agent and "SaysWhere/" in agent for _, _, agent in self.services.hits))
        self.assertTrue(
            any("mailto=tests%40example.org" in path for path in self.services.paths() if path.startswith("/crossref"))
        )

    def test_references_that_are_not_what_they_say(self):
        """A DOI that does not exist, another work's DOI and a real title stretched are not "found"; a genuine reference
        is, also with a DOI of another agency than Crossref, a shortened title, or no title at all."""
        for entry in (
            "Peto R. Aspirin and stroke: a trial. J Neurol 2018. doi:10.1000/good",
            "Peto R, et al. Aspirin and stroke: a trial. J Neurol 2018;5:1-9.",
            "Peto R. Aspirin. J Neurol 2018. doi:10.1000/good",
            "R. Peto, J. Neurol. 5, 1 (2018), doi:10.1000/good",
            "Lee A. Stroke scans, a data set. Zenodo 2022. doi:10.5281/zenodo.123456",
        ):
            work = self.resolved(entry)
            self.assertTrue(work["found"] and not work.get("other"), entry)
        for entry, why in (
            ("Fabricated A. Low-dose aspirin equals high dose. Lancet 2021. doi:10.9999/no-such-2021", "no such DOI"),
            (
                "Ghost D. Aspirin and stroke in outer space: a randomised trial. Radiology 2023;301:12-19.",
                "not at Crossref, arXiv, Europe PMC or Open Library",
            ),
            (
                "Phantom E. Sleep doubles the speed of recovery. Neurology 2020;95:1-9.",
                "not at Crossref, arXiv, Europe PMC or Open Library",
            ),
        ):
            work = self.resolved(entry)
            self.assertEqual((work["found"], work.get("why")), (False, why), entry)
        other = self.resolved(
            "Nobody C. Exercise halves recurrent stroke: a cohort study. Stroke 2022. doi:10.1000/barley"
        )
        self.assertEqual(
            (other["found"], other.get("other"), other["title"]),
            (True, True, "Soil acidity and the growth of barley in northern Finland"),
        )

    def test_before_a_doi_is_said_not_to_exist(self):
        """A line may have cut it: what stands behind the space is tried with it, and only then is anything said."""
        self.services.known["10.1000/film.2007.12.043"] = record("Families on the screen of a small town", "Lee", 2007)
        cut = self.resolved(
            "Lee A. Families on the screen of a small town. J Neurol 2007. doi:10.1000/film. 2007.12.043."
        )
        self.assertEqual(
            (cut["found"], cut["ids"], cut["title"]),
            (True, {"doi": "10.1000/film.2007.12.043"}, "Families on the screen of a small town"),
        )
        # what is left of it may be another work's
        self.services.known["10.1000/film"] = record("Something else that is about horses", "Roe", 1990)
        self.assertFalse(
            self.resolved(
                "Lee A. Families on the screen of a small town. J Neurol 2007. doi:10.1000/film. 2007.12.043."
            ).get("other")
        )

    def test_a_number_in_the_address_of_a_file(self):
        """The address goes on behind the DOI, with numbers of its own. The DOI alone is asked for before it is said
        that there is none."""
        entry = (
            "Peto R. Aspirin and stroke: a trial. J Neurol 2018;5:1-9. "
            "https://pubs.example.org/j/article-pdf/doi/10.1000/good/13972503/132503_1_online.pdf"
        )
        work = self.resolved(entry)
        self.assertEqual(
            (work["found"], work["ids"], work["link"]), (True, {"doi": "10.1000/good"}, "https://doi.org/10.1000/good")
        )
        work = self.resolved(
            entry.replace("Peto R. Aspirin and stroke: a trial", "Roe A. The weather of the ponds in the north")
        )
        self.assertEqual((work["found"], work["why"]), (False, "no such DOI"))

    def test_two_dashes_in_a_number(self):
        """Somebody has written them for LaTeX, which makes one longer dash of them."""
        self.services.known["10.1000/2307-0919.1014"] = record(
            "Boats of the ponds: a model in its context", "Lindqvist", 2011
        )
        work = self.resolved(
            "Lindqvist M. Boats of the ponds: a model in its context. J Ponds 2011;2:1. "
            "https://doi.org/10.1000/2307--0919.1014."
        )
        self.assertEqual((work["found"], work["ids"]), (True, {"doi": "10.1000/2307-0919.1014"}))

    def test_a_number_alone_describes_no_work(self):
        """An address or a number, with the day when it was seen at most, says nothing that could speak against the
        work; a name with a journal does."""
        for entry in (
            "https://doi.org/10.1000/barley",
            "http://dx.doi.org/10.1000/barley",
            "doi:10.1000/barley",
            "10.1000/barley",
            "[3] https://doi.org/10.1000/barley.",
            "Available from: https://doi.org/10.1000/barley (accessed 12 May 2023).",
            "https://doi.org/10.1000/barley. Accessed March 5, 2021",
            "https://doi.org/10.1000/barley; May 2021.",
            "Virtanen. https://doi.org/10.1000/barley",
            "https://www.agronomy.example/articles/soils/north/10.1000/barley",
        ):
            work = self.resolved(entry)
            self.assertEqual((work["title"][:12], work["other"]), ("Soil acidity", False), entry)
        for entry in (
            "Smith J. J Neurol 2018;5:1-9. https://doi.org/10.1000/barley",
            "Smith J. Aspirin and stroke in older adults. 2018. Available from: https://doi.org/10.1000/barley "
            "(accessed 12 May 2023).",
        ):
            self.assertTrue(self.resolved(entry)["other"], entry)
        self.services.hits.clear()
        self.assertEqual(
            self.resolved("Peto R. Aspirin and stroke: a trial. doi:10.1000/good. 2018;5:1-9.")["ids"],
            {"doi": "10.1000/good"},
        )
        self.assertEqual(len(self.services.hits), 1)  # a number that is right is asked for once
        self.assertEqual(self.resolved("Nobody N. A paper. doi:10.9999/no-such. 2021;5:1-9.")["why"], "no such DOI")

    def test_a_chapter(self):
        """Crossref has the titles of chapters with their numbers, which nobody cites."""
        self.services.known["10.1000/chapter"] = record(
            "Chapter 7. Proof Complexity and SAT Solving", "Buss", 2021, "Handbook", "Handbook", "336", "233-350"
        )
        self.assertEqual(
            self.resolved(
                "Buss S., Nordstrom J. Proof complexity and SAT solving. Handbook of Satisfiability, IOS Press, "
                "2021, 233-350."
            )["ids"].get("doi"),
            "10.1000/chapter",
        )

    def test_a_second_source(self):
        """What Crossref does not have is looked for at OpenAlex, with a key, before it is said to be found nowhere."""
        book, data = (
            "Bridge M. A handbook of rivers and their bridges. Oslo Press; 1987.",
            "River O. Counts of the rivers of the north. Zenodo; 2021.",
        )
        self.assertEqual(
            (self.resolved(book)["why"], [path for path in self.services.paths() if path.startswith("/openalex")]),
            ("not at Crossref, arXiv, Europe PMC or Open Library", []),
        )
        self.works.openalex_key = "a-key"
        found = self.resolved(book)
        self.assertEqual(
            [found[k] for k in ("found", "ids", "title", "author", "year", "link", "openalex")],
            [
                True,
                {},
                "A handbook of rivers and their bridges",
                "Bridge",
                1987,
                "https://library.example.org/rivers",
                "W77",
            ],
        )
        self.assertEqual(
            (self.resolved(data)["ids"], self.resolved(data)["found"]), ({"doi": "10.5281/zenodo.77"}, True)
        )
        for entry in (
            "Lake M. A handbook of rivers and their bridges. Oslo Press; 1987.",
            "Bridge M. A handbook of rivers and their bridges, volume two, on lakes. Oslo Press; 1999.",
        ):
            self.assertEqual(
                (self.resolved(entry)["found"], self.resolved(entry)["why"]),
                (False, "not at Crossref, arXiv, OpenAlex, Europe PMC or Open Library"),
                entry,
            )
        # a word is no title to search for
        self.assertEqual(self.resolved("Bridge M. Rivers. 1987.")["why"], "not at Crossref")
        self.services.failing = {"/openalex/": [500] * 9}
        work = self.resolved(book)  # what did not answer is not among those that do not have it
        self.assertEqual(
            (work["why"], work["missed"], work["unreached"]),
            ("not at Crossref, arXiv, Europe PMC or Open Library", ["OpenAlex"], ""),
        )

    def test_a_paper_that_only_arxiv_has(self):
        """It is found by its title, also where a word of it is wrong; and arXiv is asked once, for it tells the
        abstract as well."""
        right = (
            "Mira Lindqvist, Yuki Brandt, Otto Fernsby, Pilar Quist, and Ravi Ostrom. Paper boats that cross a lake "
            "by themselves. In ICLR, 2023."
        )
        work = self.works.known({}, right)
        self.assertEqual(
            (work["found"], work["ids"], work["by"], work["year"], work["people"][:2], work["abstract"]),
            (
                True,
                {"arxiv": "2201.00077"},
                "title",
                2022,
                ["Mira Lindqvist", "Yuki Brandt"],
                "We made them and we watched them.",
            ),
        )
        self.assertEqual(
            (differs(work["differs"]), sum(path.startswith("/arxiv") for path in self.services.paths())), (False, 1)
        )
        near = self.resolved(right.replace("a lake", "a river"))["near"]
        self.assertEqual(
            (near["at"], near["take"], near["differs"]["title"], near["more"]),
            ("arXiv", "arXiv:2201.00077", [["lake", "river"]], 2),
        )
        # half of the names are enough
        self.assertEqual(
            self.resolved(right.replace("Mira Lindqvist", "Mira Lindqvst"))["ids"], {"arxiv": "2201.00077"}
        )
        # a preprint is printed up to five years later
        self.assertEqual(self.resolved(right.replace("2023", "2027"))["found"], True)
        self.assertEqual(self.resolved(right.replace("2023", "2029"))["found"], False)

    def test_a_number_of_arxiv_is_no_year(self):
        """ "arXiv:1912.00055" is of 2019. A reference that gives the people and the number alone was said to lead to
        another work."""
        for entry in ("A. Berg and W. Zhou, [arXiv:1912.00055 [cs.SD]].", "Berg A, Zhou W. arXiv:1912.00055."):
            work = self.works.known(identifiers(entry), entry)
            self.assertEqual(
                (work["title"], work["other"]),
                ("Counting the sleeping birds of a city with a microphone", False),
                entry,
            )
        self.assertTrue(
            self.works.known({"arxiv": "1912.00055"}, "P. Quist and O. Fernsby, [arXiv:1912.00055 [cs.SD]].")["other"]
        )

    def test_when_arxiv_does_not_answer(self):
        """DataCite keeps the DOIs of all its papers, and is asked in its place: for a title, for people, for a number.
        What it does not have says nothing, and where it does not answer either, the reference is not fully checked."""
        right = (
            "Mira Lindqvist, Yuki Brandt, Otto Fernsby, Pilar Quist, and Ravi Ostrom. Paper boats that cross a lake "
            "by themselves. In ICLR, 2023."
        )
        renamed = (
            "Mira Lindqvist, Yuki Brandt, and Otto Fernsby. Boats of paper that swim over the lake by themselves. In "
            "ICLR, 2023."
        )
        self.services.failing = {"/arxiv": [503] * 99}
        work = self.works.known({}, right)
        self.assertEqual(
            (
                work["found"],
                work["ids"],
                work["year"],
                work["people"][:2],
                work["abstract"],
                differs(work["differs"]),
                work.get("missed"),
            ),
            (
                True,
                {"arxiv": "2201.00077"},
                2022,
                ["Lindqvist, Mira", "Brandt, Yuki"],
                "We made them and we watched them.",
                False,
                None,
            ),
        )
        self.assertEqual(self.resolved(renamed).get("near", {}).get("take"), "arXiv:2201.00077")
        work = self.works.known(
            {"arxiv": "2201.00077"},
            "Lindqvist M, Zhou W, Berg H. Paper boats that cross a lake by themselves. arXiv:2201.00077",
        )
        self.assertEqual((work["differs"]["others"], work["unreached"]), (["Zhou W", "Berg H"], ""))
        self.assertEqual(
            self.works.known({"arxiv": "2612.99999"}, "Roe A. A paper of today. arXiv:2612.99999")["unreached"][:5],
            "arXiv",
        )
        self.services.failing["/datacite"] = [500] * 99
        self.works.wake()
        self.assertEqual((self.resolved(right)["found"], self.resolved(right)["missed"]), (False, ["arXiv"]))

    def test_a_paper_that_only_europe_pmc_has(self):
        """It gives the newest papers first, and many of them end like this one."""
        self.services.medline = [
            {"title": f"{what} in the life of ponds.", "authorString": who, "pubYear": year, "pmid": pmid}
            for what, who, year, pmid in (
                ("The role of paper boats", "Lindqvist M, Brandt Y.", "2012", "12000001"),
                *((f"New frog number {n}", "Fox C.", "2026", f"3600000{n}") for n in range(6)),
            )
        ]
        work = self.resolved(
            "Lindqvist M, Brandt Y. The role of paper boats in the life of ponds. J Ponds 2012;31:184-95."
        )
        self.assertEqual((work["found"], work["ids"], differs(work["differs"])), (True, {"pmid": "12000001"}, False))
        # no whole title, and a word of its first half is wrong
        near = self.resolved(
            "Lindqvist M, Brandt Y. The role of glass boats in the life of ponds. J Ponds 2012;31:184-95."
        )
        self.assertEqual((near["found"], near.get("near")), (False, None))

    def test_a_paper_that_only_its_people_find(self):
        """No phrase of its title is found, for a word is cut there in another way; that the same people have signed it
        does find it, and then it is the work itself, not one that is like it."""
        work = self.resolved(
            "Mira Lindqvist, Yuki Brandt, Otto Fernsby, Pilar Quist, and Ravi Ostrom. Paperboats that cross a "
            "lake by them-selves. 2022."
        )
        self.assertEqual(
            (work["found"], work["ids"], work.get("near"), differs(work["differs"])),
            (True, {"arxiv": "2201.00077"}, None, False),
        )

    def test_a_paper_that_was_renamed(self):
        """Its title has hardly a word of the old one in its place, so no phrase finds it: the people who signed it do,
        two of them at least, or the only one with both his names. Nobody is asked for whom a reference does not name.
        """
        old = (
            "Mira Lindqvist, Yuki Brandt, and Otto Fernsby. Boats of paper that swim over the lake by themselves. In "
            "ICLR, 2023."
        )
        work = self.resolved(old)
        self.assertEqual(
            (work["found"], work["near"]["take"], work["near"]["at"], work["near"]["differs"]["met"]),
            (False, "arXiv:2201.00077", "arXiv", 3),
        )
        self.assertTrue(any('(au:"lindqvist" AND au:"brandt")' in unquote_plus(path) for path in self.services.paths()))
        before = len(self.services.hits)
        self.assertNotIn(
            "near",
            self.resolved(
                old.replace("Mira Lindqvist, Yuki Brandt, and Otto Fernsby", "Mira Zhou, Yuki Berg, and Otto Xu")
            ),
        )
        self.assertNotIn(
            "near", self.resolved("Ponds Consortium. Boats of paper that swim over the lake by themselves. 2023.")
        )
        self.assertEqual(sum("au%3A" in path for path in self.services.paths()[before:]), 1)

    def test_who_else_cites_what_nobody_has(self):
        """The papers in whose lists Europe PMC finds the title: how many, and the oldest. If it can be read, its list
        tells who signs the work there. A title of a few words is a part of many, and of what is found nobody else is
        asked."""
        said, title = (
            "Mira Lindqvist and Yuki Brandt. The boats that nobody has written of. In Ponds of the North, 2019.",
            "The boats that nobody has written of",
        )
        listed_ = "<article><body><p>Boats [1].</p></body><back><ref-list>{}</ref-list></back></article>".format
        marked = (
            "<ref><element-citation><person-group person-group-type='author'><name><surname>{}</surname><given-names>"
            "M.</given-names></name><name><surname>{}</surname><given-names>Y.</given-names></name></person-group><ar"
            "ticle-title>The boats that nobody has written "
            "of</article-title><year>2019</year></element-citation></ref>"
        ).format
        oldest = {
            "title": "A history of ponds.",
            "authorString": "Fox C, Hill G.",
            "pubYear": "2020",
            "firstPublicationDate": "2020-05-01",
            "doi": "10.1000/ponds",
        }
        self.services.known["10.1000/ponds"] = record("A history of ponds", "Fox", 2020)
        number = f"PMC{list(self.services.known).index('10.1000/ponds') + 1}11"
        self.assertNotIn("cited", self.resolved(said))
        self.services.citing[title] = [
            oldest,
            {**oldest, "title": "Another one.", "firstPublicationDate": "2024-01-01"},
        ]
        cited = self.resolved(said)["cited"]
        self.assertEqual(
            (cited["papers"], cited["since"], cited["title"], cited["people"], cited["link"], "said" in cited),
            (2, "2020-05-01", "A history of ponds", ["Fox, C", "Hill, G"], "https://doi.org/10.1000/ponds", False),
        )
        self.services.citing[title] = [{**oldest, "pmcid": number}]
        for entry, signed, told in (
            (marked("Lindqvist", "Brandt"), None, "Lindqvist M, Brandt Y. The boats that nobody has written of. 2019."),
            (
                marked("Zhou", "Berg"),
                ["Zhou, M.", "Berg, Y."],
                "Zhou M, Berg Y. The boats that nobody has written of. 2019.",
            ),
            (
                f"<ref><mixed-citation>Lindqvist, M. et al. {title}. Ponds of the North (2019).</mixed-citation></ref>",
                None,
                f"Lindqvist, M. et al. {title}. Ponds of the North (2019).",
            ),
        ):
            self.services.full["10.1000/ponds"] = listed_(entry)
            cited = self.resolved(said)["cited"]
            self.assertEqual((cited["said"], cited.get("signed")), (told, signed), entry)
        self.services.citing["Boats of ice"] = [oldest]
        self.assertNotIn(
            "cited", self.resolved("Mira Lindqvist and Yuki Brandt. Boats of ice. In Ponds of the North, 2019.")
        )
        self.assertNotIn(
            "cited",
            self.resolved(
                "Mira Lindqvist, Yuki Brandt, Otto Fernsby, Pilar Quist, and Ravi Ostrom. Paper boats that cross "
                "a lake by themselves. In ICLR, 2023."
            ),
        )

    def test_other_authors(self):
        """The title of a real paper with other people beside its first author: it is the paper that is meant, however
        it is found, and what differs is told."""
        self.services.known["10.1000/ponds"] = {
            **record("Glass boats on a frozen pond", "Lindqvist", 2021),
            "author": [
                {"family": "Lindqvist", "given": "Mira"},
                {"family": "Brandt", "given": "Yuki"},
                {"family": "Ostrom", "given": "Ravi"},
            ],
        }
        for entry in (
            "Lindqvist M, Zhou W, Berg H. Glass boats on a frozen pond. J Neurol 2021;5:1-9.",
            "Lindqvist M, Zhou W, Berg H. Glass boats on a frozen pond. J Neurol 2021;5:1-9. doi:10.1000/ponds",
        ):
            work = self.resolved(entry)
            self.assertEqual(
                (work["found"], work["ids"]["doi"], work["differs"]["others"], heavy(work["differs"]), work["people"]),
                (
                    True,
                    "10.1000/ponds",
                    ["Zhou W", "Berg H"],
                    True,
                    ["Lindqvist, Mira", "Brandt, Yuki", "Ostrom, Ravi"],
                ),
                entry,
            )
        work = self.works.known(
            {"arxiv": "2201.00077"},
            "Lindqvist M, Zhou W, Berg H. Paper boats that cross a lake by themselves. arXiv:2201.00077",
        )
        self.assertEqual((work["differs"]["others"], work.get("other")), (["Zhou W", "Berg H"], False))

    def test_mistakes_in_a_title_and_in_names(self):
        """The paper is known by its letters, though hardly a word is as it should be, and is offered; it is not taken
        before the person says so. Words that a PDF has torn are no mistakes. If the five likest works of all years are
        others, it is among the fifty of its own."""
        self.services.known["10.1000/right"] = {
            **record(
                "Paper boats and the ice that they cross in the night",
                "",
                2021,
                "Journal of Ponds",
                "J Ponds",
                "3",
                "4-9",
            ),
            "author": [{"family": "Lindqvist", "given": "Mira"}, {"family": "Brandt", "given": "Yuki"}],
        }
        for more in (
            {},
            {
                f"10.1000/{n}": record(f"Of those that cross the pond, and the boats in it, part {n}", "Fox", 2001 + n)
                for n in range(9)
            },
        ):
            self.services.known.update(more)
            work = self.resolved(
                "Lindqist M, Brant Y. Papr boats and the ise that thye corss in the nihgt. J Ponds 2021;3:4-9."
            )
            near = work["near"]
            self.assertEqual(
                (work["found"], near["take"], near["misspelt"], near["differs"]),
                (
                    False,
                    "10.1000/right",
                    True,
                    {
                        "title": [
                            [
                                "Paper boats and the ice that they cross in the night",
                                "Papr boats and the ise that thye corss in the nihgt",
                            ]
                        ],
                        "spelt": ["Lindqist M", "Brant Y"],
                        "written": ["Lindqvist, Mira", "Brandt, Yuki"],
                        "met": 2,
                        "of": 2,
                    },
                ),
            )
            torn = self.resolved(
                "Lindqvist M, Brandt Y. Pa per bo ats and th e ice that they cr oss in the ni ght. J Ponds 2021;3:4-9."
            )
            self.assertEqual((torn["ids"], differs(torn["differs"])), ({"doi": "10.1000/right"}, False))
            # and other people
            self.assertEqual(
                self.resolved(
                    "Zhou W, Berg H. Papr boats and the ise that thye corss in the nihgt. J Ponds 2021;3:4-9."
                )["near"]["differs"]["met"],
                0,
            )
            # another paper of theirs
            self.assertFalse(
                self.resolved(
                    "Lindqvist M, Brandt Y. Glass boats and the wind that they meet in the night. J Ponds 2021;3:4-9."
                )
                .get("near", {})
                .get("misspelt")
            )
        # a few words, and one person, who has signed it alone
        self.services.known["10.1000/short"] = record(
            "The sleep of glass frogs", "Ostrom", 1971, "Frogs", "Frogs", "65", "682-93"
        )
        self.assertEqual(
            self.resolved("Ostrm R. The slep of galss frgos. Frogs 1971;65:682-93.")["near"]["take"], "10.1000/short"
        )
        self.assertNotIn("near", self.resolved("Berg A. The slep of galss frgos. Frogs 1971;65:682-93."))

    def test_a_paper_that_is_there_by_chance(self):
        """Among fifty papers one by another Lindqvist, all the words of whose title stand somewhere in the reference,
        is not the one."""
        self.services.known.update(
            {
                f"10.1000/{n}": record(
                    f"What steering the paper boat fleet through its whole life is worth for a workshop {n}",
                    "Fox",
                    2001,
                )
                for n in range(9)
            }
        )
        self.services.known["10.1000/chance"] = record("The paper boat management platform", "Lindqvist", 2021)
        entry = (
            "Mira Lindqvist and Yuki Brandt. Boatflow: A platform for steering the paper boat fleet through its "
            "whole life. In Proceedings of the Workshop on Boat Management, 2021."
        )
        self.assertEqual(
            (self.resolved(entry)["found"], sum("filter=" in path for path in self.services.paths()) > 0), (False, True)
        )

    def test_mistakes_in_what_crossref_does_not_have(self):
        """At arXiv any words of the title will do, and at Open Library the title without its author."""
        near = self.resolved(
            "Mria Lindqvst, Yuki Brnadt, Oto Fernsby, Pilar Quist, and Ravi Ostrm. Papr boats that corss a lake "
            "by thmselves. In ICLR, 2022."
        )["near"]
        self.assertEqual((near["take"], near["misspelt"], near["differs"]["met"]), ("arXiv:2201.00077", True, 5))
        self.services.hits.clear()
        self.assertFalse(self.resolved("O. Virtanen, Lancet 3, 44-50 (1999).")["found"])
        # what gives no title is not looked for by its title
        self.assertEqual(
            {path.split("?")[0] for path in self.services.paths()},
            {"/crossref/works", "/crossref/journals", "/europepmc/search"},
        )
        # but its journal is asked for
        self.assertEqual(self.services.asked()[-2:], ["journals Lancet", 'search JOURNAL:"Lancet" AND PUB_YEAR:1999'])
        near = self.resolved("Fernzby H. The gardener's almanac of moss. Oslo: Moss; 1961.")
        self.assertEqual((near["found"], near["link"]), (True, "https://openlibrary.org/works/OL5W"))
        self.assertFalse(self.resolved("Quist P. The gardener's almanac of moss. Oslo: Moss; 1961.")["found"])

    def test_a_paper_in_another_journal(self):
        """The title, the people and the year are right, and the journal, the volume and the pages are those of another
        paper. Of two prints of one work that is taken which stands where the reference says."""
        by = [{"family": "Lindqvist", "given": "Mira"}, {"family": "Brandt", "given": "Yuki"}]
        entry = "Lindqvist M, Brandt Y. Glass boats on a frozen pond in winter. {}.".format
        self.services.known["10.1000/boats"] = {
            **record("Glass boats on a frozen pond in winter", "", 2021, "Journal of Ponds", "J Ponds", "5", "1-9"),
            "author": by,
        }
        for place, told in (
            ("J Ponds 2021;5:1-9", None),
            ("Annals of Kites 2021;12:120-31", ["Journal of Ponds 5:1-9", "Annals of Kites"]),
            ("Annals of Kites 2021;5:120-31", None),
            ("Pond Studies 2021;12:120-31", None),
            # it may be the short name, and what gives no volume may be no journal
            ("Annals of Kites 2021", None),
            ("arXiv preprint, 2021", None),
        ):
            work = self.resolved(entry(place))
            self.assertEqual((work["ids"], work["differs"].get("place")), ({"doi": "10.1000/boats"}, told), place)
        self.services.known["10.1000/again"] = {
            **record(
                "Glass boats on a frozen pond in winter", "", 2021, "Annals of Kites", "Ann Kites", "12", "120-31"
            ),
            "author": by,
        }
        # and a preprint
        self.services.known["10.1000/afirst"] = {
            **record("Glass boats on a frozen pond in winter", "", 2020, "", "", "", ""),
            "type": "posted-content",
            "author": by,
        }
        for place, number in (
            ("Ann Kites 2021;12:120-31", "10.1000/again"),
            ("J Ponds 2021;5:1-9", "10.1000/boats"),
            ("Reeds 2021;7:30-1", "10.1000/boats"),
        ):
            self.assertEqual(self.resolved(entry(place))["ids"], {"doi": number})

    def test_an_article_without_a_volume(self):
        """Its publisher has registered neither the volume nor the pages: the name of its journal is known all the same.
        SSRN keeps papers that are not printed yet, and is called a journal there."""
        for journal, short, told in (
            ("Journal of Ponds", "J Ponds", "Journal of Ponds"),
            ("SSRN Electronic Journal", "SSRN Journal", None),
        ):
            self.services.known["10.1000/boats"] = {
                **record("Glass boats on a frozen pond in winter", "Lindqvist", 2021, journal, short, "", ""),
                "type": "journal-article",
            }
            for place, name in (
                ("Annals of Kites 2021;12:120-31", "Annals of Kites"),
                ("J Ponds 2021;5:1-9", None),
                ("Annals of Kites 2021", None),
            ):
                work = self.resolved(f"Lindqvist M. Glass boats on a frozen pond in winter. {place}.")
                self.assertEqual(
                    (work["found"], work["differs"].get("place")),
                    (True, [told, name] if told and name else None),
                    (journal, place),
                )

    def test_the_place_alone(self):
        """Nobody has the title, and Crossref has not found the place among the words of the reference: it is asked for
        the place alone."""
        self.services.known["10.1000/scaling"] = record(
            "Scaling between the heat of ponds and their ice",
            "Brandt",
            2021,
            "Journal of Ponds",
            "J Ponds",
            "38",
            "026501",
        )
        entry = "Lindqvist M, et al. Relationship between paper boats and the thaw. J. Ponds 38, 026501 (2021)."
        work, there = (
            self.resolved(entry),
            {
                "volume": "38",
                "page": 26501,
                "title": "Scaling between the heat of ponds and their ice",
                "people": ["Brandt,"],
                "more": 0,
            },
        )
        self.assertEqual((work["found"], work["there"]), (False, there))
        self.assertIn(
            "Its journal, volume and page are those of \u201cScaling between the heat of ponds and their "
            "ice\u201d by Brandt",
            wrong_with({"outcome": "not-found", **work}, entry)[0],
        )
        self.assertNotIn("there", self.resolved(entry.replace("38, 026501", "38, 026502")))

    def test_the_place_of_a_physicist(self):
        """Crossref does not find a paper of the American Physical Society by its page, but its DOI is made of the
        place. Of a reference without a title nothing is told if somebody whom it names may have signed that work."""
        self.services.known["10.1103/physrevb.97.035107"] = {
            **record("Slow boats in layers of ice", "Brøndt", 2018, "Physical Review B", "Phys. Rev. B", "97", ""),
            "article-number": "035107",
        }
        for people, told in (("M. Lindqvist and P. Quist", True), ("P. Quist and A. Broendt", None)):
            work = self.resolved(f"{people}, Phys. Rev. B 97, 035107 (2018).")
            self.assertEqual(
                (work["found"], work.get("there") and work["there"]["title"]),
                (False, told and "Slow boats in layers of ice"),
                people,
            )
        work = self.resolved("A. Brøndt, Phys. Rev. B 97, 035107 (2018).")
        self.assertEqual(
            (work["found"], work["by"], work["ids"], work["other"]),
            (True, "place", {"doi": "10.1103/physrevb.97.035107"}, False),
        )
        for said, doi in (
            ("Phys. Rev. Mater. 6, 063403 (2022).", "materials.6.063403"),
            ("Phys. Rev. Lett., 96(5):050403, 2006.", "lett.96.050403"),
            ("Phys. Rev. D18 (1978) 2574.", "d.18.2574"),
            ("Phys. Rev. X 9 (2019) no.4, 041017", "x.9.041017"),
            ("PRL 71, 2272-2275 (1993).", "lett.71.2272"),
            ("Phys. Rev. 140, A1133 (1965)", ".140.a1133"),
            ("Physical Review Letters 106 (2) (2011) 026803", "lett.106.026803"),
            ("Phys. Rev. B: Condens. Matter Mater. Phys. 2008, 78, 054114.", "b.78.054114"),
            ("Phys. Rev. B 83, 140501(R) (2011)", "b.83.140501"),
        ):
            self.assertEqual(of_physics(f"M. Lindqvist, {said}"), f"10.1103/physrev{doi}", said)
        self.assertEqual(
            [
                of_physics(f"M. Lindqvist, {said}")
                for said in (
                    "Rev. Mod. Phys. 52, 393 (1980)",
                    "PRX Quantum 2, 030339 (2021)",
                    "J. Ponds 41, 033101 (2012)",
                    "Phys. Rev. Lett. 95(5), July 2005.",
                )
            ],
            ["10.1103/revmodphys.52.393", "10.1103/prxquantum.2.030339", "", ""],
        )

    def test_the_place_of_other_people(self):
        """One of four whom a reference without a title names has signed the paper that stands in its place: that is a
        paper of others, and is told. Two of four may be read badly."""
        self.services.known["10.1000/waves"] = {
            **record("Waves on a frozen pond", "", 2020, "Pond Letters", "Pond Lett.", "9", "e56038"),
            "author": [
                {"family": "Fox", "given": "Ravi"},
                {"family": "Berg", "given": "Anton"},
                {"family": "Quist", "given": "Pilar"},
            ],
        }
        for people, told in (
            ("M. Lindqvist, Y. Brandt, O. Fernsby, and P. Quist", "Waves on a frozen pond"),
            ("M. Lindqvist, A. Berg, O. Fernsby, and P. Quist", None),
        ):
            work = self.resolved(f"{people}, Pond Letters 9, e56038 (2020).")
            self.assertEqual((work["found"], work.get("there") and work["there"]["title"]), (False, told), people)
        # another part of the journal, another time, another journal
        for place in (
            "Pond Letters B 9, e56038 (2020)",
            "Pond Letters 9, e56038 (1987)",
            "Letters of the Boat Society 9, e56038 (2020)",
        ):
            self.assertNotIn("there", self.resolved(f"M. Lindqvist and Y. Brandt, {place}."), place)
            self.assertNotIn(
                "there",
                self.resolved(f"M. Lindqvist and Y. Brandt. The glass boats of the north and of the south. {place}."),
                place,
            )
        self.services.known["10.1000/waves"]["page"] = "56038"
        # another paper has the same number with an L
        self.assertEqual(
            [
                ("there" in self.resolved(f"M. Lindqvist and Y. Brandt, Pond Letters 9, {page} (2020)."))
                for page in ("56038", "e56038", "L56038")
            ],
            [True, True, False],
        )
        self.services.known["10.1000/waves"].update(title=["Issue information"], author=[])
        self.assertNotIn("there", self.resolved("M. Lindqvist and Y. Brandt, Pond Letters 9, e56038 (2020)."))

    def test_a_reference_that_names_nobody(self):
        """Its long title is that of one work, whoever has signed that, and it is told that none of them is named; a
        title of a few words is that of many works, and so is that of a page of the web. An office that stands before
        the title is somebody."""
        self.services.known.update(
            {
                "10.1000/census": record(
                    "Pondcentral 2021: boats of paper and new counts of frogs",
                    "Lindqvist",
                    2021,
                    "Journal of Ponds",
                    "J Ponds",
                    "49",
                    "212-20",
                ),
                "10.1000/short": record("Counts of frogs", "Lindqvist", 2021),
            }
        )
        work = self.resolved(
            "Pondcentral 2021: boats of paper and new counts of frogs. Journal of Ponds, 49:212-220, 2021."
        )
        self.assertEqual(
            (work["found"], work["ids"], work["differs"]), (True, {"doi": "10.1000/census"}, {"unsigned": True})
        )
        for entry in (
            "Counts of frogs. Journal of Reeds, 7:30-41, 2021.",
            "Pondcentral 2021: boats of paper and new counts of frogs. Accessed 12 May 2021.",
            "World Pond Organization. Pondcentral 2021: boats of paper and new counts of frogs. Journal of "
            "Ponds, 49:212-220, 2021.",
        ):
            self.assertFalse(self.resolved(entry)["found"], entry)

    def test_what_stands_where_a_paper_is_said_to(self):
        """The journal, the volume and the page lead to a paper by others and with another title: it is told, whether
        the paper itself is found or not. Of a paper that stands there itself nothing is told, though a note begins on
        the same page; nor of page 1, where there are many, nor of another volume."""
        self.services.known["10.1000/ponds"] = record(
            "The sleep of glass frogs by a lake", "Ostrom", 2023, "Annals of Kites", "Ann Kites", "12", "120-31"
        )
        entry = "Mira Lindqvist, Yuki Brandt, Otto Fernsby, Pilar Quist, and Ravi Fox. {}. {}.".format
        ours, there = (
            "Paper boats that cross a lake by themselves",
            {
                "volume": "12",
                "page": 120,
                "title": "The sleep of glass frogs by a lake",
                "people": ["Ostrom,"],
                "more": 0,
            },
        )
        for title, place, found, told in (
            (ours, "Annals of Kites, 12, 120-131, 2023", True, there),
            ("Moss on the roofs of old houses", "Ann. Kites, 12, 120-131, 2023", False, there),
            (ours, "Annals of Kites, 13, 120-131, 2023", True, None),
            (ours, "Annals of Moss, 12, 120-131, 2023", True, None),
            (ours, "Annals of Kites, 12, 1-9, 2023", True, None),
            (ours, "In ICLR, 2023", True, None),
        ):
            work = self.resolved(entry(title, place))
            self.assertEqual((work["found"], work.get("there")), (found, told), place)
        self.services.known["10.1000/note"] = record(
            "Glass boats on a frozen pond in winter", "Lindqvist", 2023, "Annals of Kites", "Ann Kites", "12", "120"
        )
        work = self.resolved("Lindqvist M. Glass boats on a frozen pond in winter. Ann Kites 2023;12:120.")
        self.assertEqual((work["ids"], work.get("there")), ({"doi": "10.1000/note"}, None))

    def test_a_paper_that_was_printed_long_after(self):
        """arXiv has it, and Crossref knows where it was printed, some years after the one that the reference gives with
        the journal, the volume and the pages of another paper. Of a conference that Crossref does not have this says
        nothing: a journal has printed the paper once more."""
        self.services.known["10.1000/boats"] = {
            **record(
                "Paper boats that cross a lake by themselves", "", 2026, "Journal of Ponds", "J Ponds", "5", "1-9"
            ),
            "author": [
                {"family": who.split()[1], "given": who.split()[0]}
                for who in ("Mira Lindqvist", "Yuki Brandt", "Otto Fernsby", "Pilar Quist", "Ravi Ostrom")
            ],
        }
        entry = (
            "Mira Lindqvist, Yuki Brandt, Otto Fernsby, Pilar Quist, and Ravi Ostrom. Paper boats that cross a lake "
            "by themselves. {}."
        ).format
        for place, told in (
            ("Annals of Kites, 12:120-131, 2023", ["Journal of Ponds 5:1-9", "Annals of Kites"]),
            ("Journal of Ponds, 5:1-9, 2023", None),
            ("Advances in Neural Information Processing Systems, 35:120-131, 2023", None),
            ("In ICLR, 2023", None),
        ):
            work = self.resolved(entry(place))
            self.assertEqual((work["found"], work["differs"].get("place")), (True, told), place)

    def test_a_paper_of_another_year(self):
        """The title, the people, the journal, the volume and the page are right, and the year is many years off: it is
        that paper, and its year is told. Another print of it, of another place, is not taken for it by its title alone.
        """
        by = [{"family": "Lindqvist", "given": "Mira"}, {"family": "Brandt", "given": "Yuki"}]
        self.services.known["10.1000/first"] = {
            **record(
                "Glass boats on a frozen pond in winter", "", 1986, "Notes on Ponds", "Notes Ponds", "11", "14-24"
            ),
            "author": by,
        }
        self.services.known["10.1000/boats"] = {
            **record("Glass boats on a frozen pond in winter", "", 1988, "Journal of Ponds", "J Ponds", "21", "61-72"),
            "author": by,
        }
        entry = "Lindqvist M, Brandt Y. Glass boats on a frozen pond in winter. {}.".format
        work = self.resolved(entry("J Ponds 2002;21:61-72"))
        self.assertEqual(
            (work["found"], work["ids"], work["differs"].get("year"), work["differs"].get("place")),
            (True, {"doi": "10.1000/boats"}, 1988, None),
        )
        self.assertFalse(self.resolved(entry("J Ponds 2002;7:30-1"))["found"])

    def test_a_title_in_other_words(self):
        """No word of it is right, but the people and the year are: what they have published then is offered, the
        likeliest first, and called what it is. Of one person, or of a few with their initials, other works say little,
        unless the journal is the same."""

        def people(*names):
            return [{"family": one.split()[-1], "given": one.split()[0]} for one in names]

        two, five = (
            people("Mira Lindqvist", "Yuki Brandt"),
            people("Mira Lindqvist", "Yuki Brandt", "Otto Fernsby", "Pilar Quist", "Ravi Ostrom"),
        )
        for number, title, year, by, journal in (
            ("boats", "Glass boats on a frozen pond in winter", 2021, two, "Boats"),
            ("later", "Paper kites", 2022, two, "Kites"),
            ("many", "Reeds and their names", 2015, five, "Reeds"),
            ("alone", "Glass boats and how to steer them", 2011, people("Ravi Ostrom"), "The Journal of Ponds"),
        ):
            self.services.known[f"10.1000/{number}"] = {**record(title, "", year, journal, journal), "author": by}
        entry = "{}. How ships of ice cross the water when it is cold. {} {};3:4-9.".format
        for by, journal, year, offered in (
            ("Mira Lindqvist and Yuki Brandt", "Boats", 2021, ["10.1000/boats"]),
            ("Mira Lindqvist and Yuki Brandt", "Frogs", 2021, ["10.1000/boats", "10.1000/later"]),
            ("Mira Lindqvist and Yuki Brandt", "Frogs", 2019, []),
            ("Mira Lindqvist and Wei Zhou", "Boats", 2021, []),
            ("Mira Lindqvist, Yuki Brandt, Otto Fernsby, et al", "Frogs", 2015, ["10.1000/many"]),
            ("Lindqvist M, Brandt Y", "Frogs", 2015, []),
            ("Ravi Ostrom", "Journal of Ponds", 2011, ["10.1000/alone"]),
            ("Ravi Ostrom", "Frogs", 2011, []),
            ("Rolf Ostrom", "Journal of Ponds", 2011, []),
        ):
            work = self.resolved(entry(by, journal, year))
            self.assertEqual(
                (work["found"], [one["take"] for one in (*filter(None, [work.get("near")]), *work.get("also", ()))]),
                (False, offered),
                (by, journal, year),
            )
            self.assertTrue(all(one["signed"] for one in (*filter(None, [work.get("near")]), *work.get("also", ()))))

    def test_more_than_one_that_may_be_meant(self):
        """The two next ones are told as well, each once, though several services have it."""
        for n, title in enumerate(
            (
                "Glass boats on a frozen pond in winter",
                "Glass boats on a frozen lake in winter",
                "Glass boats on a frozen sea in winter",
                "Glass boats on a frozen bay in winter",
            )
        ):
            self.services.known[f"10.1000/{n}"] = {
                **record(title, "Lindqvist", 2021),
                "author": [{"family": "Lindqvist", "given": "Mira"}, {"family": "Brandt", "given": "Yuki"}],
            }
        work = self.resolved("Lindqvist M, Brandt Y. Glass boats on a frozen river in winter. J Ponds 2021;3:4-9.")
        self.assertEqual(
            (work["found"], len({one["title"] for one in [work["near"], *work["also"]]}), len(work["also"])),
            (False, 3, 2),
        )

    def test_the_other_papers_of_its_journal(self):
        """That nobody has a paper tells something if a service has all the others of its journal and year, however old
        it is, and nothing if it has few of them. Crossref tells how many it has of each year, and Europe PMC, which
        knows the short names of journals, how many it finds."""
        entry = "Lindqvist M, Brandt Y. The sleep of glass frogs beside a road. {} {};3:4-9."
        self.services.printed = {"J Ponds 1998": 120, "J Ponds 1997": 19}
        for journal, year, told in (
            ("Journal of Ponds", 1998, ("Crossref", "The Journal of Ponds", 1998, 61, True)),
            ("J. Ponds", 1998, ("Europe PMC", "J. Ponds", 1998, 120, True)),
            ("Journal of Ponds and Lakes", 1998, ("Crossref", "Journal of Ponds & Lakes", 1998, 60, True)),
            # none of them, or a year that was registered in part
            ("Journal of Ponds", 1985, ("Crossref", "Journal of Ponds", 1985, 0, False)),
            ("Journal of Ponds", 2001, ("Crossref", "Journal of Ponds", 2001, 0, False)),
            ("J Ponds", 1997, None),
            ("Journal of Frogs", 1998, None),
        ):
            work = self.resolved(entry.format(journal, year))
            self.assertEqual(
                (work["found"], tuple(work.get("journal", {}).values()) or None), (False, told), (journal, year)
            )
        # it does not say that it is a paper: a journal is one
        plain = self.resolved(
            "Lindqvist, M., & Brandt, Y. (2002). The sleep of glass frogs beside a road. Journal of Ponds."
        )
        self.assertEqual(plain["journal"]["papers"], 88)
        self.services.hits.clear()
        # that nobody has it says little, or another one has its title
        for other in (
            entry.format("Journal of Ponds", 1998) + " (in Finnish)",
            "Virtanen O. Soil acidity and the growth of barley in northern Finland. Agronomy 1989;7:30-1.",
        ):
            self.assertNotIn("journal", self.resolved(other))
        self.assertFalse([path for path in self.services.paths() if path.startswith("/crossref/journals")])
        for silent in ("Crossref", "Europe PMC"):
            self.services.failing = {"/crossref/journals" if silent == "Crossref" else "/europepmc/search": [403] * 9}
            self.works.wake()
            work = self.resolved(entry.format("J Ponds", 1998))
            self.assertEqual((work["missed"], work.get("journal")), ([silent], None))

    def test_a_journal_that_prints_very_much(self):
        """Crossref counts each figure of some journals as a work, so it is asked how many papers there are; and of more
        than a thousand only those come that are most like the reference. A journal has two numbers, and its papers may
        know but the second."""
        frogs = {
            **record("On glass frogs that sleep beside the road", "Lindqvist", 2003, volume="17", page="61-70"),
            "DOI": "10.1000/frogs",
        }
        many = [
            {
                **record(f"Pond number {n}", "Berg", 2003, "The Journal of Ponds", "J Ponds", "17", f"{n}"),
                "DOI": f"10.1000/{n}",
            }
            for n in range(1200)
        ]
        entry = "Lindqvist M. {}. Journal of Ponds 2003;12:61-70.".format
        with mock.patch(
            "tests.sites.JOURNALS",
            [
                {
                    "title": "The Journal of Ponds",
                    "ISSN": ["1000-9999", "1000-0002"],
                    "breakdowns": {"dois-by-issued-year": [[2003, 5000]]},
                }
            ],
        ):
            for papers, asked in (([*many[:30], frogs], ["0", "0", "1000"]), ([*many, frogs], ["0", "0", "100"])):
                self.services.issues = {
                    "1000-0002 2003": [*papers, {**record("Figure 1", "Berg", 2003), "type": "component"}]
                }
                self.services.hits.clear()
                self.assertEqual(
                    self.resolved(entry("On glass frogs that sleep beside the road"))["ids"], {"doi": "10.1000/frogs"}
                )
                self.assertEqual(
                    [
                        re.search(r"rows=(\d+)", path)[1]
                        for path in self.services.paths()
                        if path.startswith("/crossref/journals/")
                    ],
                    asked,
                )
                journal = self.resolved(entry("Barley under the northern snow and its enemies"))["journal"]
                # a part of them does not say which volumes there are
                self.assertEqual((journal["papers"], "volumes" in journal), (len(papers), len(papers) < 1000))
            self.services.hits.clear()
            # no title: all that the journal has of the volume, for no search finds a page
            work = self.resolved("Quist, P., & Roe, A. 2003, Journal of Ponds, 17, 950")
            self.assertEqual(
                (
                    work["there"]["title"],
                    [
                        re.search(r"rows=(\d+)", path)[1]
                        for path in self.services.paths()
                        if path.startswith("/crossref/journals/")
                    ],
                ),
                ("Pond number 950", ["0", "0", "1000"]),
            )

    def test_what_stands_in_its_place(self):
        """The papers of the journal and the year come in one answer: what is on the page that a reference gives, or
        that the journal had another volume then. And the paper may be among them, under a title that no search has
        found."""
        roads = {
            **record("Roads around a lake", "Quist", 1998, volume="12", page="40-55"),
            "author": [{"family": "Quist", "given": "Pilar"}, {"family": "Ostrom", "given": "Ravi"}],
        }
        self.services.issues = {
            "1000-0002 1998": [
                roads,
                record("Author index", "", 1998, volume="12", page="55"),
                record("Letters", "Berg", 1998, volume="13", page="44-9"),
                {**record("Volume 12", "", 1998, volume="12", page="1-400"), "type": "journal-issue"},
            ]
        }

        def told(numbers):
            return {
                key: said
                for key, said in self.resolved(
                    f"Lindqvist M, Brandt Y. The sleep of glass frogs beside a road. Journal of Ponds 1998;{numbers}."
                )["journal"].items()
                if key not in ("at", "name", "year", "papers", "all")
            }

        self.assertEqual(
            told("12(3):44-51"),
            {
                "volume": "12",
                "page": 44,
                "title": "Roads around a lake",
                "people": ["Quist, Pilar", "Ostrom, Ravi"],
                "more": 0,
            },
        )
        self.assertEqual(
            [told(numbers).get("title") for numbers in ("12:55-9", "13:48-9", "13:50-9", "12:60-9")],
            ["Author index", "Letters", None, None],
        )
        self.assertEqual(told("7(3):44-51"), {"volume": "7", "volumes": ["12", "13"]})
        self.services.printed, self.services.medline = (
            {"J Ponds 1998": 30},
            [
                {
                    "title": "Boats and their makers.",
                    "authorString": "Fernsby O, Xu L.",
                    "pubYear": "1998",
                    "journalVolume": "12",
                    "pageInfo": "40-8",
                    "pmid": "12000002",
                }
            ],
        )
        work = self.resolved("Lindqvist M, Brandt Y. The sleep of glass frogs beside a road. J Ponds 1998;12(3):44-51.")
        self.assertEqual(
            [work["journal"][key] for key in ("at", "title", "people")],
            ["Europe PMC", "Boats and their makers", ["Fernsby, O", "Xu, L"]],
        )
        self.services.issues["1000-0002 1998"].append(
            {
                **record("On glass frogs that sleep beside the road", "Lindqvist", 1998, volume="12", page="61-70"),
                "DOI": "10.1000/frogs",
                "author": [{"family": "Lindqvist", "given": "Mira"}, {"family": "Brandt", "given": "Yuki"}],
            }
        )
        self.services.known["10.1000/frogs"] = self.services.issues["1000-0002 1998"][-1]
        work = self.resolved(
            "Lindqvist M, Brandt Y. Glass frogs that sleep beside the road. Journal of Ponds 1998;12:61-70."
        )
        self.assertEqual((work["found"], work["ids"], work.get("journal")), (True, {"doi": "10.1000/frogs"}, None))

    def test_what_stands_in_the_place_of_a_reference_without_a_title(self):
        """No search finds it by the names and the numbers, but its journal knows what it has printed there."""
        self.services.issues = {
            "1000-0002 1998": [
                record("Roads around a lake", "Quist", 1998, "The Journal of Ponds", "J Ponds", "12", "40-55")
            ]
        }
        for entry, told in (
            ("Lindqvist, M., Brandt, Y., et al. 1998, Journal of Ponds, 12, 40", "Roads around a lake"),
            ("M. Lindqvist and Y. Brandt, Journal of Ponds 12, 40 (1998).", "Roads around a lake"),
            ("Lindqvist, M., & Brandt, Y. 1998, Journal of Ponds, 12, 41", None),
            ("Lindqvist, M., & Brandt, Y. 1998, Journal of Ponds, 13, 40", None),
            ("Quist, P., & Brandt, Y. 1998, Journal of Ponds, 12, 40", None),
        ):
            work = self.resolved(entry)
            self.assertEqual((work.get("there") or {}).get("title"), told, entry)
            self.assertEqual(work.get("by"), "place" if entry.startswith("Quist") else None, entry)
        self.services.failing["/crossref/journals"] = [503] * 9
        self.assertEqual(
            self.resolved("Lindqvist, M., & Brandt, Y. 1998, Journal of Ponds, 12, 40")["missed"], ["Crossref"]
        )

    def test_a_chapter_of_an_older_book(self):
        """Crossref has the number of the chapter before its title, and the year in which the file was made. Neither is
        a mistake of the reference."""
        self.services.known["10.1000/motives"] = {
            **record("5. Triangulated Categories of Ponds", "Quist", 2011, "Cycles of Ponds", "", "", "188-238"),
            "type": "book-chapter",
        }
        work = self.resolved(
            "Pilar Quist, Triangulated categories of ponds, Cycles of ponds, Ann. of Math. Stud., vol. 143, Oslo "
            "Univ. Press, 2000, pp. 188-238."
        )
        self.assertEqual(
            (work["found"], work["title"], differs(work["differs"])), (True, "Triangulated Categories of Ponds", False)
        )

    def test_a_book_of_the_same_name_by_somebody_else(self):
        """The year of a book says nothing, but who has written it does. "H." is the last word of "Quist, Adam H.", and
        not his family name."""
        self.services.known["10.1000/citrin"] = {
            **record("Deficiency of boats", "", 2017, "", "", "", ""),
            "type": "monograph",
            "author": [{"family": "Quist", "given": "Adam H."}, {"family": "Ostrom", "given": "Ravi"}],
        }
        work = self.resolved(
            "Adam, M.P., Berg, H.H., Fernsby, R.A., and Roe, B. (1993). Deficiency of boats. University of Oslo."
        )
        self.assertEqual((work["found"], work["ids"]), (False, {}))
        self.assertTrue(self.resolved("Quist AH, Ostrom R (1993). Deficiency of boats. Oslo: Moss.")["found"])

    def test_letters_that_were_spoilt(self):
        """A program that takes UTF-8 for the letters of Windows makes "MÃ¼ller" of a name, and nobody has written the
        paper."""
        self.services.known["10.1000/ice"] = {
            **record("Kernels of the ice of ponds", "", 2003),
            "author": [{"family": "Müller", "given": "Otto"}, {"family": "Šimeček", "given": "Ivan"}],
        }
        for named in ("O. MÃ\u00bcller and I. Å\u00a0imeÄ\u008dek", "O. Müller and I. Šimeček"):
            entry = f"{named}. Kernels of the ice of ponds. J Neurol 2003;5:1-9. doi:10.1000/ice"
            self.assertFalse(differs(self.works.known(identifiers(entry), entry)["differs"]), named)

    def test_a_name_that_has_lost_a_letter(self):
        """The files of one publisher have a space without a break where a letter with an accent was: "Mu oz"."""
        people = [
            {"family": "Mu\u00a0oz", "given": "Octavio"},
            {"family": "N\u00a0jera-Ca\u00a0ada", "given": "Ram\u00a0n"},
            {"family": "van\u00a0der\u00a0Quist", "given": "Pilar"},
            {"family": "Dem\u00a0yan", "given": "Bohdan I"},
        ]
        self.services.known["10.1000/spins"] = {
            **record("Kernels of the boats of ponds", "", 2003, "J Ponds", "J Ponds", "36", "4677"),
            "author": people,
        }
        for named, right in (
            ("O. Muñoz, R. Nájera-Cañada, P. van der Quist, and B. I. Dem\u2019yan", True),
            ("O. Moss, R. Lee, P. van der Berg, and B. I. Dent", False),
        ):
            work = self.resolved(
                f"{named}. Kernels of the boats of ponds. J Ponds, 36(16):4677, 2003. doi: 10.1000/spins."
            )
            self.assertEqual(differs(work["differs"]), not right, named)

    def test_a_fraction_in_a_title(self):
        """What stands behind the stroke of "spin 1/2" is no author, neither in the record, which has spaces around it,
        nor in the reference."""
        self.services.known["10.1000/spin"] = {
            **record(
                "Boats that cross a pond of spin <math> 1 / 2 </math> particles",
                "",
                2003,
                "Pond Rev. Lett.",
                "PRL",
                "90",
                "037902",
            ),
            "author": [{"family": "Quist", "given": "P."}, {"family": "Ostrom", "given": "R."}],
        }
        for title in ("Boats that cross a pond of spin 1/2 particles", "Boats that cross a pond of spin-1/2 particles"):
            work = self.resolved(
                f"P. Quist and R. Ostrom. {title}. Pond Rev. Lett., 90(3):037902, 2003. doi: 10.1000/spin."
            )
            self.assertEqual(
                (work["title"], work["differs"]),
                ("Boats that cross a pond of spin 1 / 2 particles", {"met": 2, "of": 2}),
                title,
            )

    def test_two_papers_of_one_name(self):
        """In one volume, by the same author: the page tells which is meant."""
        for doi, title, page in (
            ("10.1000/second", "$L^2$-Approximation by paper boats", "184-209"),
            ("10.1000/first", "$L^\\infty  $-Approximation by paper boats", "161-183"),
        ):
            self.services.known[doi] = record(title, "Quist", 1969, "Journal of Ponds", "J Ponds", "6", page)
        for title, page, doi in (
            ("L\u221e approximation by paper boats", "161-183", "10.1000/first"),
            ("L2 approximation by paper boats", "184-209", "10.1000/second"),
        ):
            work = self.resolved(f"P. Quist, \u201c{title},\u201d J. Ponds, vol. 6, no. 2, pp. {page}, 1969.")
            self.assertEqual((work["ids"].get("doi"), differs(work["differs"])), (doi, False), title)

    def test_a_title_of_two_words_among_others(self):
        """It is one behind a comma without a space, and between a colon and a dash, if the people and the year are
        right."""
        people = [{"family": "Quist", "given": "Pilar"}, {"family": "Ostrom", "given": "Ravi"}]
        self.services.known["10.1000/swell"] = {
            **record("Thermal swelling", "", 1975, "", "", "", ""),
            "type": "monograph",
            "author": people,
        }
        for entry in (
            "Quist, P. & Ostrom, R. Properties of Matter Vol. 12: Thermal Swelling\u2014Boats of Metal (Plenum, 1975).",
            "P. Quist and R. Ostrom,Thermal swelling: in ponds and in the space of ice. Oslo: Moss, 1975.",
        ):
            self.assertEqual(self.resolved(entry)["ids"], {"doi": "10.1000/swell"}, entry)
        self.assertEqual(
            self.resolved(
                "Berg, A. & Xu, O. Properties of Matter Vol. 12: Thermal Swelling\u2014Boats of Metal (Plenum, 1975)."
            )["ids"],
            {},
        )

    def test_a_title_that_is_nearly_the_same(self):
        """A paper of another year, by others, and with another title is not the one that is meant, though only two
        letters are otherwise."""
        self.services.known["10.1000/gtsne"] = record("Visualizing Ponds using GTSNE", "Berg", 2021)
        self.assertNotIn(
            "near",
            self.resolved(
                "Lindqvist M, Brandt Y. Visualizing ponds using t-SNE. Journal of Ponds, 9(Nov):2579-2605, 2008."
            ),
        )
        self.assertIn(
            "near", self.resolved("Berg A. Visualizing ponds using t-SNE. Journal of Ponds, 9(Nov):2579-2605, 2008.")
        )

    def test_a_journal_that_nobody_has_heard_of(self):
        """It is told by its full name alone: a short one may be that of a journal which the services know by its long
        one."""
        for journal, unheard in (
            ("Oslo Factory Review", "Oslo Factory Review"),
            ("Oslo Fact. Rev.", None),
            ("J Oslo Fact", None),
            ("Journal of Ponds", None),
        ):
            self.assertEqual(
                self.resolved(
                    f"Lindqvist M, Brandt Y. The sleep of glass frogs beside a road. {journal} 2021;12(3):44-51."
                ).get("unheard"),
                unheard,
                journal,
            )

    def test_a_short_title_that_was_changed(self):
        """All who are named have signed a preprint with a title of three words, of which the reference has two: it is
        told, and not taken."""
        self.services.known.clear()
        with mock.patch.dict(
            PREPRINTS,
            {"1406.00066": ("Generative floating networks", ["Mira Lindqvist", "Yuki Brandt", "Otto Fernsby"], 2014)},
        ):
            work = self.resolved(
                "Mira Lindqvist, Yuki Brandt, and Otto Fernsby. Generative floating nets. In Advances in ponds, 2014."
            )
            self.assertEqual((work["found"], work["near"]["title"]), (False, "Generative floating networks"))
            self.assertIsNone(
                self.resolved(
                    "Mira Lindqvist, Yuki Brandt, and Pilar Quist. Generative floating nets. In Advances in "
                    "ponds, 2014."
                ).get("near")
            )

    def test_a_short_title_at_its_place(self):
        """A paper with a title of two words is known by its journal, its volume and its page. That title stands in the
        reference, so the work is no other, however much there is beside it: whole first names, and a remark."""
        people = [
            {"family": "Quist", "given": "Pilar"},
            {"family": "Ostrom", "given": "Ravi"},
            {"family": "Yamada", "given": "Takao"},
        ]
        self.services.known["10.1000/sheaves"] = {
            **record("Paper sheaves", "", 2016, "Compositions of Ponds", "Compos Ponds", "152", "1851-1898"),
            "author": people,
        }
        for title, other in (
            ("Paper sheaves", False),
            ("(Paper sheaves)", False),
            ("Whispering bridges across northern rivers", True),
        ):
            work = self.resolved(
                f"Pilar Quist, Ravi Ostrom, and Takao Yamada, {title}, Compos. Ponds 152 (2016), no. 9, 1851\u20131898, With two appendices by Bo Lee."
            )
            self.assertEqual((work["ids"].get("doi"), bool(work.get("other"))), ("10.1000/sheaves", other), title)

    def test_a_book(self):
        """Open Library has it, with one of its authors, and the year of the first print that it knows, which seldom is
        the first."""
        work = self.resolved("Fernsby H, Roe A. The gardener's almanac of moss. 3rd ed. Oslo Press; 1998.")
        self.assertEqual(
            (work["found"], work["by"], work["ids"], work["link"], differs(work["differs"])),
            (True, "title", {}, "https://openlibrary.org/works/OL5W", False),
        )
        self.assertTrue(self.resolved("Fernsby H. The gardener's almanac of moss. Oslo Press; 1952.")["found"])
        self.assertFalse(self.resolved("Quist P. The gardener's almanac of moss. Oslo Press; 1952.")["found"])

    def test_a_work_with_the_same_title(self):
        """A reference with a slip in its year is not found as it is written, nor is one that somebody else signs. The
        work that has its very title is told, with what is different, and is not taken for it; a title of a few words,
        which many have, is not enough."""
        for entry, unlike in (
            (
                "Virtanen O. Soil acidity and the growth of barley in northern Finland. Agronomy 1989;7:30-1.",
                {"met": 1, "of": 1, "year": 1999},
            ),
            (
                "Koskinen O. Soil acidity and the growth of barley in northern Finland. Agronomy 1999;3:44-50.",
                {"others": ["Koskinen O"], "met": 0, "of": 1},
            ),
            (
                "Koskinen O. Soil acidity and the growth of barley in northern Finland. Agronomy 1989;7:30-1.",
                {"others": ["Koskinen O"], "met": 0, "of": 1, "year": 1999},
            ),
        ):
            work = self.resolved(entry)
            self.assertEqual(
                (work["found"], work["why"], work["ids"], work["near"]),
                (
                    False,
                    "not at Crossref, arXiv, Europe PMC or Open Library",
                    {},
                    {
                        "at": "Crossref",
                        "title": "Soil acidity and the growth of barley in northern Finland",
                        "people": ["Virtanen,"],
                        "more": 0,
                        "year": 1999,
                        "kind": "",
                        "take": "10.1000/barley",
                        "differs": unlike,
                    },
                ),
                entry,
            )
        # and one by the same author with a title like it
        near = self.resolved(
            "Virtanen O. Soil acidity and the growth of oats in southern Finland. Agronomy 1999;3:51-60."
        )["near"]
        self.assertEqual(
            (near["take"], near["differs"]["title"]), ("10.1000/barley", [["barley", "oats"], ["northern", "southern"]])
        )
        for entry in (
            "Koskinen O. Soil acidity and the growth of oats in southern Finland. Agronomy 1989;7:30-1.",
            "Ghost D. Aspirin and stroke: a trial. Radiology 2023;301:12-19.",
        ):
            self.assertNotIn("near", self.resolved(entry), entry)
        self.services.known["10.1000/survey"] = {
            **record("A survey of ponds", "", 2024),
            "author": [{"family": "Lindqvist"}, {"family": "Brandt"}],
        }
        # unless two of its people are the same
        self.assertEqual(
            self.resolved("Lindqvist M, Brandt Y. A survey of ponds. J Ponds 2021;3:4-9.")["near"]["differs"]["year"],
            2024,
        )
        self.assertNotIn("near", self.resolved("Lindqvist M, Zhou W. A survey of ponds. J Ponds 2021;3:4-9."))
        self.assertNotIn(
            "near",
            self.resolved(
                "Virtanen O. Soil acidity and the growth of barley in northern Finland. Agronomy 1999;3:44-50."
            ),
        )

    def test_a_greek_letter_or_its_name(self):
        self.services.known["10.1000/beta"] = record("Interferon-gamma and beta cells in mice", "Lindqvist", 2021)
        self.services.known["10.1000/kappa"] = record("Interleukin-κ and δ cells in birds", "Lindqvist", 2021)
        for said, doi in (
            ("Interferon-γ and β cells in mice", "10.1000/beta"),
            ("Interleukin-kappa and delta cells in birds", "10.1000/kappa"),
        ):
            work = self.resolved(f"Lindqvist M. {said}. J Ponds 2021;5:1-9.")
            self.assertEqual((work["ids"].get("doi"), differs(work["differs"])), (doi, False), said)

    def test_what_is_only_about_a_work(self):
        """A correction, a comment, an answer to the reviewers, a figure: each has the title of the paper, and often its
        people."""
        title = "Glass boats that cross a frozen pond with nobody aboard"
        entry = f"Lindqvist M, Brandt Y. {title}. J Ponds 2021;5:1-9."
        for doi, said, more in (
            ("10.1000/a", f"Correction to: {title}", {}),
            ("10.1000/b", title, {"type": "component"}),
            ("10.1000/c", f"Author response for \u201c{title}\u201d", {"type": "peer-review"}),
            ("10.1000/d", f"Comment on \u201c{title}\u201d", {}),
        ):
            self.services.known[doi] = record(said, "Lindqvist", 2021, **more)
            self.assertFalse(self.resolved(entry)["found"], said)
        self.assertEqual(
            self.resolved(entry.replace(title, f"Comment on \u201c{title}\u201d"))["ids"], {"doi": "10.1000/d"}
        )
        self.services.known["10.1000/z"] = record(f"Invited Paper: {title}", "Lindqvist", 2021)
        self.assertEqual(self.resolved(entry)["ids"], {"doi": "10.1000/z"})

    def test_a_record_without_an_author(self):
        """The volume of the conference, a chapter called by a few words of the title, a law of another year: none of
        them is the work."""
        self.services.known.update(
            {
                f"10.1000/{n}": {**record(title, "", 2021), "author": []}
                for n, title in enumerate(
                    (
                        "Proceedings of the 5th Conference on Ponds",
                        "Ponds of the north",
                        "Rules for boats on ponds of the north",
                    )
                )
            }
        )
        for entry in (
            "Mira Lindqvist. How paper boats cross the ponds of the north. In Proceedings of the 5th Conference "
            "on Ponds, 2021.",
            "World Pond Organization. Rules for boats on ponds of the north, 1998.",
        ):
            self.assertFalse(self.resolved(entry)["found"], entry)
        self.assertEqual(
            self.resolved("World Pond Organization. Rules for boats on ponds of the north, 2021.")["ids"],
            {"doi": "10.1000/2"},
        )
        # all its words are there, in another order, and some in the name of the journal
        self.services.known["10.1000/words"] = {
            **record("Pond Boats: Modelling for Early Spring", "", 2021),
            "author": [],
        }
        self.assertFalse(
            self.resolved(
                "Lindqvist M, Brandt Y. Boats on a pond: early systems for spring. Environmental Modelling "
                "2021;140:105005."
            )["found"]
        )

    def test_what_cannot_be_told(self):
        """A title in another alphabet; a title of one word; a page with a letter; papers that all begin at page 1."""
        self.assertFalse(
            self.resolved("Иванов И. И. Сон и речь у взрослых. Вопросы, 2017. doi:10.1000/good").get("other")
        )
        self.services.known.update(
            {
                "10.1000/short": record("Torticollis", "Simmons", 1915, "JAMA", "JAMA", "64", "645a"),
                "10.1000/one": record("A first", "Wang", 2021, "Aerospace", "Aerosp", "2021", "1-12"),
                "10.1000/two": {
                    **record("Sleep in space", "Wang", 2021, "Aerospace", "Aerosp", "2021", "1-9"),
                    "author": [{"family": "Wang"}, {"family": "Zhou"}],
                },
            }
        )
        self.assertEqual(self.resolved("Simmons HJ. Torticollis. JAMA 1915;64:645.")["ids"].get("doi"), "10.1000/short")
        self.assertFalse(self.resolved("Simmons HJ. A cure for torticollis in horses. The Lancet 1915;7:12.")["found"])
        self.assertEqual(self.resolved("HJ Simmons, JAMA 64, 645 (1915)")["ids"].get("doi"), "10.1000/short")
        self.assertEqual(self.resolved("W. Wang, Q. Zhou, Aerosp. 2021, 1 (2021)")["ids"].get("doi"), "10.1000/two")
        self.assertNotEqual(self.resolved("W. Wang, B. Roe, Aerosp. 2021, 1 (2021)")["ids"].get("doi"), "10.1000/two")

    def test_a_title_of_two_words(self):
        """It is told from words of another title by its form, behind a comma as well."""
        self.services.known["10.1000/algebra"] = {
            **record("Pond Algebra", "", 2005),
            "author": [{"family": "Lindqvist", "given": "Mira"}, {"family": "Brandt", "given": "Yuki"}],
        }
        for entry in (
            "M. Lindqvist and Y. Brandt, Pond Algebra. Exercises, Oslo Press, Oslo, 2005.",
            "Lindqvist M, Brandt Y. Pond algebra. Oslo Press; 2005.",
        ):
            work = self.resolved(entry)
            self.assertEqual((work["ids"].get("doi"), differs(work["differs"])), ("10.1000/algebra", False), entry)
        self.assertFalse(
            self.resolved("M. Lindqvist and Y. Brandt, Notes on pond algebra and its uses. Oslo Press, Oslo, 2005.")[
                "found"
            ]
        )

    def test_a_chapter_with_its_number(self):
        self.services.known["10.1000/chapter"] = {
            **record("Chapter 7. Proofs that a boat can be made of paper", "Lindqvist", 2021),
            "type": "book-chapter",
        }
        work = self.resolved(
            "Lindqvist M. Proofs that a boat can be made of paper. In: Handbook of Boats, 2nd ed., 2021."
        )
        self.assertEqual(
            (work["ids"].get("doi"), work["title"], differs(work["differs"])),
            ("10.1000/chapter", "Proofs that a boat can be made of paper", False),
        )

    def test_a_source_without_a_title(self):
        """By its first author, journal, year, volume and first page: all of them must agree."""
        for entry in (
            "Virtanen et al., Agronomy 1999;3:44",
            "O. Virtanen, Agron. 3, 44-50 (1999).",
            "Virtanen, Agronomy 3 (1999) 44",
        ):
            work = self.resolved(entry)
            self.assertEqual(
                (work["found"], work["ids"].get("doi"), work.get("by"), work.get("other")),
                (True, "10.1000/barley", "place", False),
                entry,
            )
        for entry in (
            "Virtanen et al., Agronomy 1999;3:45",
            "Virtanen et al., Agronomy 1999;4:44",
            "Virtanen et al., Agronomy 2009;3:44",
            "Koskinen et al., Agronomy 1999;3:44",
            "Virtanen et al., Lancet 1999;3:44",
        ):
            self.assertFalse(self.resolved(entry)["found"], entry)
        stretched = self.resolved(
            "Virtanen O. Barley cures every known disease of horses, cows and people. Agronomy 1999;3:44-50."
        )
        # the place is right and he who has signed it, and the title is another
        self.assertEqual(stretched.get("other"), "title")
        self.assertIs(
            self.resolved(
                "Virtanen O, Roe A. Barley cures every known disease of horses, cows and people. Agronomy 1999;3:44-50."
            ).get("other"),
            True,
        )

    def test_a_source_without_a_title_and_with_a_mistake(self):
        """The work is known though its page is another one, or missing, if two or more are named and all of them have
        signed it; the page is told. A work in another journal is only offered, though the author, the year, the volume
        and the page are those of the reference."""
        self.services.known["10.1000/waves"] = {
            **record("Waves on a frozen pond", "", 2001, "Pond Physics Letters", "Pond Phys. Lett.", "12", "354-358"),
            "author": [
                {"family": "Lindqvist", "given": "Mira"},
                {"family": "Brandt", "given": "Yuki"},
                {"family": "Ostrom", "given": "Ravi"},
            ],
        }
        self.services.known["10.1000/number"] = record(
            "Changes in the number of boats", "Quist", 1926, "Harbour", "Harb.", "118", "558-560"
        )
        for people, place, told in (
            ("M. Lindqvist, Y. Brandt, and R. Ostrom", "12, 345 (2001)", {"page": "354-358"}),
            ("M. Lindqvist and Y. Brandt", "12, 356 (2001)", {}),
            ("M. Lindqvist, Y. Brandt, and R. Ostrom", "12 (2001)", {}),
            ("M. Lindqvist and O. Fernsby", "12, 345 (2001)", None),
            ("M. Lindqvist", "12, 345 (2001)", None),
            ("M. Lindqvist and Y. Brandt", "13, 345 (2001)", None),
        ):
            work = self.resolved(entry := f"{people}, Pond Phys. Lett. {place}.")
            self.assertEqual((work["found"], work.get("differs")), (told is not None, told), entry)
            self.assertEqual(slips(work, entry), ["the services have it on page 354-358"] if told else [], entry)
        work = self.resolved("V. Quist, Proceedings of the Pond Society 118, 558 (1926).")
        self.assertEqual(
            (work["found"], near(work)),
            (
                False,
                "Crossref has a work of this author with the same year, volume and page in another journal, "
                "Harbour 118:558-560: \u201cChanges in the number of boats\u201d by Quist, 1926",
            ),
        )
        self.assertEqual(self.resolved("V. Quist, Proceedings of the Pond Society 118, 559 (1926).").get("near"), None)
        # the number of a paper is no page, page 1 is that of a copy, and a service has the volume before the number
        for page, said in (("107250", "345"), ("1-9", "345"), ("354-358", "107250"), ("12_345", "345")):
            self.services.known["10.1000/waves"]["page"] = page
            work = self.resolved(f"M. Lindqvist, Y. Brandt, and R. Ostrom, Pond Phys. Lett. 12, {said} (2001).")
            self.assertEqual((work["found"], work["differs"]), (True, {}), page)

    def test_what_a_pdf_has_glued_to_a_reference(self):
        """The words of a table behind the place are no title, and speak against nothing."""
        work = self.resolved(
            "Virtanen, O., et al., Agronomy, 3, 44, 1999 Values measured by the pupils Values known from other "
            "studies depth 0.16 days"
        )
        self.assertEqual((work["ids"], work["by"], work["other"]), ({"doi": "10.1000/barley"}, "place", False))

    def test_another_title_in_print(self):
        """arXiv has the paper under the title that the reference gives: that it has another one in the journal is a
        small thing. Before arXiv has answered it is not known."""
        self.services.known["10.1000/print"] = {
            **record(
                "Boats of paper and the study of thin ice",
                "Lindqvist",
                2009,
                "Journal of Ponds",
                "J Ponds",
                "80",
                "204-10",
            ),
            "author": [{"family": "Lindqvist", "given": "Mira"}, {"family": "Brandt", "given": "Yuki"}],
        }
        entry = (
            "Lindqvist M, Brandt Y. Boats of paper: constructions, sails and many other applications. J Ponds "
            "2009;80:204-10."
        )
        work = self.resolved(entry)
        self.assertEqual((work["other"], work.get("missed")), ("title", None))
        with mock.patch.dict(
            PREPRINTS,
            {
                "0806.00161": (
                    "Boats of paper: constructions, sails and many other applications",
                    ["Mira Lindqvist", "Yuki Brandt"],
                    2008,
                )
            },
        ):
            work = self.resolved(entry)
            self.assertEqual(
                (work["other"], work["ids"], work["differs"]),
                (False, {"doi": "10.1000/print"}, {"printed": "Boats of paper and the study of thin ice"}),
            )
            self.assertEqual(
                slips({"found": True, **work}, entry),
                [
                    "it was printed with another title than that of arXiv, which the reference gives: "
                    "\u201cBoats of paper and the study of thin ice\u201d"
                ],
            )
        self.services.failing.update({"/arxiv": [503] * 9, "/datacite": [503] * 9})
        self.assertEqual(self.resolved(entry)["missed"], ["arXiv"])

    def test_a_journal_by_its_first_letters(self):
        """As astronomers write: "MNRAS", "ARA&A", and "ApJL" for the letters that stand in the journal itself."""
        for title, journal, short, volume, page, place in (
            (
                "The first ponds",
                "Monthly Notices of the Royal Astronomical Society",
                "Mon. Not. R. Astron. Soc.",
                "457",
                "3356-3371",
                "MNRAS, 457, 3356",
            ),
            (
                "The first lakes",
                "Annual Review of Astronomy and Astrophysics",
                "Annu. Rev. Astron. Astrophys.",
                "42",
                "79-118",
                "ARA&A, 42, 79",
            ),
            ("The first seas", "The Astrophysical Journal", "ApJ", "527", "L5-L8", "ApJL, 527, L5"),
        ):
            self.services.known["10.1000/first"] = record(title, "Lindqvist", 2016, journal, short, volume, page)
            self.assertEqual(
                self.resolved(f"Lindqvist, M., & Brandt, Y. 2016, {place}")["ids"], {"doi": "10.1000/first"}, place
            )

    def test_a_name_in_two_scripts(self):
        """A publisher gives it in Latin letters and in Chinese ones at once."""
        self.services.known["10.1000/script"] = {
            **record(
                "Boats in the plasma of a pond",
                "",
                2024,
                "Pond Science and Technology",
                "Pond Sci. Technol.",
                "26",
                "104001",
            ),
            "author": [
                {"family": "LU \u8def", "given": "Mira \u5174\u5f3a"},
                {"family": "GAO \u9ad8", "given": "Yuki"},
            ],
        }
        work = self.resolved("Lu M, Gao Y 2024 Pond Science and Technology 26 104001")
        self.assertEqual((work["ids"], work["people"]), ({"doi": "10.1000/script"}, ["LU, Mira", "GAO, Yuki"]))

    def test_what_does_not_speak_against_a_work(self):
        """A DOI whose work has the journal, the volume and the page of the reference is that work, though a name is
        spelled otherwise, a group signs it, or its title is translated; a title of its own that the reference gives
        does speak."""
        self.services.known["10.1000/boson"] = record(
            "Observation of a new particle in the search for the Standard Model Higgs boson with a detector",
            "Aad",
            2012,
            "Physics Letters B",
            "Phys Lett B",
            "716",
            "1-29",
        )
        self.services.known["10.1000/star"] = record(
            "Elemental abundances in the halo of a galaxy", "Wojno", 2020, "The Astronomical Journal", "AJ", "159", "46"
        )
        for entry in (
            "ATLAS Collaboration, Phys. Lett. B 716 (2012) 1, doi:10.1000/boson",
            "ATLAS and CMS Collaborations, arXiv, Phys. Lett. (2013), doi:10.1000/boson",
            "Aadh G, Schmidt K, Vogel H, Weber M. Phys. Lett. B 716, 1 (2012), doi:10.1000/boson",
            "O. Virtanen, Mueller K. [On the sour soils of Finland and what grows on them in summer]. Agronomy "
            "1999;3:44-50.",
            "J. Woyno et al., AJ 159, 46 (2020). doi:10.1000/star",
        ):
            work = self.resolved(entry)
            self.assertEqual((work["found"], bool(work.get("other"))), (True, False), entry)
        self.assertEqual(self.resolved("J. Wojno, AJ 159, 46 (2020).")["ids"].get("doi"), "10.1000/star")
        for entry in (
            "Nobody C. Exercise halves recurrent stroke: a cohort study. Phys Lett B 2012;716:1-29. doi:10.1000/boson",
            "SPRINT Research Group. Exercise halves recurrent stroke in adults: a randomised trial. Stroke "
            "2022;1:7. doi:10.1000/boson",
            "Garcia Lopez A, Schmidt K. Phys. Rev. 5, 77 (1960). doi:10.1000/boson",
        ):
            self.assertTrue(self.resolved(entry).get("other"), entry)

    def test_a_title_alone(self):
        self.assertEqual(self.resolved("Aspirin and stroke: a trial", titled=True)["ids"].get("doi"), "10.1000/good")
        self.assertFalse(
            self.resolved("Aspirin and stroke: a trial of horses in Finland, repeated", titled=True)["found"]
        )

    def test_numbers_of_pubmed_and_arxiv(self):
        work = self.resolved("Roe. PMID: 30000")
        self.assertIsNone(self.works.at_pmc(work, ""))
        self.assertEqual(
            (work["ids"]["doi"], work["title"], work["found"]),
            ("10.1000/reinstated", "A study that stands again", True),
        )
        nothing = self.resolved("Nobody. PMID: 99999")
        self.works.at_pmc(nothing, "")
        self.assertEqual((nothing["found"], nothing["why"]), (False, "no such number at PubMed"))
        paper, other, gone = (
            self.resolved(e)
            for e in (
                "Wadden D. Fact or Fiction: Verifying Scientific Claims. arXiv:2104.12345",
                "Someone. How to grow tomatoes on a balcony in winter. arXiv:2104.12345",
                "Someone. arXiv:2004.99999",
            )
        )
        for work, entry in (
            (paper, "Wadden D. Fact or Fiction: Verifying Scientific Claims. 2020"),
            (other, "Someone. How to grow tomatoes on a balcony in winter."),
            (gone, ""),
        ):
            self.works.at_arxiv_api(work, entry)
        self.assertEqual(
            (paper["title"], paper["other"], paper["abstract"][:12]),
            ("Fact or Fiction: Verifying Scientific Claims", False, "We introduce"),
        )
        self.assertEqual((other["other"], gone["found"], gone["why"]), (True, False, "no such number at arXiv"))

    def test_a_paper_that_europe_pmc_does_not_give(self):
        """PubMed Central itself has the same file; and that no text comes says nothing of the search of Europe PMC."""
        entry = "Peto R. Aspirin and stroke: a trial. J Neurol 2018. doi:10.1000/good"
        plain = self.works.at_pmc(self.resolved(entry), entry)
        self.services.failing = {"/europepmc/PMC": [500] * 99}
        self.services.hits.clear()
        work = self.resolved(entry)
        self.assertEqual((self.works.at_pmc(work, entry), work["unreached"]), (plain, ""))
        self.assertEqual(
            [path for path in self.services.paths() if path.startswith("/ncbi")],
            ["/ncbi/efetch.fcgi?db=pmc&id=111&tool=SaysWhere&email=tests%40example.org"],
        )
        self.services.failing["/ncbi/"] = [500] * 99
        work = self.resolved(entry)
        self.assertEqual(
            (self.works.at_pmc(work, entry), work["unreached"]), (None, "Europe PMC answered with an error (500)")
        )
        self.assertEqual(self.works.at_europepmc.trouble, "")

    def test_a_service_that_falls_silent(self):
        """Those that wait for their turn do not each find out for themselves, or a list of a hundred references would
        take an hour; and the longer it is silent, the less often it is asked."""
        service, asked = Service("Europe PMC", CONTACT, 0.001, 1, {}), []

        def silent(request, timeout):
            asked.append(request.full_url)
            time.sleep(0.02)
            raise TimeoutError

        with mock.patch.object(service.opener, "open", silent):
            threads = [threading.Thread(target=service.get, args=(f"http://127.0.0.1:9/{n}",)) for n in range(20)]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join()
            self.assertEqual((len(asked), service.get("http://127.0.0.1:9/")), (3, (0, b"")))
            self.assertEqual(service.trouble, "Europe PMC did not answer")
            left = []
            for _ in range(5):  # each time that it is asked again, it is silent
                left.append(round((service.until - time.monotonic()) / 60))
                for _ in range(3):
                    service.until = 0.0
                    service.get("http://127.0.0.1:9/")
            self.assertEqual(left, [1, 2, 4, 8, 8])

    def test_an_error_is_no_answer(self):
        """Only "there is no such thing" says that a work does not exist. Of a service that answers with an error, or
        with some other page, the name is told, and nothing is said against the reference."""
        for path, entry, name in (
            ("/crossref/works", "Peto R. Aspirin and stroke: a trial. J Neurol 2018;5:1-9.", "Crossref"),
            ("/crossref/works/", "Peto R. doi:10.1000/good", "Crossref"),
            ("/handles/", "Nobody N. doi:10.9999/nowhere", "doi.org"),
            ("/europepmc/", "Roe. PMID: 99999", "Europe PMC"),
            ("/arxiv", "Someone. arXiv:2004.99999", "arXiv"),
            ("/openalex/", "Poe. doi:10.1000/closed", "OpenAlex"),
        ):
            for status in (500, 504, 403, 429, 200):
                self.services.failing, works = {path: [status] * 9}, self.services.works(openalex_key="a-key")
                work = works.resolve(identifiers(entry), entry)
                works.at_pmc(work, entry)
                if work["ids"].get("arxiv"):
                    works.at_arxiv_api(work, entry)
                works.open_copies(work)
                self.assertTrue(work["unreached"].startswith(name), (path, status, work["unreached"]))
                self.assertEqual((work["found"], work.get("why")), (True, None), (path, status))
        self.services.failing = {"/crossref/works": [504]}  # one stumble is got over
        work = self.resolved("Peto R. Aspirin and stroke: a trial. J Neurol 2018;5:1-9.")
        self.assertEqual((work["ids"].get("doi"), work["unreached"]), ("10.1000/good", ""))
        self.services.failing = {"/arxiv": [400]}  # so arXiv says that a number is none
        work = self.resolved("Someone. arXiv:2099.99999")
        self.works.at_arxiv_api(work)
        self.assertEqual((work["unreached"], work["why"]), ("", "no such number at arXiv"))

    def test_a_service_that_fails_is_left_alone(self):
        """For a minute, after three failures in a row, unless the person wants another try."""
        self.services.failing = {"/crossref/": [403] * 9}
        works = self.services.works(pause=0.001)
        self.assertEqual({works.resolve({"doi": "10.1000/good"})["unreached"][:8] for _ in range(6)}, {"Crossref"})
        self.assertEqual(len(self.services.hits), 3)
        self.services.failing = {}
        works.wake()
        self.assertEqual(works.resolve({"doi": "10.1000/good"})["unreached"], "")

    def test_services_that_cannot_be_reached(self):
        nowhere = "http://127.0.0.1:9"  # nothing listens there
        works = Works(
            CONTACT,
            crossref=nowhere,
            europepmc=nowhere,
            arxiv=nowhere,
            datacite=nowhere,
            openalex=nowhere,
            openlibrary=nowhere,
            handles=nowhere,
            pause=0.0,
            proxies={},
        )
        for entry in ("doi:10.1000/good", "Peto R. Aspirin and stroke: a trial. 2018."):
            work = works.resolve(identifiers(entry), entry)
            self.assertTrue(work.get("unreached"))
            self.assertNotEqual(work.get("why"), "no such DOI")


if __name__ == "__main__":
    unittest.main()
