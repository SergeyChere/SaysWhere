# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Cited works, against stand-ins of Crossref, doi.org, Europe PMC, arXiv and OpenAlex on this computer: identifiers, a
paper's text, notices, made-up references, references without a title, and services that cannot be reached."""

import re
import unittest

from sayswhere.reader import cut
from sayswhere.sentences import GAP, REF
from sayswhere.works import Works, identifiers, link_of, mended, paper_text, title_in, without_tags
from tests.sites import CONTACT, JATS, TEI, Services, record


class TextTests(unittest.TestCase):
    def test_identifiers(self):
        for entry, ids in (("Smith J. Lancet 2020. https://doi.org/10.1016/S0140-6736(20)30183-5.", {"doi": "10.1016/s0140-6736(20)30183-5"}),
                           ("Doe J. Nature 2001 (doi:10.1038/35012345). PMID: 12345678; PMCID: PMC7654321", {"doi": "10.1038/35012345", "pmid": "12345678", "pmcid": "PMC7654321"}),
                           ("https://arxiv.org/abs/2104.12345v6", {"arxiv": "2104.12345"}), ("https://doi.org/10.48550/arXiv.2104.12345", {"arxiv": "2104.12345"}),
                           ("https://pubmed.ncbi.nlm.nih.gov/31415926/", {"pmid": "31415926"}), ("A book of 2001, pages 10.1 to 12.", {})):
            self.assertEqual(identifiers(entry), ids)
        self.assertEqual(link_of({"pmcid": "PMC111"}), "https://pmc.ncbi.nlm.nih.gov/articles/PMC111/")

    def test_numbers_that_a_line_has_cut(self):
        for entry, ids in (("Tarr R. A long walk. arXiv:math/ 0211159, 2002.", {"arxiv": "math/0211159"}), ("Roe A. Sleep. arXiv:2104. 12345 [cs]", {"arxiv": "2104.12345"})):
            self.assertEqual(identifiers(entry), ids)
        for entry, doi, whole in (("Bell J. Boards. Disc Math 2009. doi:10.1016/j.disc. 2007.12.043.", "10.1016/j.disc", "10.1016/j.disc.2007.12.043"), ("doi: 10.1007/978-3- 540-1234_5, p. 7", "10.1007/978-3-", "10.1007/978-3-540-1234_5"),
                                  ("doi:10.1000/one. Accessed in May.", "10.1000/one", ""), ("doi:10.1000/one", "10.1000/one", ""), ("Roe A. Sleep. 2004.", "10.1000/one", "")):
            self.assertEqual(mended(entry, doi), whole, entry)

    def test_the_title_in_a_reference(self):
        for entry, title in (("Smith J, Lee K. Videos and their makers in the north. Online Culture 2020;3:40-55.", "Videos and their makers in the north"), ("Smith, J., & Roe, L. (2020). Videos and their makers. Online Culture, 3, 40-55.", "Videos and their makers"),
                             ("A. Smith and B. Roe. Is a video a picture that moves? Culture, 5:1-9, 2010.", "Is a video a picture that moves"), ("Davis A, \u201cThe Art of Requirements Triage\u201d, IEEE Computer 36", "The Art of Requirements Triage"),
                             ("O. Virtanen, Agron. 3, 44-50 (1999).", "")):
            self.assertEqual(title_in(entry), title, entry)

    def test_a_papers_text(self):
        """The numbers of references and the formulas go, and a gap stands where each was; the name of a table stays."""
        title, text = paper_text(JATS.encode())
        self.assertEqual(title, "Aspirin and stroke: a trial")
        self.assertIn(f"by a fifth over five years{REF}. Bleeding was more common in the aspirin group{REF}, see Table 2.", text)
        self.assertIn(f"The dose was{GAP} x{GAP} a day.", text)
        self.assertTrue(text.startswith("We tested aspirin in 1,200 adults.\n\nResults\n\nDaily aspirin"))
        for absent in ("not text", "An older trial", "A journal"):
            self.assertNotIn(absent, text)
        reviews = JATS.replace("</article>", "<sub-article><front-stub><article-title>A review</article-title></front-stub><body><p>The trial is badly told, says who has read it.</p></body></sub-article>"
                               "<response><body><p>We have told it anew.</p></body></response></article>")
        self.assertEqual(paper_text(reviews.encode()), (title, text))  # what reviewers said is not what the paper says
        typed = (b'<?xml version="1.0"?><!DOCTYPE article PUBLIC "-//NLM//DTD JATS v1.2//EN" "JATS.dtd">'
                 b"<article><body><p>Fish &amp; chips cost 5&nbsp;&euro;, a &beta;-test &unknown; said.</p></body></article>")
        self.assertEqual(paper_text(typed)[1], "Fish & chips cost 5 \u20ac, a \u03b2-test said.")  # named characters
        powers = ("<article><body><p>We gave 5 \u00d7 10<sup>5</sup> cells per m<sup>2</sup> in 8<sup><italic>n</italic></sup> ways<sup>{}</sup>.</p></body></article>")
        self.assertEqual(paper_text(powers.format('<xref ref-type="bibr">12</xref>').encode())[1], f"We gave 5 \u00d7 10{GAP}^5{GAP} cells per m{GAP}^2{GAP} in 8{GAP}^n{GAP} ways{REF}.")
        self.assertIn(f"ways{REF}.", paper_text(powers.format("12").encode())[1])  # a paper that does not mark its references
        self.assertEqual(without_tags("About 10<sup>5</sup> cells, the 5<jats:sup>th</jats:sup> time."), f"About 10{GAP}^5{GAP} cells, the 5th time.")
        self.assertEqual(without_tags("<h4>Aim</h4>  To help. <h4>Methods</h4>  We <i>asked</i>. "), "Aim\n\nTo help.\n\nMethods\n\nWe asked.")  # as Europe PMC writes


    def test_a_box_inside_a_paragraph(self):
        """PubMed Central puts a box, a list or a longer quotation inside the paragraph beside which it stands: its headings and its
        paragraphs are none of that paragraph's sentences."""
        box = ("<boxed-text><sec><title>Research in short</title><sec><title>What was known</title><p>A study<xref ref-type='bibr'>3</xref> has claimed it.</p></sec>"
               "<sec><title>What this study adds</title><p>It is so in <italic>five</italic> towns.</p></sec></sec></boxed-text>")
        points = "<list><list-item><p>Who walks lives longer.</p></list-item><list-item><p>Who sits does not.</p></list-item></list>"
        for inside, said in ((f"<p>{box}</p>", []), (f"<p>We asked in five towns. {box} They told us.</p>", ["We asked in five towns.", "They told us."]), (box, [])):
            want = [*said[:1], "Research in short", "What was known", f"A study{REF} has claimed it.", "What this study adds", "It is so in five towns.", *said[1:]]
            self.assertEqual(paper_text(f"<article><body><sec>{inside}</sec></body></article>".encode())[1].split("\n\n"), want)
        listed = paper_text(f"<article><body><sec><p>We found two things: {points}</p></sec></body></article>".encode())[1]
        self.assertEqual([one["text"] for one in cut(listed)], ["We found two things:", "Who walks lives longer.", "Who sits does not."])

    def test_formulas(self):
        maths = lambda inside: f'<math xmlns="http://www.w3.org/1998/Math/MathML"><mrow>{inside}</mrow></math>'  # noqa: E731
        for inside, said in ((maths("<mi>p</mi><mo>&lt;</mo><mn>0.05</mn>"), "p<0.05"), (maths("<msup><mi>n</mi><mn>2</mn></msup>"), "n^2"), (maths("<mfrac><mn>1</mn><mn>2</mn></mfrac><mo>\u2062</mo><mi>n</mi>"), "1/2n"),
                             (maths("<msup><mn>2</mn><mrow><mi>n</mi><mo>-</mo><mn>1</mn></mrow></msup>"), "2^(n-1)"), (maths("<mi>n</mi><mi>log</mi><mi>n</mi>"), "n log n"), (maths("<munderover><mo>\u2211</mo><mi>i</mi><mi>n</mi></munderover>"), "\u2026"),
                             ("<tex-math>\\documentclass[12pt]{minimal} \\usepackage{amsmath} \\begin{document}$$p\\leq 0.05$$\\end{document}</tex-math>" + maths("<mi>x</mi>"), "p\u22640.05"), ("<italic>x</italic> = 3", "x=3"), ("<graphic/>", "\u2026")):
            for name in ("inline-formula", "disp-formula"):
                xml = f"<article><body><p>It was <{name}>{inside}</{name}> there.</p></body></article>"
                self.assertEqual(paper_text(xml.encode())[1], f"It was{GAP} {said}{GAP} there.", xml)

    def test_a_paper_out_of_a_pdf(self):
        """In TEI, as GROBID writes it: it marks the sentences, and leaves out the space between two of them. An older one is in small
        letters, inside a page of HTML."""
        said = (f"We asked who walks.\n\nResults\n\nWalking for half an hour a day helped many people to recover their speech{REF}, as Poe{REF} had said, see Figure 2. "
                f"They were asked in Lyon{REF}. Nobody was asked twice.")
        self.assertEqual(paper_text(TEI.encode()), ("A study whose open copy is a file", said))
        older = re.sub(r"</?\w+", lambda m: m.group().lower(), TEI.split("?>", 1)[1])
        self.assertEqual(paper_text(f"<html><body>{older}</body></html>".encode())[1], said)


