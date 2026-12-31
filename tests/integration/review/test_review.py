# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""A manuscript from beginning to end, and that nothing of its text goes out unasked."""

import re
import unittest

from sayswhere import home
from sayswhere.references.telling.doubts import CARE
from sayswhere.review.answers import CONFIRMS, DENIES, NOWHERE
from sayswhere.review.opening import opens
from sayswhere.review.report import report
from sayswhere.sources.jumping import jump
from tests.support.cases import TEXT, ReviewCase, manuscript
from tests.support.files import docx, paragraph
from tests.support.manuscripts import BEHIND, BOATS


def words(text: str) -> set[str]:
    return set(re.findall(r"[^\W\d_]{3,}", text.lower()))


class ReviewTests(ReviewCase):
    def test_nothing_of_the_text_goes_out_unasked(self):
        """The title of the paper itself, an interview in a footnote and one in brackets read like references. Until the
        person says so, every request holds an entry of the list or a number, and nothing else."""
        listed = [
            "Peto R. Aspirin and stroke: a trial. J Neurol 2018;5:1-9.",
            "Virtanen O. Soil acidity and the growth of barley in northern Finland. Agronomy 1999;3:44-50.",
        ]
        text = (
            "Supplement to the preprint \u201cA made-up title of a paper that nobody has seen\u201d\n\nThe "
            "patients were asked twice.\u00b9 The answer was known "
            "(interview with J. Smith, Kyiv, 12 May 2019). Aspirin helps [1]. Barley grows [2].\n\nNotes\n1. "
            "Interview with A. Brown, 3 June 2023, Lviv.\n\nReferences\n\n1. " + "\n2. ".join(listed)
        )
        document = self.home.add("supplement.txt", text.encode())
        self.read(document)

        own = words(text.split("References")[0]) - words(" ".join(listed))
        self.assertEqual([asked for asked in self.services.asked() if words(asked) & own], [])
        self.assertEqual(
            [asked for asked in self.services.asked() if asked.startswith("works ")],
            ["works " + entry for entry in listed],
        )
        waiting = {
            key: document.library.item(key)["query"]
            for key in document.library.sources
            if document.library.item(key).get("outcome") == "unasked"
        }
        self.assertEqual(
            sorted(waiting.values()),
            [
                "A made-up title of a paper that nobody has seen",
                "Interview with A. Brown, 3 June 2023, Lviv.",
                "interview with J. Smith, Kyiv, 12 May 2019",
            ],
        )
        i, one = self.check(document, "The patients were asked")
        self.assertEqual(
            {k: document.view(i, one["source"])[k] for k in ("outcome", "query", "wrong")},
            {"outcome": "unasked", "query": "Interview with A. Brown, 3 June 2023, Lviv.", "wrong": []},
        )
        before = len(self.services.hits)
        document.again(one["source"])  # for this one the person agrees
        self.read(document)
        asked = self.services.asked()[before:]
        self.assertEqual(
            (asked[0], {re.split(r"[ :]", one)[0] for one in asked}),
            ("works Interview with A. Brown, 3 June 2023, Lviv.", {"works", "arxiv", "search", "search.json"}),
        )
        self.assertLessEqual(
            words(" ".join(asked))
            - {"works", "arxiv", "search", "json", "title", "ref", "and", "first", "pdate", "asc"},
            words("Interview with A. Brown, 3 June 2023, Lviv."),
        )
        again = self.begun().document(document.id)  # another day: it is not asked for again, and the others still wait
        self.read(again)
        self.assertEqual(
            ([again.library.item(key)["outcome"] for key in waiting].count("unasked"), len(self.services.hits)),
            (2, before + len(asked)),
        )
        again.agree(list(waiting))
        self.read(again)
        self.assertEqual({again.library.item(key)["outcome"] for key in waiting}, {"not-found"})

    def test_nothing_behind_the_list_goes_out(self):
        """The last entry has no number, so that its words are asked for; and right below it stand the names of others,
        a hospital, an address."""
        listed = [f"{n}. {one}" for n, one in enumerate(BOATS, 1)]
        for name, behind in BEHIND.items():
            lines = ["Boats sink [1-4].", "References", *listed, *behind.split("\n")]
            self.read(self.home.add(f"{name}.docx", docx("".join(map(paragraph, lines)))))
        asked, own = self.services.asked(), words(" ".join(BEHIND.values())) - words(" ".join(BOATS))
        self.assertIn(f"works {BOATS[-1]}", asked)
        self.assertEqual([one for one in asked if words(one) & own], [])

    def test_a_manuscript_from_beginning_to_end(self):
        document = self.home.add("manuscript.pdf", manuscript())
        self.read(document)
        shown = document.shown()
        # [9] fits no entry
        self.assertEqual((shown["citations"], shown["list"], len(shown["pages"])), ([8, 1], True, 2))
        i, one = self.check(document, "Aspirin lowers the risk")
        self.assertEqual({r[0] for r in shown["phrases"][i]["at"]}, {0})
        view = document.view(i, one["source"])
        self.assertEqual(
            [view[k] for k in ("text", "head", "label", "outcome", "part", "where", "wrong")],
            ["Aspirin lowers the risk of stroke [1].", "", "1", "read", "full text", "PubMed Central", []],
        )
        self.assertEqual(
            view["places"][0]["text"], "Daily aspirin lowered the risk of stroke by a fifth over five years."
        )
        self.assertRegex(
            view["places"][0]["opens"], r"^https://pmc\.ncbi\.nlm\.nih\.gov/articles/PMC\d+/#:~:text=\w+(%20\w+){4,7}$"
        )
        self.assertIn("Bleeding was more common", view["places"][0]["around"][1])
        self.assertEqual(
            [
                len(document.checks.of(self.check(document, words)[0]))
                for words in ("It was withdrawn", "Nobody has read", "People who walk")
            ],
            [2, 2, 0],
        )
        by_hand = (
            "Not found at Crossref, arXiv, Europe PMC or Open Library: check it by hand. Many books, reports, web "
            "sites and papers in other languages are not there"
        )
        for words, n, wrong, unfound in (
            ("It was withdrawn", 0, ["Retraction, 2019-07-26"], ""),
            ("Nobody has read", 0, [], by_hand),
            ("A made-up number", 0, ["It does not exist: no such DOI"], ""),
        ):
            i, one = self.check(document, words, n)
            self.assertEqual([document.view(i, one["source"])[k] for k in ("wrong", "unfound")], [wrong, unfound])
            self.assertEqual(
                [document.state()["sources"][one["source"]][k] for k in ("wrong", "unfound")], [wrong, unfound]
            )
        i, one = self.check(document, "walking helps")
        closed = document.view(i, one["source"])
        self.assertEqual(
            (closed["outcome"], closed["link"], "places" in closed), ("closed", "https://doi.org/10.1000/closed", False)
        )

        line = self.answer(document, "Aspirin lowers the risk", CONFIRMS, place=view["places"][0]["n"])
        self.assertEqual(
            [line[k] for k in ("doi", "answer", "phrase", "read")],
            ["10.1000/good", CONFIRMS, "Aspirin lowers the risk of stroke.", "full text"],
        )
        self.assertTrue(
            line["quote"].startswith("Daily aspirin") and len(line["sha256"]) == 64 and line["shown"] < line["answered"]
        )
        self.answer(document, "It was withdrawn", DENIES)
        self.answer(document, "The trial ran", NOWHERE)
        state = document.state()
        # what was looked for, and what was found
        self.assertEqual((state["read"], state["of"], state["texts"]), (6, 6, {"full text": 1, "no text": 5}))
        self.assertEqual(
            (sorted(state["answers"].values()), state["pace"]),
            (sorted([CONFIRMS, DENIES, NOWHERE]), {"answers": 3, "seconds": 60}),
        )
        self.assertEqual(document.state(state["v"]), {"v": state["v"]})  # nothing new
        self.assertEqual(document.undo(3.0)["phrase"], self.check(document, "The trial ran")[0])
        self.assertEqual(document.state()["pace"], {"answers": 2, "seconds": 63})
        i, one = self.check(document, "Barley grows")
        document.later(one["id"], True)
        document.later("another", True)
        document.later("another", False)
        self.assertEqual(document.state()["later"], [one["id"]])

        text = report(document)
        for part in (
            "9 checks",
            "1 confirmed, 1 not confirmed, 0 not found among the places shown, 7 not looked at",
            "Not confirmed by the source: 1",
            "the source could not be opened: 5",
            "fit no entry of the list, or more than one: 1",
            "Something is wrong with the reference itself: 2",
            CARE,
            "Not found: check by hand: 1",
            "<q>Daily aspirin lowered",
            "p. 1: Aspirin lowers the risk of stroke [1].<br>",
            "This place cites another work: the finding may be taken from there.",
        ):
            self.assertIn(part, text)
        # there, and not among what is wrong
        self.assertLess(text.index("check by hand"), text.index("A book that no one registered"))
        self.assertNotIn("not borne out", text)
        self.assertEqual(document.shown()["care"], CARE)  # the window says it as well

        lines = (home.folder() / "answers.jsonl").read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(lines), 4)
        again = self.begun().document(document.id)  # another day: nothing is asked for again, and the answers stand
        asked = len(self.services.hits)
        self.read(again)
        self.assertEqual(
            (sorted(again.state()["answers"].values()), again.state()["later"], len(self.services.hits)),
            (sorted([CONFIRMS, DENIES]), [one["id"]], asked),
        )
        self.home.remove(document.id)
        self.assertEqual(
            (self.home.listed(), (home.folder() / "documents" / document.id).exists(), len(lines)), ([], False, 4)
        )

    def test_the_languages_to_translate_from(self):
        """The browser translates, if the person asks for it, and has to be told which language a phrase and a place are
        in."""
        paper = self.home.add("short.txt", TEXT.encode())
        self.read(paper)
        i, one = self.check(paper, "Aspirin lowers the risk")
        self.assertEqual((paper.shown()["language"], paper.view(i, one["source"])["language"]), ("en", "en"))
        said = (
            "Aspirin senkt das Risiko f\u00fcr einen Schlaganfall bei den Erwachsenen. Es ist nicht bekannt, ob die "
            "Wirkung bei den Kindern auch so gro\u00df ist."
        )
        paper.give(i, one["source"], one["cite"], "studie.txt", said.encode())
        self.assertEqual(paper.view(i, one["source"], said="Schlaganfall")["language"], "de")

    def test_where_a_place_opens(self):
        """PubMed Central loads its page once more and loses the place: a paper of a publisher whose page keeps it opens
        there."""
        pmc = "https://pmc.ncbi.nlm.nih.gov/articles/PMC111/"
        said = [{"text": "Daily aspirin lowered the risk of stroke by a fifth over five years."}]
        words = jump(said, 0, {"aspirin"})

        def opened(url: str, link: str) -> list[str]:
            return opens({"url": url, "link": link}, None, words).split("#:~:text=")

        for doi, keeps in (
            ("10.1371/journal.pone.0000001", True),
            ("10.3389/fmade.2020.00001", True),
            ("10.1136/bmj.n00", True),
            ("10.7554/eLife.00000", True),
            ("10.1002/made.20000", True),
            ("10.1111/made.10000", True),
            ("10.1136/bmjopen-2020-000000", False),
            ("10.1186/s00000-020-00000-0", False),
            ("10.1016/j.made.2020.01.001", False),
            ("10.13710/made", False),
        ):
            link = f"https://doi.org/{doi}"
            self.assertEqual(
                opened(pmc, link), [link if keeps else pmc, "Daily%20aspirin%20lowered%20the%20risk%20of%20stroke"], doi
            )
            # it is read elsewhere
            self.assertEqual(opened("https://arxiv.org/html/2104.12345", link)[0], "https://arxiv.org/html/2104.12345")
        self.assertEqual(opened(pmc, "")[0], pmc)
        # an open copy that is a PDF opens on the page
        copy = opens({"url": "https://x.org/copy.pdf", "link": ""}, 1, words)
        self.assertEqual(copy.split(":~:")[0], "https://x.org/copy.pdf#page=2&")


if __name__ == "__main__":
    unittest.main()
