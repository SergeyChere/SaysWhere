# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The sources of a manuscript, read ahead from stand-ins of the services and small sites on this computer: what each of
them is, what was read of it, the places closest to a phrase, and the words by which a browser finds a place."""

import contextlib
import io
import threading
import time
import unittest
from unittest import mock
from urllib.parse import unquote

from sayswhere.commands import services as command
from sayswhere.files.web import parse_html
from sayswhere.files.xml import paper_text
from sayswhere.net.fetch import Web
from sayswhere.net.request import Limits
from sayswhere.references.reading.numbers import identifiers
from sayswhere.sources.cutting import as_text, cut, from_file, is_it
from sayswhere.sources.finder import ADDRESS
from sayswhere.sources.jumping import jump
from sayswhere.sources.places import find, pages_named, places
from sayswhere.sources.reader import Reader
from sayswhere.text.citing import relays
from sayswhere.text.languages import language
from sayswhere.text.marks import GAP, REF
from sayswhere.text.ranking import scores
from sayswhere.text.words import keys
from tests import sites
from tests.made import column, make_pdf
from tests.sites import CONTACT, FILLER, HTML, JATS, TEI, Services, Site, html, near_web, notice, record

LONG = "".join(
    f"<p>In town number {n} the nurses of the trial wrote down what every family ate and how far it walked.</p>"
    for n in range(120)
)


class PlaceTests(unittest.TestCase):
    def test_a_number_is_one_word(self):
        """0.5 is neither 0 nor 5; and it is the same number however it is written, with a formula around it or none,
        and with its point in the middle of the line, as The Lancet prints it; a power of ten beside a point is a
        product."""
        for one, other in (
            ("0.5", "0,50"),
            ("1,200", "1200"),
            ("12.40", "12.4"),
            ("5.0", "5"),
            ("1.39", "1\u00b739"),
            ("1.1", "1\u00b710"),
            ("2 10 6", "2\u00b710^6"),
        ):
            self.assertEqual(keys(one), keys(other), (one, other))
        self.assertEqual((keys("0.5"), keys("5 of 0"), keys("10mg")), ({"0.5"}, {"5", "0"}, {"10"}))
        sentences = cut(
            "The yield was 5 tonnes in 0 of 4 years. The farms of the plain keep a book of their plots. The "
            "yield was 0.5 tonnes. Every farm was counted twice."
        )
        self.assertEqual(places("They found a yield of 0.5 tonnes.", sentences)[0]["text"], "The yield was 0.5 tonnes.")
        first = places(
            "The hazard ratio was 1.39 for five more apples a day.",
            cut(
                "The hazard ratio was 1\u00b702 for pears. The hazard ratio was 1\u00b739 for apples. The hazard "
                "ratio was 1\u00b711 for plums. The hazard ratio was 1\u00b75 for five more plums a day."
            ),
        )[0]
        self.assertEqual(
            (first["text"], [first["text"][a:b] for a, b in first["words"]]),
            ("The hazard ratio was 1\u00b739 for apples.", ["hazard", "ratio", "1\u00b739", "apples"]),
        )
        others = "".join(
            f"<p>The number of plots grows with every year of the count, as farm {n} says.</p>" for n in range(30)
        )
        page = parse_html(
            others
            + r'<p>We prove a lower bound of <math alttext="0.5n"><mn>0.5</mn><mi>n</mi></math> here.</p>'
            + others
        ).text
        found = places(
            "Every farm of n plots has at least 0.5n bare ones, a number that no count has beaten.", cut(page)
        )
        self.assertIn("We prove a lower bound of 0.5n here.", [one["text"] for one in found])
        self.assertEqual(
            [one["text"][a:b] for one in found if "bound" in one["text"] for a, b in one["words"]], ["0.5"]
        )

    def test_places_that_are_equally_close(self):
        """Two sentences that share as much with the phrase are equal to the last digit, or their order would be a
        matter of chance: a set gives its words in another order every time that Python is started."""
        for n in range(40):
            pairs = [(f"one{n}{kind}", f"two{n}{kind}") for kind in "abcdefgh"]
            others = [set(pair) for often, pair in enumerate(pairs, 1) for _ in range(often)]
            first, second = scores(
                {word for pair in pairs for word in pair},
                [{one for one, _ in pairs}, {two for _, two in pairs}, *others],
            )[:2]
            self.assertEqual(first, second)

    def test_the_closest_places_first(self):
        text = (
            "We grew barley.\nAspirin lowered the risk of stroke by a fifth. Bleeding was rare in both groups of "
            "adults.\nThe stroke unit was in Lyon."
        )
        sentences = cut(text)
        found = places("Aspirin lowers the risk of stroke", sentences)
        self.assertEqual(
            [p["text"] for p in found],
            [
                "Aspirin lowered the risk of stroke by a fifth.",
                "The stroke unit was in Lyon.",
                "We grew barley.",
                # of a short text everything is shown
                "Bleeding was rare in both groups of adults.",
            ],
        )
        self.assertEqual(
            [found[0]["text"][a:b] for a, b in found[0]["words"]], ["Aspirin", "lowered", "risk", "stroke"]
        )
        many = cut("\n".join(f"Aspirin and stroke, sentence number {n}." for n in range(30)))
        self.assertEqual((len(places("aspirin and stroke", many)), len(places("barley", many))), (10, 0))

    def test_the_beginning_of_a_paper(self):
        """What others cite of a paper mostly stands in its title and its abstract: a sentence there that shares two
        words of three with the phrase goes before one of the methods that shares them all, but not one that shares a
        single word."""
        town = [f"Town number {n} keeps a book of its bridges." for n in range(2, 60)]
        early, late, little = (
            "Boats of paper leak within an hour.",
            "The boats of paper that leak were dried on the pond.",
            "The pond was dug by hand.",
        )

        def found(*said):
            return [one["text"] for one in places("Boats leak on every pond", cut("\n".join(said)), 2)]

        self.assertEqual(found(town[0], early, *town[1:], late), [early, late])
        self.assertEqual(found(town[0], little, *town[1:], late), [late, little])
        self.assertEqual(found(*town, early, late), [late, early])

    def test_a_word_that_all_sources_have(self):
        """ "Result" and "particularly" may stand but once in a source, and say nothing of it all the same: every paper
        has them."""
        town = [f"Town number {n} keeps a book of its bridges." for n in range(2, 30)]
        empty, meant = "The result was particularly clear.", "Boats of paper leak."

        def found(**more):
            return places("As a result boats leak particularly", cut("\n".join([*town, empty, meant])), 1, **more)[0][
                "text"
            ]

        self.assertEqual((found(), found(common={"result": 1.0, "particu": 0.9, "boat": 0.1})), (empty, meant))

    def test_a_board_drawn_with_letters(self):
        """The text of a PDF holds the squares of a chess board as letters: its rows are numbered, and it is no place.
        The person finds it by its words all the same."""
        board = (
            " ".join(f"{8 - n} {'0Z0Z0Z0Z' if n % 2 == 0 else 'Z0ZKZ0Z0'}" for n in range(8))
            + " a b c d e f g h, the first row"
        )
        sentences = cut(
            "\n".join(
                [f"The judges of town number {n} came by train." for n in range(30, 60)]
                + ["The judges sat in the first row of the hall, and saw every move.", board]
            )
        )
        found = places("Within 4 hours the 8 judges in the first row had seen 7 of the 20 moves", sentences)
        self.assertEqual(
            (found[0]["text"], board in [one["text"] for one in found]),
            ("The judges sat in the first row of the hall, and saw every move.", False),
        )
        self.assertEqual([one["text"] for one in find("first row", sentences)], [sentences[-2]["text"], board])
        for said in (
            "The marks H3K4me3, H3K27ac, H3K9me3 and H3K36me3 were seen.",
            "H3K4me3 H3K27ac H3K9me3 H3K36me3 row",
            "8 4 7 2 1 0 0 12",
            "It is 0Z0Z0Z0Z here.",
        ):
            self.assertEqual(
                places("The mark H3K4me3 was seen in row 8, it is here", [{"text": said}, *sentences])[0]["text"], said
            )

    def test_words_that_begin_as_little_ones_do(self):
        """ "Therapy" begins as "there" does, and "withdrawal" as "with": only the little words themselves say nothing."""
        bridges = [{"text": f"The town has {n} bridges and a river."} for n in range(2, 32)]
        found = places(
            "Therapy withdrawal leads to overdose",
            [*bridges[:9], {"text": "Therapy withdrawal was linked to overdose."}, *bridges[9:]],
        )
        self.assertEqual([one["n"] for one in found], [9])
        self.assertEqual(
            keys(
                "There they were with others, over there, within and without them, whereas those which would, "
                "could; therefore the other is mostly moreover"
            ),
            set(),
        )
        self.assertEqual(keys("Это является и они являются, которые также"), set())

    def test_every_place_with_the_words_that_the_person_types(self):
        sentences = cut(
            "Aspirin lowered the risk by 0.5 a year. Cafés were open. The risk of bleeding rose.\nNobody took "
            "aspirin at risk of a bleed. It was 5 or 0. It was 1\u00b739 then."
        )

        def said(words):
            return [(one["n"], [one["text"][a:b] for a, b in one["words"]]) for one in find(words, sentences)]

        self.assertEqual(said("risk"), [(0, ["risk"]), (2, ["risk"]), (3, ["risk"])])
        self.assertEqual(said("Bleed RISK"), [(2, ["risk", "bleeding"]), (3, ["risk", "bleed"])])
        self.assertEqual(
            (said("cafe"), said("0.5"), said("horse"), said(" ,"), said("isk")),
            ([(1, ["Cafés"])], [(0, ["0.5"])], [], [], []),
        )
        self.assertEqual(
            (said("1.39"), said("1\u00b739"), said("39")), ([(5, ["1\u00b739"])], [(5, ["1\u00b739"])], [])
        )
        self.assertEqual(len(find("risk", sentences, 2)), 2)

    def test_addresses(self):
        for entry, address in (
            ("OEIS, oeis.org/A000045, 2026.", "oeis.org/A000045,"),
            ("See www.example.org.", "www.example.org"),
            ("At example.org, 2020.", "example.org"),
            ("https://x.org/a b", "https://x.org/a"),
            ("J.Org.Chem. 2001;5:1.", None),
            ("doi:10.1000/film.org/a", None),
            ("a.smith@example.org", None),
            ("e.g. this one, i.e. that.", None),
            ("Vol.3/4, pp.5", None),
        ):
            self.assertEqual(next(iter(ADDRESS.findall(entry)), None), address, entry)

    def test_the_words_for_the_browser(self):
        """5 to 8 whole words in a row, from a piece where nothing was left out, found once in the source."""
        text = (
            f"Aspirin lowered the risk of stroke in the first trial{GAP}. Aspirin lowered the risk of stroke in the second trial of adults{GAP}, "
            f"by 20% at 100{GAP}^2{GAP} mg. Short{GAP} one{GAP} here{GAP} only{GAP}.\nThe \u201cgood\u201d nurses, in Lyon, wrote down what it cost. The well-known price was 1,200 euro."
        )
        sentences = cut(text)
        want = keys("aspirin lowers the risk of stroke")
        said = [unquote(jump(sentences, i, want)) for i in range(4)]
        self.assertEqual(
            said[:3],
            [":~:text=lowered the risk of stroke in the first", ":~:text=lowered the risk of stroke in the second", ""],
        )
        self.assertEqual(jump(sentences, 3, set()), ":~:text=nurses%2C%20in%20Lyon%2C%20wrote%20down%20what%20it")
        self.assertEqual(jump(sentences, 4, set()), ":~:text=The%20well%2Dknown%20price%20was")
        for one, words in zip(sentences, said):
            words = words.removeprefix(":~:text=")
            self.assertEqual("\n".join(s["text"] for s in sentences).count(words) if words else 1, 1)
            self.assertTrue(not words or any(words in piece for piece in one["text"].split(GAP)))
            self.assertFalse(words.endswith("trial"))  # a word that touches what was left out is not whole on the page
        self.assertEqual(
            jump(cut(f"Aspirin lowers the risk{GAP}. It is so."), 0, want), ":~:text=Aspirin%20lowers%20the"
        )

    def test_a_file_that_the_person_gave(self):
        body = column(
            [
                "Many people take small doses of aspirin every day, and their doc-",
                "tors do not agree on what the small doses do.",
                "",
                "In a trial of adults aspirin lowered the risk of a first stro-",
                "ke by a fifth over five years,^{3} and the effect stayed after that.",
            ],
            72,
            700,
        )
        listed = column(
            [
                "References",
                "1. Roe A. Aspirin and the risk of a first stroke. J Neurol 2001;5:1-9.",
                "2. Poe B. The first stroke. Stroke 2003;8:20-31.",
                "3. Lee C. Aspirin, five years on. Lancet 2004;363:77-80.",
            ],
            72,
            500,
        )

        def page(n, lines):
            return [*lines, (300, 30, 10, str(n))]

        data = make_pdf(
            [
                page(
                    145,
                    column(
                        [
                            "Aspirin and stroke: a trial",
                            "",
                            "We thank everybody who took part in this long trial of ours.",
                        ],
                        72,
                        700,
                    ),
                ),
                page(146, body),
                page(147, listed),
            ]
        )
        item = from_file("paper.pdf", data)
        self.assertEqual((item["outcome"], item["numbers"]), ("read", ["145", "146", "147"]))
        texts = [one["text"] for one in item["sentences"]]
        # its own list of references says nothing
        self.assertFalse([t for t in texts if "Roe A." in t or "Lancet" in t], texts)
        best = places("Aspirin lowers the risk of a first stroke", item["sentences"])[0]
        self.assertEqual(
            (best["page"], best["text"][:74]),
            (1, "In a trial of adults aspirin lowered the risk of a first stroke by a fifth"),
        )
        self.assertEqual(
            unquote(jump(item["sentences"], best["n"], keys("Aspirin lowers the risk of a first stroke"))),
            ":~:text=aspirin lowered the risk of a first",
        )
        # its number is raised
        self.assertEqual([one["text"][:10] for one in item["sentences"] if one.get("relays")], ["In a trial"])
        named = places("We thank aspirin", item["sentences"], on=pages_named(item["numbers"], "145"))
        self.assertEqual((named[0]["page"], named[0]["named"]), (0, True))
        first = places(
            "The small doses of aspirin lower the risk of a stroke",
            item["sentences"],
            on=pages_named(item["numbers"], "145"),
        )[0]
        self.assertEqual((first["page"], "named" in first), (0, True))  # though another page is closer to the phrase
        self.assertTrue(
            is_it(item, "Aspirin and stroke: a trial") and not is_it(item, "Soil acidity and the growth of barley")
        )

    def test_a_page_that_the_person_saved(self):
        """It is read as a page of the web is, whatever its name says and in the encoding that it names."""
        page = (
            "<!-- saved -->\n<!DOCTYPE html><html><head><title>A trial</title><meta "
            "charset=\"windows-1251\"><script>var hidden = 'aspirin and stroke';</script></head><body>"
            "<nav>Menu Home</nav><p>Аспирин снижает <b>риск</b>.</p><p>Aspirin lowered it by a "
            "<i>fifth</i>.<sup>3</sup></p></body></html>"
        ).encode("cp1251")
        for name in ("saved.html", "saved.HTM", "saved"):
            item = from_file(name, page)
            self.assertEqual(
                [one["text"].rstrip(GAP) for one in item["sentences"]],
                ["Аспирин снижает риск.", "Aspirin lowered it by a fifth."],
            )
            self.assertEqual(
                (item["kind"], item["file"], "url" in item, item["sentences"][1]["relays"]), ("html", name, False, True)
            )
        self.assertEqual(from_file("plain.txt", b"If a < b, the <p> of the test is small.")["kind"], "text")
        with self.assertRaisesRegex(ValueError, "no text in it"):
            from_file("empty.html", b"<html><body><script>1</script></body></html>")

    def test_a_place_that_passes_on_what_another_work_found(self):
        """A sentence that carries a reference of its own, in the forms that journals print; also where the reader left
        the number out."""
        for sentence in (
            "Mitochondria are both generators of and targets for reactive species [16].",
            "NDI1 oxidizes NADH without proton pumping (Seo et al., 1998).",
            "Complex III also produces ROS (Muller et al., 2004; Chen 2003a).",
            "As Seo et al. (1998) showed, NDI1 oxidizes NADH.",
            "It fell in both groups [3, 5\u20137].",
            "Glycosylation shapes viral tropism (9).",
            "Diabetes is common after 65 (1), and rising.",
            "It binds the ACE2 receptor (2, 3).",
            "Elevated IL-17 is seen in both (refs 1,6).",
            "Scores were recorded each day.12,13",
            "It was identified early,5-8 and tried in vitro.9",
            "They refill the reservoir and traffic to lymphoid tissue18.",
            "It lowers the risk of cancer4 and of stroke.",
            "A divergence is shared (CI 1.18 to 3.17).23",
            f"It fell by a fifth{GAP}[12{GAP}].",
        ):
            self.assertTrue(relays(sentence), sentence)
        for sentence in (
            "We followed 1,204 adults for ten years (median 9.1).",
            "The risk fell by a third (P < 0.001).",
            "In 2004 the cohort was enlarged (see Methods).",
            "",
            "Seo and colleagues were the first.",
            "We aimed to (1) assess the risk and (2) measure it.",
            "The loss is shown in Fig.1 and Fig.2.",
            "It grew, F(1, 97) = 1.80, and F[1, 2] = 6.",
            "Both p53 and cxcr6 were expressed, as were Igfbp4 and TMPRSS2.",
            "IL-17 scored 0.926.",
            "It rose to 12.5 in group 2, and to 14 by day 28.",
        ):
            self.assertFalse(relays(sentence), sentence)
        self.assertFalse(relays("Patients were enrolled at two centres (January 2015 to December 2019)."))
        page = parse_html(
            "<p>Aspirin lowers the risk.<sup><a href='#r'>4</a></sup> We gave aspirin to 10<sup>3</sup> adults. "
            "Aspirin helps <button>copy</button> many."
            " The risk of a stroke fell.<sup>1,2</sup></p><p><sup>1</sup>The aspirin unit of Lyon.</p>"
        ).text
        found = places("aspirin and the risk of a stroke", cut(page))
        self.assertEqual(
            {one["text"].split(".")[0]: one.get("relays", False) for one in found},
            {
                "Aspirin lowers the risk": True,
                "The risk of a stroke fell": True,
                "We gave aspirin to 10^3 adults": False,
                "Aspirin helps many": False,
                "The aspirin unit of Lyon": False,
            },
        )

    def test_the_words_of_a_licence(self):
        said = [
            "Barley grows slowly in the cold of the north.",
            "This is an open access article distributed under the terms of the Creative Commons Attribution License.",
            "License: CC BY 4.0",
            "\u00a9 2020 The Authors.",
            "Copyright (c) 2019 by the society.",
            "All rights reserved.",
            "Journals chose a Creative Commons licence in 40 cases of 100.",
        ]
        self.assertEqual([one["text"] for one in cut("\n".join(said))], [said[0], said[-1]])

    def test_numbers_that_are_no_references(self):
        """A paper that marks its references, by its file or by the way it writes most of them, has no others: a range
        of ages or the number of a formula is none. In one that writes "(9)" for a reference, "(9)" is one."""
        own = [
            "The median age was 54 years (45-63).",
            "Median follow-up was 12 months (6\u201324), and no patient was lost.",
            "The number of patients was small (45).",
            "Solving equation (3), we obtain the bound.",
            "The density is positive on the interval (0, 1).",
            "Cells were treated with interleukin6 for 24 hours.",
            "The alpha1 receptor was blocked in every animal.",
            "Patients were enrolled at two centres (January 2015 to December 2019).",
            "The trial was run in one hospital (Kyiv, 2019).",
        ]
        paper = (
            "<article><front/><body><sec><p>Aspirin lowers mortality<xref ref-type='bibr' rid='b1'>12</xref>. "
            "Walking helps (Seo et al., 1998). " + " ".join(own) + "</p></sec></body></article>"
        ).encode()
        text = paper_text(paper)[1]

        def said(sentences):
            return [one["text"].replace(GAP, "") for one in sentences if one.get("relays")]

        self.assertEqual(
            said(
                as_text({"outcome": "read", "text": text, "url": "", "marked": REF in text}, "full text")["sentences"]
            ),
            ["Aspirin lowers mortality.", "Walking helps (Seo et al., 1998).", own[-1]],
        )
        # an abstract cites nothing
        self.assertEqual(
            said(as_text({"outcome": "read", "text": " ".join(own[:7]), "url": ""}, "abstract")["sentences"]), []
        )
        square = " ".join(f"It was shown in town {n} [{n}]." for n in range(1, 9))
        self.assertEqual(len(said(cut(square + " " + own[0]))), 8)
        self.assertEqual(
            len(said(cut(square.replace("[", "(").replace("]", ")") + " It is known (Seo et al., 1998)."))), 9
        )

    def test_the_language(self):
        for said, name in (
            ("Aspirin lowers the risk of stroke in adults, and it is safe.", "en"),
            ("Aspirin senkt die Sterblichkeit nach dem Herzinfarkt, und es ist sicher.", "de"),
            ("Аспирин снижает риск инсульта у взрослых, и это не так опасно, как кажется.", "ru"),
            ("L\u2019aspirine réduit le risque chez les adultes, et elle est sûre pour la plupart.", "fr"),
            ("Aspirin: 12 mg, 40 mg", ""),
            ("", ""),
        ):
            self.assertEqual(language(said), name, said)

    def test_the_pages_that_the_author_names(self):
        numbers = ["1044", "1045", "1046", "1047", ""]
        self.assertEqual(
            [pages_named(numbers, said) for said in ("1045", "1045-1047", "1045-7", "12", "", "p")],
            [{1}, {1, 2, 3}, {1, 2, 3}, set(), set(), set()],
        )


def until(true, seconds: float = 10.0) -> None:
    end = time.monotonic() + seconds
    while not true():
        assert time.monotonic() < end, "it took too long"
        time.sleep(0.01)


class ReaderTests(unittest.TestCase):
    def setUp(self):
        self.site = Site(
            {
                "/robots.txt": (200, {}, b"User-agent: *\nAllow: /\n"),
                "/open": (
                    200,
                    HTML,
                    html(
                        "A copy",
                        body="<p>In the repository copy, aspirin lowered the risk of stroke in older adults.</p>"
                        + LONG,
                    ),
                ),
                "/short": (
                    200,
                    HTML,
                    html("A landing page", body="<p>Aspirin and stroke, the abstract of a paper.</p>" + FILLER),
                ),
                "/news": (
                    200,
                    HTML,
                    html(
                        "News of the day",
                        body="<p>Doctors say that aspirin does not lower the risk of stroke in the young.</p>" + FILLER,
                    ),
                ),
            }
        )
        self.services = Services(self.site.base + "/open")
        self.addCleanup(self.site.close)
        self.addCleanup(self.services.close)
        self.kept = {}
        self.reader = Reader(CONTACT, works=self.services.works(), web=near_web(), keep=self.kept.__setitem__)

    def look(self, entry: str, **more) -> dict:
        return self.reader.look({"text": entry, "ids": identifiers(entry), "listed": True, **more})

    def test_who_gets_the_e_mail(self):
        """The services, which ask for it. The site of an open copy may be the author's own: it learns that SaysWhere
        reads there, and not for whom."""
        with mock.patch(
            "sayswhere.sources.reader.Web", lambda contact: Web(contact, Limits(interval=0.0), True, proxies={})
        ):
            self.reader = Reader(CONTACT, works=self.services.works())
        copy = self.look("Lee. A study with a copy in a repository. doi:10.1000/elsewhere")
        page = self.look("Lyon Hospital. News of the day. " + self.site.base + "/news", agreed=True)
        self.assertEqual((copy["part"], page["part"]), ("full text", "web page"))
        self.assertEqual(
            {path for path, _, _ in self.site.hits}, {"/robots.txt", "/.well-known/tdmrep.json", "/open", "/news"}
        )
        for _, _, agent in self.site.hits:
            self.assertRegex(agent, r"^SaysWhere/\S+ \(\+https://github\.com/SergeyChere/sayswhere; ")
        self.assertTrue(all(CONTACT in agent for _, _, agent in self.services.hits))

    def test_what_is_read_of_a_source(self):
        good = self.look("Peto R. Aspirin and stroke: a trial. J Neurol 2018. doi:10.1000/good")
        self.assertEqual(
            [good[k] for k in ("outcome", "part", "where", "url", "found")],
            ["read", "full text", "PubMed Central", "https://pmc.ncbi.nlm.nih.gov/articles/PMC111/", True],
        )
        first = places("Aspirin lowers the risk of stroke", good["sentences"])[0]
        self.assertEqual(
            (first["text"], first["relays"]),
            ("Daily aspirin lowered the risk of stroke by a fifth over five years.", True),
        )
        self.assertEqual([one["text"][:8] for one in good["sentences"] if one.get("relays")], ["Daily as", "Bleeding"])
        retracted = self.look("Roe. A study that was withdrawn. doi:10.1000/retracted")
        self.assertEqual(
            (retracted["retracted"], retracted["notices"][0]["label"], retracted["outcome"]),
            (True, "Retraction", "closed"),
        )
        copy = self.look("Lee. A study with a copy in a repository. doi:10.1000/elsewhere")
        self.assertEqual((copy["outcome"], copy["part"], copy["url"]), ("read", "full text", self.site.base + "/open"))
        pdf = self.look("Kim. A study whose open copy is a file. doi:10.1000/pdf")
        self.assertEqual(
            (pdf["outcome"], pdf["pdf"], "sentences" in pdf), ("only-pdf", self.site.base + "/open.pdf", False)
        )
        abstract = self.look("Fox. A study with nothing but an abstract. doi:10.1000/abstract")
        self.assertEqual(
            (abstract["outcome"], abstract["part"], abstract["without"], abstract["sentences"][0]["text"]),
            ("read", "abstract", "closed", "Walking after a stroke helps many people."),
        )
        arxiv = self.look("Wadden D. Fact or Fiction: Verifying Scientific Claims. arXiv:2004.99999 arXiv:2104.12345")
        self.assertEqual((arxiv["outcome"], arxiv["why"]), ("not-found", "no such number at arXiv"))
        self.services.open_page = self.site.base + "/short"
        short = self.look("Lee. A study with a copy in a repository. doi:10.1000/elsewhere")
        # too short to be the paper, and called so
        self.assertEqual((short["outcome"], short["part"]), ("read", "web page"))
        page = self.look("Lyon Hospital. News of the day. " + self.site.base + "/news")
        self.assertEqual((page["outcome"], page["link"]), ("address", self.site.base + "/news"))  # not opened unasked
        self.assertNotIn("/news", self.site.paths())
        page = self.look("Lyon Hospital. News of the day. " + self.site.base + "/news", agreed=True)
        self.assertEqual((page["outcome"], page["part"], page["title"]), ("read", "web page", "News of the day"))
        known = self.look("Peto R. Aspirin and stroke: a trial. J Neurol 2018;5:1-9. " + self.site.base + "/news")
        # a work that Crossref knows
        self.assertEqual((known["ids"]["doi"], known["part"]), ("10.1000/good", "full text"))
        asked = len(self.services.hits)
        self.assertEqual(
            self.look(
                "In 2019 we took fifty adults who had had a stroke, and we asked them what they ate and how far "
                "they walked."
            )["outcome"],
            "not-asked",
        )
        self.assertEqual(len(self.services.hits), asked)  # a paragraph taken for an entry is not sent anywhere
        nothing = self.look("Nobody N. A book that no one registered anywhere at all. 1950.")
        self.assertEqual(
            (nothing["outcome"], nothing["why"]), ("not-found", "not at Crossref, arXiv, Europe PMC or Open Library")
        )

    def test_what_has_no_stops(self):
        """A table or a list that a file gives as one line of text: too long to be shown as a sentence, it is shown in
        parts, each on its own page. Nothing that was read is left out in silence."""
        cells = [f"antibody{n} rabbit 1:{n}" for n in range(400)]
        text = "The table lists what was used.\n" + "; ".join(cells) + "\nNobody was asked twice."
        pages = [int(k > 5000) for k in range(len(text))]
        parts = cut(text, pages)
        self.assertEqual(
            [parts[0]["text"], parts[-1]["text"]], ["The table lists what was used.", "Nobody was asked twice."]
        )
        self.assertEqual(" ".join(one["text"] for one in parts[1:-1]), "; ".join(cells))
        self.assertLess(max(len(one["text"]) for one in parts), 501)
        self.assertTrue(
            all(one["text"].endswith(";") for one in parts[1:-2]), [one["text"][-20:] for one in parts[1:-2]]
        )
        self.assertEqual({one["page"] for one in parts}, {0, 1})
        self.assertEqual([one["text"] for one in find("antibody399", parts)][0][-24:], "antibody399 rabbit 1:399")
        self.assertEqual([len(one["text"]) for one in cut("A" * 1600)], [500, 500, 500, 100])  # no word ends in it
        long = ("It was a long sentence of a law, " * 40)[:-2] + "."
        self.assertEqual([one["text"] for one in cut(long)], [long])  # as long as it may be

    def test_a_text_that_openalex_keeps(self):
        """Where no open page can be read, with the person's key: what GROBID has read out of an open PDF. Not where the
        paper's site keeps programs out, unless the licence is open; and when the free allowance of a day is used up, it
        says so."""
        entry = "Kim. A study whose open copy is a file. doi:10.1000/pdf"
        self.services.kept = {"10.1000/pdf": TEI, "10.1000/elsewhere": TEI}
        self.assertEqual(self.look(entry)["outcome"], "only-pdf")  # without a key nothing is asked for
        self.reader.finder.works = self.services.works(openalex_key="a-key")
        kept = self.look(entry)
        self.assertEqual(
            [kept[k] for k in ("outcome", "part", "where", "url")],
            ["read", "full text", "OpenAlex, out of its PDF", self.site.base + "/open.pdf"],
        )
        self.assertEqual(
            [(one["text"][:19], one.get("relays", False)) for one in kept["sentences"]],
            [
                ("We asked who walks.", False),
                ("Walking for half an", True),
                ("They were asked in ", True),
                ("Nobody was asked tw", False),
            ],
        )
        # it does not know one of the fields that are asked for
        self.services.failing = {"/openalex/works/https": [400]}
        self.assertEqual(self.look(entry)["outcome"], "only-pdf")
        self.services.failing = {"/content/": [429]}
        spent = self.look(entry)
        # it is not asked again
        self.assertEqual(
            (
                spent["outcome"],
                self.look(entry)["outcome"],
                sum(path.startswith("/content/") for path in self.services.paths()),
            ),
            ("allowance", "allowance", 2),
        )
        self.reader.finder.works.wake()
        self.assertEqual(self.look(entry)["part"], "full text")
        self.site.routes["/robots.txt"] = (200, {}, b"User-agent: sayswhere\nDisallow: /\n")
        self.reader.finder.web, entry = (
            near_web(interval=0.0),
            "Lee. A study with a copy in a repository. doi:10.1000/elsewhere",
        )
        self.assertEqual(self.look(entry)["outcome"], "refused-robots")
        self.services.licence = "cc-by"
        self.assertEqual(self.look(entry)["where"], "OpenAlex, out of its PDF")

    def test_an_open_copy_that_is_only_a_pdf(self):
        """It is read as a file that the person gives is, each sentence with its page, if it is the paper, and has a
        text, and its site lets programs read it; otherwise it says why not. So is a paper of arXiv that is not there as
        a page."""
        entry = "Kim. A study whose open copy is a file. doi:10.1000/pdf"

        def page(*lines):
            return column([*lines, *["Nobody was asked twice, and nobody was paid for it."] * 20], 72, 720)

        paper = make_pdf(
            [
                page("A study whose open copy is a file", "We asked fifty adults who walk every day."),
                page("Those who walked for half an hour slept better."),
            ]
        )
        self.site.routes["/open.pdf"] = (200, {"Content-Type": "application/pdf"}, paper)
        read = self.look(entry)
        self.assertEqual(
            [read.get(k) for k in ("outcome", "part", "where", "url", "kind", "file")],
            ["read", "full text", f"a PDF at {self.site.base[7:]}", f"{self.site.base}/open.pdf", "pdf", None],
        )
        self.assertEqual(
            [one["page"] for one in read["sentences"] if one["text"].startswith(("We asked", "Those who"))], [0, 1]
        )
        self.look(entry)
        self.assertEqual(self.site.paths().count("/open.pdf"), 1)  # it is not asked for again
        # another file, a scan, one that is torn
        for body, barred in (
            (make_pdf([page("The annual report of the hospital of Lyon")]), "read"),
            (make_pdf([[]]), "pdf"),
            (paper[:200], "pdf"),
            (b"%PDF-1.4 and no more", "pdf"),
        ):
            self.site.routes["/open.pdf"], self.reader.finder.web = (
                (200, {"Content-Type": "application/pdf"}, body),
                near_web(interval=0.0),
            )
            shut = self.look(entry)
            self.assertEqual((shut["outcome"], shut["barred"]), ("only-pdf", barred))
        self.site.routes["/open.pdf"], self.reader.finder.web = (403, {}, b""), near_web(interval=0.0)
        self.assertEqual(
            [self.look(entry)[k] for k in ("outcome", "barred", "note")],
            ["only-pdf", "http-error", "the site answered 403"],
        )
        self.site.routes.update(
            {"/open.pdf": (200, {}, paper), "/robots.txt": (200, {}, b"User-agent: *\nDisallow: /open.pdf\n")}
        )
        self.reader.finder.web = near_web(interval=0.0)
        self.assertEqual(
            ([self.look(entry)[k] for k in ("outcome", "barred")], self.site.paths().count("/open.pdf")),
            (["only-pdf", "refused-robots"], 6),
        )
        boats = make_pdf([page("Paper boats that cross a lake by themselves", "They sank in the end, all but one.")])
        self.site.routes["/pdf/2201.00077"] = (200, {"Content-Type": "application/pdf"}, boats)
        with mock.patch("sayswhere.sources.finder.ARXIV", self.site.base):
            read = self.look(
                "Lindqvist M, Brandt Y. Paper boats that cross a lake by themselves. arXiv:2201.00077, 2022."
            )
        self.assertEqual((read["part"], read["url"]), ("full text", f"{self.site.base}/pdf/2201.00077"))

    def test_only_the_list_is_looked_up_unasked(self):
        """An entry of the list, or of a reference manager. Of anything else that reads like a reference the person sees
        the words that would go out; a number in it goes alone, and to agree to an address sends no words."""
        said = "Peto R. Aspirin and stroke: a trial. J Neurol 2018;5:1-9."
        for more in ({"listed": False}, {"listed": False, "titled": True}):
            item = self.look(said, **more)
            self.assertEqual((item, self.services.hits), ({"outcome": "unasked", "query": said}, []))
        for more in ({"listed": True}, {"listed": False, "managed": True}, {"listed": False, "agreed": True}):
            self.assertEqual(
                (self.look(said, **more)["ids"]["doi"], self.services.asked()[0]),
                ("10.1000/good", "works " + said),
                more,
            )
            self.services.hits.clear()
        self.assertEqual(self.look(said + " doi:10.1000/good", listed=False)["part"], "full text")
        self.assertFalse([words for words in self.services.asked() if "Peto" in words or "trial" in words])
        self.services.hits.clear()
        page = "Interview with A. Brown, Lyon, 3 June 2023. " + self.site.base + "/news"
        self.assertEqual(
            [self.look(page, listed=False, agreed=agreed)["outcome"] for agreed in (False, True)], ["address", "read"]
        )
        self.assertEqual(self.services.hits, [])

    def test_a_disk_that_is_full(self):
        """What was read cannot be kept, so it will be read again at the next start. It is known until then, and the
        sources behind it have their turn."""

        def full(key: str, item: dict) -> None:
            raise OSError(28, "No space left on device")

        reader = Reader(CONTACT, works=self.services.works(), web=near_web(), keep=full)
        entry = "Peto R. Aspirin and stroke: a trial. J Neurol 2018. doi:10.1000/good"
        with mock.patch("sayswhere.sources.reader.AT_ONCE", 2):
            for n in range(6):
                reader.want(f"source {n}", {"text": entry, "ids": identifiers(entry), "listed": True}, n)
            until = time.monotonic() + 5
            while time.monotonic() < until and (
                reader.workers or any(reader.known(f"source {n}")["state"] != "done" for n in range(6))
            ):
                time.sleep(0.01)
        self.assertEqual(
            [(reader.known(f"source {n}")["state"], reader.known(f"source {n}").get("part")) for n in range(6)],
            [("done", "full text")] * 6,
        )
        self.assertEqual(reader.workers, 0)

    def test_what_was_not_answered_is_asked_again(self):
        """By itself, a little later, three times at most; what is known so far stays on the screen until then."""
        self.services.failing = {"/crossref/": [403] * 2}
        reader = Reader(
            CONTACT,
            works=self.services.works(),
            web=near_web(),
            keep=lambda key, item: seen.append((key, item)),
            patience=0.1,
        )
        seen, good = [], "Peto R. Aspirin and stroke: a trial. J Neurol 2018. doi:10.1000/good"
        reader.want("k", {"text": good, "ids": identifiers(good)}, 0.0)
        until(lambda: len(seen) == 1)
        self.assertEqual(
            (reader.known("k")["state"], reader.known("k")["part"], reader.known("k")["unreached"][:8]),
            ("done", "full text", "Crossref"),
        )
        until(lambda: len(seen) == 3)
        self.assertEqual([bool(item.get("unreached")) for _, item in seen], [True, True, False])
        self.services.failing = {"/crossref/": [403] * 99}
        nothing = "Ghost D. Aspirin and stroke in outer space: a randomised trial. Radiology 2023;301:12-19."
        reader.want("lost", {"text": nothing, "ids": {}, "listed": True}, 0.0)
        until(lambda: len(seen) == 7)
        time.sleep(0.3)
        self.assertEqual(
            ([item["outcome"] for _, item in seen[3:]], seen[-1][1]["note"][:8]), (["error"] * 4, "Crossref")
        )
        reader.want("mine", {"text": nothing, "ids": {}, "listed": True}, 0.0)
        until(lambda: len(seen) == 8)
        reader.take("mine", {"state": "done", "outcome": "read"})  # given by hand meanwhile
        time.sleep(0.3)
        self.assertEqual((len(seen), reader.known("mine")["outcome"]), (8, "read"))

    def test_a_text_that_did_not_come_is_asked_for_again(self):
        """The site of an open copy asks to come later, or does not answer: that says nothing of the copy, and may go
        better soon. What is known until then, the abstract, is there meanwhile."""
        seen, entry = [], "Kim. A study whose open copy is a file. doi:10.1000/pdf"
        page = column(
            [
                "A study whose open copy is a file",
                "We asked fifty adults who walk every day.",
                *["Nobody was asked twice, and nobody was paid for it."] * 20,
            ],
            72,
            720,
        )
        self.services.known = {
            **self.services.known,
            "10.1000/pdf": {
                **self.services.known["10.1000/pdf"],
                "abstract": "<jats:p>Fifty adults were asked how they walk.</jats:p>",
            },
        }
        self.site.routes["/open.pdf"] = (503, {}, b"")
        reader = Reader(
            CONTACT,
            works=self.services.works(),
            web=near_web(interval=0.0),
            keep=lambda key, item: seen.append(item),
            patience=0.1,
        )
        with mock.patch.object(reader.finder, "web", near_web(interval=0.0)):
            reader.want("k", {"text": entry, "ids": identifiers(entry), "listed": True}, 0.0)
            until(lambda: len(seen) == 1)
            self.assertEqual(
                [seen[0].get(k) for k in ("outcome", "part", "without", "barred")],
                ["read", "abstract", "site-busy", None],
            )
            self.site.routes["/open.pdf"], reader.finder.web = (
                (200, {"Content-Type": "application/pdf"}, make_pdf([page])),
                near_web(interval=0.0),
            )
            until(lambda: len(seen) == 2)
        self.assertEqual([seen[1].get(k) for k in ("outcome", "part", "without")], ["read", "full text", None])

    def test_a_service_that_was_left_alone(self):
        """One that failed three times in a row is left alone for a minute; the second try asks it all the same, as the
        button does."""
        self.services.failing = {"/europepmc/": [403] * 99}
        reader = Reader(CONTACT, works=self.services.works(pause=0.001), web=near_web(), patience=1.0)
        good, many = "Peto R. Aspirin and stroke: a trial. J Neurol 2018. doi:10.1000/good", "abcd"
        for key in many:
            reader.want(key, {"text": good, "ids": identifiers(good)}, 0.0)
        until(lambda: all(reader.known(key)["state"] == "done" for key in many))
        self.assertEqual([reader.known(key)["unreached"][:10] for key in many], ["Europe PMC"] * 4)
        self.services.failing = {}
        until(lambda: all(not reader.known(key).get("unreached") or reader.tries[key] > 1 for key in many))
        self.assertEqual(
            [(reader.known(key).get("unreached"), reader.known(key).get("part")) for key in many],
            [(None, "full text")] * 4,
        )

    def test_the_check_of_the_real_services(self):
        """The command that asks the real ones, here on stand-ins that know its works: when all is well, and when one is
        silent."""
        why, deep, withdrawn = "10.1371/journal.pmed.0020124", "10.1038/nature14539", "10.1016/s0140-6736(97)11096-0"
        self.services.known.update(
            {
                why: record(
                    "Why most published research findings are false",
                    "Ioannidis",
                    2005,
                    "PLoS Medicine",
                    "PLoS Med",
                    "2",
                    "e124",
                ),
                deep: record("Deep learning", "LeCun", 2015, "Nature", "Nature", "521", "436-444"),
                withdrawn: record(
                    "Ileal-lymphoid-nodular hyperplasia",
                    "Wakefield",
                    1998,
                    "The Lancet",
                    "The Lancet",
                    "351",
                    "637-641",
                    **{"updated-by": [notice("retraction", 2010, 2, 1)]},
                ),
            }
        )
        self.services.full[why], self.services.kept[why] = JATS, TEI
        self.site.routes["/html/1706.03762"] = (200, HTML, html("Attention", body=LONG))
        said = []
        for silent in ({}, {"/handles/": [403] * 9}):
            self.services.failing, out = silent, io.StringIO()
            self.services.issues = {"1549-1676 2005": [self.services.known[why]]}
            with (
                mock.patch.object(
                    sites,
                    "JOURNALS",
                    [
                        {
                            "title": "PLoS Medicine",
                            "ISSN": ["1549-1676"],
                            "breakdowns": {"dois-by-issued-year": [[2005, 400]]},
                        }
                    ],
                ),
                mock.patch.dict(
                    sites.PREPRINTS, {"1706.03762": ("Attention is all you need", ["Ashish Vaswani"], 2017)}
                ),
                mock.patch.object(
                    sites,
                    "BOOKS",
                    [
                        {
                            "key": "/works/OL1W",
                            "title": "Introduction to Algorithms",
                            "author_name": ["Thomas H. Cormen"],
                            "first_publish_year": 1990,
                        }
                    ],
                ),
                mock.patch("sayswhere.home.settings", return_value={"email": CONTACT, "openalex_key": "a-key"}),
                mock.patch("sayswhere.sources.finder.ARXIV", self.site.base),
                mock.patch.object(command, "Works", lambda email, key: self.services.works(openalex_key=key)),
                mock.patch("sayswhere.sources.reader.Web", lambda contact: near_web()),
                contextlib.redirect_stdout(out),
            ):
                said.append((command.main(), [line.split(" (")[0] for line in out.getvalue().splitlines()]))
        self.assertEqual((said[0][0], [line[:6] for line in said[0][1]]), (0, ["ok    "] * 14), said[0][1])
        self.assertEqual(
            (said[1][0], [n for n, line in enumerate(said[1][1]) if line.startswith("FAILED")]), (1, [4, 5]), said[1][1]
        )
        self.assertIn("doi.org answered with an error", said[1][1][5])

    def test_read_ahead_in_order_and_out_of_turn(self):
        """The sources are read in the order of the manuscript; the one that the person has clicked on goes first."""
        started, going = [], threading.Event()

        def slow(source: dict, tell=None) -> dict:
            started.append(source["text"])
            going.wait(5)
            return {"outcome": "read", "found": True}

        self.reader.look = slow
        from sayswhere.sources import reader

        was, reader.AT_ONCE = reader.AT_ONCE, 2
        self.addCleanup(setattr, reader, "AT_ONCE", was)
        for n in range(8):
            self.reader.want(f"k{n}", {"text": f"source {n}"}, float(n))
        self.reader.want("k0", {"text": "source 0"}, 5.0)  # known already
        time.sleep(0.1)
        self.assertEqual(sorted(started), ["source 0", "source 1"])
        self.reader.first("k6")
        time.sleep(0.1)
        self.assertEqual(started[2:], ["source 6"])  # though everybody is busy
        self.reader.forget("k7")
        self.reader.take("k5", {"state": "done", "outcome": "read"})  # given by hand meanwhile
        self.reader.take("k1", {"state": "done", "outcome": "read", "where": "by hand"})  # though it is being read
        going.set()
        for _ in range(100):
            if len(self.kept) == 5:
                break
            time.sleep(0.02)
        self.assertEqual(started[3:], ["source 2", "source 3", "source 4"])
        self.assertEqual(
            (sorted(self.kept), self.reader.known("k1")["where"]), (["k0", "k2", "k3", "k4", "k6"], "by hand")
        )
        self.assertEqual((self.reader.known("k0")["state"], self.reader.known("k7")["state"]), ("done", "none"))

    def test_one_source_that_breaks(self):
        def broken(source: dict, tell=None) -> dict:
            raise ValueError("oh")

        self.reader.look = broken
        self.reader.want("k", {"text": "x"}, 0)
        for _ in range(100):
            if self.kept:
                break
            time.sleep(0.02)
        self.assertEqual((self.kept["k"]["outcome"], self.kept["k"]["note"]), ("error", "ValueError: oh"))


if __name__ == "__main__":
    unittest.main()