class WorksTests(unittest.TestCase):
    def setUp(self):
        self.services = Services()
        self.addCleanup(self.services.close)
        self.works = self.services.works()

    def resolved(self, entry: str, titled: bool = False) -> dict:
        return self.works.resolve(identifiers(entry), entry, titled)

    def test_notices(self):
        retracted, again, corrected = (self.resolved(f"Roe. doi:10.1000/{doi}") for doi in ("retracted", "reinstated", "closed"))
        self.assertEqual((retracted["retracted"], retracted["notices"]),
                         (True, [{"type": "retraction", "label": "Retraction", "date": "2019-07-26", "url": "https://doi.org/10.1000/notice"}]))
        self.assertEqual((again["retracted"], [n["type"] for n in again["notices"]]), (False, ["retraction", "reinstatement"]))
        self.assertEqual((corrected["retracted"], [n["type"] for n in corrected["notices"]]), (False, ["correction"]))
        self.assertTrue(all(CONTACT in agent and "SaysWhere/" in agent for _, _, agent in self.services.hits))
        self.assertTrue(any("mailto=tests%40example.org" in path for path in self.services.paths() if path.startswith("/crossref")))

    def test_references_that_are_not_what_they_say(self):
        """A DOI that does not exist, another work's DOI and a real title stretched are not "found"; a genuine reference
        is, also with a DOI of another agency than Crossref, a shortened title, or no title at all."""
        for entry in ("Peto R. Aspirin and stroke: a trial. J Neurol 2018. doi:10.1000/good", "Peto R, et al. Aspirin and stroke: a trial. J Neurol 2018;5:1-9.",
                      "Peto R. Aspirin. J Neurol 2018. doi:10.1000/good", "R. Peto, J. Neurol. 5, 1 (2018), doi:10.1000/good",
                      "Lee A. Stroke scans, a data set. Zenodo 2022. doi:10.5281/zenodo.123456"):
            work = self.resolved(entry)
            self.assertTrue(work["found"] and not work.get("other"), entry)
        for entry, why in (("Fabricated A. Low-dose aspirin equals high dose. Lancet 2021. doi:10.9999/no-such-2021", "no such DOI"),
                           ("Ghost D. Aspirin and stroke in outer space: a randomised trial. Radiology 2023;301:12-19.", "not at Crossref"),
                           ("Phantom E. Sleep doubles the speed of recovery. Neurology 2020;95:1-9.", "not at Crossref")):
            work = self.resolved(entry)
            self.assertEqual((work["found"], work.get("why")), (False, why), entry)
        other = self.resolved("Nobody C. Exercise halves recurrent stroke: a cohort study. Stroke 2022. doi:10.1000/barley")
        self.assertEqual((other["found"], other.get("other"), other["title"]), (True, True, "Soil acidity and the growth of barley in northern Finland"))

    def test_before_a_doi_is_said_not_to_exist(self):
        """A line may have cut it: what stands behind the space is tried with it, and only then is anything said."""
        self.services.known["10.1000/film.2007.12.043"] = record("Families on the screen of a small town", "Lee", 2007)
        cut = self.resolved("Lee A. Families on the screen of a small town. J Neurol 2007. doi:10.1000/film. 2007.12.043.")
        self.assertEqual((cut["found"], cut["ids"], cut["title"]), (True, {"doi": "10.1000/film.2007.12.043"}, "Families on the screen of a small town"))
        self.services.known["10.1000/film"] = record("Something else that is about horses", "Roe", 1990)  # what is left of it may be another work's
        self.assertFalse(self.resolved("Lee A. Families on the screen of a small town. J Neurol 2007. doi:10.1000/film. 2007.12.043.").get("other"))

    def test_a_number_alone_describes_no_work(self):
        """An address or a number, with the day when it was seen at most, says nothing that could speak against the work; a name with
        a journal does."""
        for entry in ("https://doi.org/10.1000/barley", "http://dx.doi.org/10.1000/barley", "doi:10.1000/barley", "10.1000/barley", "[3] https://doi.org/10.1000/barley.", "Available from: https://doi.org/10.1000/barley (accessed 12 May 2023).",
                      "https://doi.org/10.1000/barley. Accessed March 5, 2021", "https://doi.org/10.1000/barley; May 2021.", "Virtanen. https://doi.org/10.1000/barley", "https://www.agronomy.example/articles/soils/north/10.1000/barley"):
            work = self.resolved(entry)
            self.assertEqual((work["title"][:12], work["other"]), ("Soil acidity", False), entry)
        for entry in ("Smith J. J Neurol 2018;5:1-9. https://doi.org/10.1000/barley", "Smith J. Aspirin and stroke in older adults. 2018. Available from: https://doi.org/10.1000/barley (accessed 12 May 2023)."):
            self.assertTrue(self.resolved(entry)["other"], entry)
        self.services.hits.clear()
        self.assertEqual(self.resolved("Peto R. Aspirin and stroke: a trial. doi:10.1000/good. 2018;5:1-9.")["ids"], {"doi": "10.1000/good"})
        self.assertEqual(len(self.services.hits), 1)  # a number that is right is asked for once
        self.assertEqual(self.resolved("Nobody N. A paper. doi:10.9999/no-such. 2021;5:1-9.")["why"], "no such DOI")

    def test_a_chapter(self):
        """Crossref has the titles of chapters with their numbers, which nobody cites."""
        self.services.known["10.1000/chapter"] = record("Chapter 7. Proof Complexity and SAT Solving", "Buss", 2021, "Handbook", "Handbook", "336", "233-350")
        self.assertEqual(self.resolved("Buss S., Nordstrom J. Proof complexity and SAT solving. Handbook of Satisfiability, IOS Press, 2021, 233-350.")["ids"].get("doi"), "10.1000/chapter")

    def test_a_second_source(self):
        """What Crossref does not have is looked for at OpenAlex, with a key, before it is said to be found nowhere."""
        book, data = "Bridge M. A handbook of rivers and their bridges. Oslo Press; 1987.", "River O. Counts of the rivers of the north. Zenodo; 2021."
        self.assertEqual((self.resolved(book)["why"], [path for path in self.services.paths() if path.startswith("/openalex")]), ("not at Crossref", []))
        self.works.openalex_key = "a-key"
        found = self.resolved(book)
        self.assertEqual([found[k] for k in ("found", "ids", "title", "author", "year", "link", "openalex")], [True, {}, "A handbook of rivers and their bridges", "Bridge", 1987, "https://library.example.org/rivers", "W77"])
        self.assertEqual((self.resolved(data)["ids"], self.resolved(data)["found"]), ({"doi": "10.5281/zenodo.77"}, True))
        for entry in ("Lake M. A handbook of rivers and their bridges. Oslo Press; 1987.", "Bridge M. A handbook of rivers and their bridges, volume two, on lakes. Oslo Press; 1999.", "Bridge M. Rivers. 1987."):
            self.assertEqual((self.resolved(entry)["found"], self.resolved(entry)["why"]), (False, "not at Crossref, nor at OpenAlex"), entry)
        self.services.failing = {"/openalex/": [500] * 9}
        self.assertEqual((self.resolved(book)["why"], self.resolved(book)["unreached"]), ("not at Crossref", ""))

    def test_a_work_with_the_same_title(self):
        """A reference with a slip in its year or its first author is not found as it is written. The work that has its very title is
        told, with what is different, and is not taken for it; a title of a few words, which many works have, is not enough."""
        for entry, differs in (("Virtanen O. Soil acidity and the growth of barley in northern Finland. Agronomy 1989;3:44-50.", "year"),
                               ("Koskinen O. Soil acidity and the growth of barley in northern Finland. Agronomy 1999;3:44-50.", "first author"),
                               ("Koskinen O. Soil acidity and the growth of barley in northern Finland. Agronomy 1989;3:44-50.", "first author and year")):
            work = self.resolved(entry)
            self.assertEqual((work["found"], work["why"], work["ids"], work["near"]), (False, "not at Crossref", {}, {"doi": "10.1000/barley", "author": "Virtanen", "year": 1999, "differs": differs}), entry)
        for entry in ("Virtanen O. Soil acidity and the growth of oats in southern Finland. Agronomy 1989;3:44-50.", "Ghost D. Aspirin and stroke: a trial. Radiology 2023;301:12-19."):
            self.assertNotIn("near", self.resolved(entry), entry)
        self.assertNotIn("near", self.resolved("Virtanen O. Soil acidity and the growth of barley in northern Finland. Agronomy 1999;3:44-50."))

    def test_what_cannot_be_told(self):
        """A title in another alphabet; a title of one word; a page with a letter; papers that all begin at page 1."""
        self.assertFalse(self.resolved("\u0418\u0432\u0430\u043d\u043e\u0432 \u0418. \u0418. \u0421\u043e\u043d \u0438 \u0440\u0435\u0447\u044c \u0443 \u0432\u0437\u0440\u043e\u0441\u043b\u044b\u0445. \u0412\u043e\u043f\u0440\u043e\u0441\u044b, 2017. doi:10.1000/good").get("other"))
        self.services.known.update({"10.1000/short": record("Torticollis", "Simmons", 1915, "JAMA", "JAMA", "64", "645a"), "10.1000/one": record("A first", "Wang", 2021, "Aerospace", "Aerosp", "2021", "1-12"),
                                    "10.1000/two": {**record("Sleep in space", "Wang", 2021, "Aerospace", "Aerosp", "2021", "1-9"), "author": [{"family": "Wang"}, {"family": "Zhou"}]}})
        self.assertEqual(self.resolved("Simmons HJ. Torticollis. JAMA 1915;64:645.")["ids"].get("doi"), "10.1000/short")
        self.assertFalse(self.resolved("Simmons HJ. A cure for torticollis in horses. The Lancet 1915;7:12.")["found"])
        self.assertEqual(self.resolved("HJ Simmons, JAMA 64, 645 (1915)")["ids"].get("doi"), "10.1000/short")
        self.assertEqual(self.resolved("W. Wang, Q. Zhou, Aerosp. 2021, 1 (2021)")["ids"].get("doi"), "10.1000/two")
        self.assertNotEqual(self.resolved("W. Wang, B. Roe, Aerosp. 2021, 1 (2021)")["ids"].get("doi"), "10.1000/two")

    def test_a_source_without_a_title(self):
        """By its first author, journal, year, volume and first page: all of them must agree."""
        for entry in ("Virtanen et al., Agronomy 1999;3:44", "O. Virtanen, Agron. 3, 44-50 (1999).", "Virtanen, Agronomy 3 (1999) 44"):
            work = self.resolved(entry)
            self.assertEqual((work["found"], work["ids"].get("doi"), work.get("by"), work.get("other")), (True, "10.1000/barley", "place", False), entry)
        for entry in ("Virtanen et al., Agronomy 1999;3:45", "Virtanen et al., Agronomy 1999;4:44", "Virtanen et al., Agronomy 2009;3:44", "Koskinen et al., Agronomy 1999;3:44",
                      "Virtanen et al., Lancet 1999;3:44"):
            self.assertFalse(self.resolved(entry)["found"], entry)
        stretched = self.resolved("Virtanen O. Barley cures every known disease of horses, cows and people. Agronomy 1999;3:44-50.")
        self.assertTrue(stretched.get("other"))  # the place is right and the title is another

    def test_what_does_not_speak_against_a_work(self):
        """A DOI whose work has the journal, the volume and the page of the reference is that work, though a name is spelled
        otherwise, a group signs it, or its title is translated; a title of its own that the reference gives does speak."""
        self.services.known["10.1000/boson"] = record("Observation of a new particle in the search for the Standard Model Higgs boson with a detector", "Aad", 2012,
                                                      "Physics Letters B", "Phys Lett B", "716", "1-29")
        self.services.known["10.1000/star"] = record("Elemental abundances in the halo of a galaxy", "Wojno", 2020, "The Astronomical Journal", "AJ", "159", "46")
        for entry in ("ATLAS Collaboration, Phys. Lett. B 716 (2012) 1, doi:10.1000/boson", "ATLAS and CMS Collaborations, arXiv, Phys. Lett. (2013), doi:10.1000/boson",
                      "Aadh G, Schmidt K, Vogel H, Weber M. Phys. Lett. B 716, 1 (2012), doi:10.1000/boson",
                      "O. Virtanen, Mueller K. [On the sour soils of Finland and what grows on them in summer]. Agronomy 1999;3:44-50.", "J. Woyno et al., AJ 159, 46 (2020). doi:10.1000/star"):
            work = self.resolved(entry)
            self.assertEqual((work["found"], bool(work.get("other"))), (True, False), entry)
        self.assertEqual(self.resolved("J. Wojno, AJ 159, 46 (2020).")["ids"].get("doi"), "10.1000/star")
        for entry in ("Nobody C. Exercise halves recurrent stroke: a cohort study. Phys Lett B 2012;716:1-29. doi:10.1000/boson",
                      "SPRINT Research Group. Exercise halves recurrent stroke in adults: a randomised trial. Stroke 2022;1:7. doi:10.1000/boson",
                      "Garcia Lopez A, Schmidt K. Phys. Rev. 5, 77 (1960). doi:10.1000/boson"):
            self.assertTrue(self.resolved(entry).get("other"), entry)

    def test_a_title_alone(self):
        self.assertEqual(self.resolved("Aspirin and stroke: a trial", titled=True)["ids"].get("doi"), "10.1000/good")
        self.assertFalse(self.resolved("Aspirin and stroke: a trial of horses in Finland, repeated", titled=True)["found"])

    def test_numbers_of_pubmed_and_arxiv(self):
        work = self.resolved("Roe. PMID: 30000")
        self.assertIsNone(self.works.at_pmc(work, ""))
        self.assertEqual((work["ids"]["doi"], work["title"], work["found"]), ("10.1000/reinstated", "A study that stands again", True))
        nothing = self.resolved("Nobody. PMID: 99999")
        self.works.at_pmc(nothing, "")
        self.assertEqual((nothing["found"], nothing["why"]), (False, "no such number at PubMed"))
        paper, other, gone = (self.resolved(e) for e in ("Wadden D. Fact or Fiction: Verifying Scientific Claims. arXiv:2104.12345",
                                                         "Someone. How to grow tomatoes on a balcony in winter. arXiv:2104.12345", "Someone. arXiv:2004.99999"))
        for work, entry in ((paper, "Wadden D. Fact or Fiction: Verifying Scientific Claims. 2020"), (other, "Someone. How to grow tomatoes on a balcony in winter."), (gone, "")):
            self.works.at_arxiv_api(work, entry)
        self.assertEqual((paper["title"], paper["other"], paper["abstract"][:12]), ("Fact or Fiction: Verifying Scientific Claims", False, "We introduce"))
        self.assertEqual((other["other"], gone["found"], gone["why"]), (True, False, "no such number at arXiv"))

    def test_an_error_is_no_answer(self):
        """Only "there is no such thing" says that a work does not exist. Of a service that answers with an error, or with
        some other page, the name is told, and nothing is said against the reference."""
        for path, entry, name in (("/crossref/works", "Peto R. Aspirin and stroke: a trial. J Neurol 2018;5:1-9.", "Crossref"), ("/crossref/works/", "Peto R. doi:10.1000/good", "Crossref"),
                                  ("/handles/", "Nobody N. doi:10.9999/nowhere", "doi.org"), ("/europepmc/", "Roe. PMID: 99999", "Europe PMC"),
                                  ("/arxiv", "Someone. arXiv:2004.99999", "arXiv"), ("/openalex/", "Poe. doi:10.1000/closed", "OpenAlex")):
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
        works = Works(CONTACT, crossref=nowhere, europepmc=nowhere, arxiv=nowhere, openalex=nowhere, handles=nowhere, pause=0.0, proxies={})
        for entry in ("doi:10.1000/good", "Peto R. Aspirin and stroke: a trial. 2018."):
            work = works.resolve(identifiers(entry), entry)
            self.assertTrue(work.get("unreached"))
            self.assertNotEqual(work.get("why"), "no such DOI")


if __name__ == "__main__":
    unittest.main()
