# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""A made-up manuscript, reviewed: against stand-ins of the services, through the window's own server."""

import contextlib
import io
import json
import os
import re
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

from sayswhere import files, home
from sayswhere.references.telling.doubts import CARE
from sayswhere.review.answers import CONFIRMS, DENIES, NOWHERE, Answers
from sayswhere.review.document import Document
from sayswhere.review.home import Home
from sayswhere.review.measurement import CHECKS
from sayswhere.review.opening import opens
from sayswhere.review.report import report
from sayswhere.sources.cutting import cut
from sayswhere.sources.jumping import jump
from sayswhere.window import callers
from sayswhere.window import server as window
from sayswhere.window.server import make_server
from tests.made import column, make_pdf
from tests.sites import HTML, Services, Site, html, near_web

TEXT = """Aspirin after a stroke

Many adults take aspirin every day. Aspirin lowers the risk of stroke [1]. It was withdrawn later [2, 3].
Barley grows in acid soils [3]. A closed study says that walking helps [4]. Nobody has read the last book [5, 9].
The trial ran in Lyon [1]. A made-up number means nothing [6]. People who walk live longer.

References

1. Peto R. Aspirin and stroke: a trial. J Neurol 2018;5:1-9. doi:10.1000/good
2. Roe A. A study that was withdrawn. J Neurol 2015;5:1-9. doi:10.1000/retracted
3. Virtanen O. Soil acidity and the growth of barley in northern Finland. Agronomy 1999;3:44-50.
4. Poe B. A study behind a paywall. J Neurol 2018;7:33. doi:10.1000/closed
5. Nobody N. A book that no one registered anywhere at all. Helsinki; 1950.
6. Fabricated A. Low-dose aspirin equals high dose. Lancet 2021. doi:10.9999/no-such-2021
"""


def manuscript() -> bytes:
    """The same as a PDF, a paragraph and an entry on lines of their own."""
    body, listed = TEXT.split("References")
    lines = [line for line in body.split("\n")]
    return make_pdf(
        [
            column(lines, 40, 740, 10, 14),
            column(["References", "", *[line for line in listed.split("\n") if line]], 40, 740, 9, 13),
        ]
    )


class ReviewCase(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix="sayswhere-test-", ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        kept = mock.patch.dict(os.environ, {"SAYSWHERE_HOME": folder.name})
        kept.start()
        self.addCleanup(kept.stop)
        self.site = Site(
            {
                "/robots.txt": (200, {}, b"User-agent: *\nAllow: /\n"),
                "/news": (
                    200,
                    HTML,
                    html(
                        "News",
                        body="<p>People who walk every day live longer.</p>"
                        + "<p>The town has a river and a bridge.</p>" * 12,
                    ),
                ),
            }
        )
        self.services = Services()
        self.addCleanup(self.site.close)
        self.addCleanup(self.services.close)
        self.home = self.begun()
        self.home.set("tests@example.org", "")

    def begun(self) -> Home:
        return Home(self.services.works(), near_web(interval=0.0))

    def read(self, document, seconds: float = 10.0) -> None:
        """Waits until every source is read, and until the reader's threads have ended: they write down what they have
        read after they have shown it."""
        for _ in range(int(seconds / 0.02)):
            if all(
                document.library.item(key)["state"] in ("done", "none") for key in document.library.sources
            ) and not (document.owner.reader and document.owner.reader.workers):
                return
            time.sleep(0.02)
        self.fail({key: document.library.item(key) for key in document.library.sources})

    def check(self, document, words: str, n: int = 0) -> tuple[int, dict]:
        """The n-th check of the phrase that holds these words."""
        i = next(i for i, claim in enumerate(document.paper.claims) if words in claim)
        return i, document.checks.of(i)[n] if document.checks.of(i) else {}

    def answer(self, document, words: str, answer: str, n: int = 0, **more) -> dict:
        i, one = self.check(document, words, n)
        return document.answer(
            {
                "phrase": i,
                "source": one["source"],
                "answer": answer,
                "spent": 5,
                "worked": 20,
                "sha256": document.library.item(one["source"]).get("sha256", ""),
                **more,
            }
        )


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

        def words(text):
            return set(re.findall(r"[^\W\d_]{3,}", text.lower()))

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

    def test_what_the_person_chooses(self):
        document = self.home.add("manuscript.pdf", manuscript())
        self.read(document)
        i, one = self.check(document, "Nobody has read", 1)
        self.assertEqual((one["source"], one["choose"]), ("", []))
        # nobody of that name: a title
        self.assertEqual(
            document.choose(i, cite=one["cite"], said="Smith")["source"], document.checks.of(i)[1]["source"]
        )
        self.assertEqual(document.library.sources[document.checks.of(i)[1]["source"]]["titled"], True)
        document.forget(i, document.checks.of(i)[1]["source"], one["cite"])
        document.choose(i, cite=one["cite"], said="virtanen 1999")
        self.assertEqual(document.checks.of(i)[1]["source"], document.paper.entries[2])
        self.assertEqual(document.shown()["citations"], [9, 0])
        document.choose(i, cite=one["cite"], said="4")
        self.assertEqual(document.checks.of(i)[1]["source"], document.paper.entries[3])
        self.assertEqual(document.choose(i, cite=one["cite"], said="a"), {"source": document.checks.of(i)[1]["source"]})
        walk, _ = self.check(document, "People who walk")  # a phrase that cites nothing
        key = document.choose(walk, said=self.site.base + "/news")["source"]
        self.read(document)
        self.assertEqual(document.view(walk, key)["places"][0]["text"], "People who walk every day live longer.")
        self.assertEqual(document.view(walk, key)["part"], "web page")
        book, one = self.check(document, "Nobody has read", 0)
        # the entry is this work, for every phrase that cites it
        document.choose(book, one["source"], one["cite"], said="doi:10.1000/good")
        self.read(document)
        view = document.view(book, one["source"])
        self.assertEqual((view["outcome"], view["wrong"], view["work"]), ("read", [], "doi:10.1000/good"))
        again = self.begun().document(document.id)
        self.read(again)
        self.assertEqual((again.view(book, one["source"])["outcome"], len(again.checks.of(walk))), ("read", 1))
        again.forget(book, one["source"], one["cite"])
        self.read(again)
        self.assertEqual(again.view(book, one["source"])["outcome"], "not-found")
        with self.assertRaises(ValueError):
            document.choose(walk, said=" ")

    def test_a_slip_in_an_entry(self):
        """Another year than the work with its very title has: the person sees both, in the check, in the list and in
        the report, and may take the work with one press; nothing is said to be wrong."""
        document = self.home.add(
            "a.txt",
            b"Barley grows in acid soils [1].\n\nReferences\n\n1. Virtanen O. Soil acidity and the growth of "
            b"barley in northern Finland. Agronomy 1989;7:30-1.\n",
        )
        self.read(document)
        i, one = self.check(document, "Barley grows")
        view, state, said = (
            document.view(i, one["source"]),
            document.state()["sources"][one["source"]],
            "Crossref has a work with this title by Virtanen, 1999; the reference gives another year",
        )
        self.assertEqual(
            (view["outcome"], view["wrong"], view["slips"], view["near"], state["slips"]),
            (
                "not-found",
                [],
                [said],
                [{"take": "10.1000/barley", "link": "https://doi.org/10.1000/barley", "says": said}],
                [said],
            ),
        )
        self.assertIn(f"1989;7:30-1.<br><b>{said}.</b></li>", report(document))
        document.choose(i, one["source"], one["cite"], said=view["near"][0]["take"])
        self.read(document)
        view = document.view(i, one["source"])
        self.assertEqual(
            (view["title"][:12], view["wrong"], view["near"], view["work"]), ("Soil acidity", [], [], "10.1000/barley")
        )

    def test_two_entries_that_are_mixed_up(self):
        """The authors of two of them have changed places: each says with which one, in the check, in the list and in
        the report."""
        text = (
            "Barley grows in acid soils [1]. Aspirin lowers the risk [2].\n\nReferences\n\n1. Peto R, Roe A. Soil "
            "acidity and the growth of barley in northern Finland. Agronomy 1999;3:44-50.\n2. Virtanen O, Berg L. "
            "Daily aspirin and the risk of stroke in older adults. J Neurol 2018;5:1-9.\n"
        )
        self.services.known.update(
            {
                "10.1000/barley": {
                    **self.services.known["10.1000/barley"],
                    "author": [{"family": "Virtanen", "given": "Olga"}, {"family": "Berg", "given": "Lars"}],
                },
                "10.1000/daily": {
                    **self.services.known["10.1000/good"],
                    "title": ["Daily aspirin and the risk of stroke in older adults"],
                    "author": [{"family": "Peto", "given": "Rolf"}, {"family": "Roe", "given": "Ann"}],
                },
            }
        )
        document = self.home.add("a.txt", text.encode())
        self.read(document)
        for begin, label in (("Barley grows", "[2]"), ("Aspirin lowers", "[1]")):
            i, one = self.check(document, begin)
            said = f"It may be mixed up with {label}: the people whom it names are the authors of that one"
            self.assertEqual(
                (document.view(i, one["source"])["wrong"][-1], document.state()["sources"][one["source"]]["wrong"][-1]),
                (said, said),
            )
            self.assertIn(f"{said}.</b>", report(document))

    def test_an_entry_that_was_not_looked_up(self):
        """What does not look like a reference is not sent out; the report says so, and not only that it could not be
        opened."""
        document = self.home.add(
            "a.txt",
            b"Aspirin helps after a stroke [1]. Walking helps [2].\n\nReferences\n\n1. Peto R. Aspirin and "
            b"stroke: a trial. J Neurol 2018;5:1-9. doi:10.1000/good\n"
            b"2. We asked the nurses in 2019 what they had seen, and they have told us that it was so.\n",
        )
        self.read(document)
        self.assertEqual(
            [document.library.item(key)["outcome"] for key in document.library.sources], ["read", "not-asked"]
        )
        said = report(document)
        self.assertIn("Not looked up, for it does not look like a reference: 1</h2>", said)
        self.assertGreater(said.count("We asked the nurses in 2019"), 1)

    def test_a_doi_pasted_as_a_link(self):
        """The person names the right DOI of an entry, as the browser's address has it; nothing is held against the
        author for that."""
        document = self.home.add("a.txt", TEXT.encode())
        self.read(document)
        i, one = self.check(document, "A closed study says")
        document.choose(i, one["source"], one["cite"], said="https://doi.org/10.1000/barley")
        self.read(document)
        self.assertEqual(
            (document.library.item(one["source"])["title"][:12], document.state()["sources"][one["source"]]["wrong"]),
            ("Soil acidity", []),
        )
        # it is told which work that is: the DOI may be mistyped
        title = "Soil acidity and the growth of barley in northern Finland"
        self.assertEqual(
            (document.view(i, one["source"])["called"], document.state()["sources"][one["source"]]["called"]),
            (title, title),
        )

    def test_the_title_of_a_work_whose_entry_gives_none(self):
        """An entry that is nothing but a number, or a name with a journal: the person sees what work it is."""
        document = self.home.add(
            "a.txt",
            b"Aspirin helps after a stroke [1]. Barley grows in acid soils [2]. It was withdrawn later "
            b"[3].\n\nReferences\n\n1. https://doi.org/10.1000/good\n"
            b"2. Virtanen et al., Agronomy 1999;3:44\n3. Roe A. A study that was withdrawn. J Neurol 2015;5:1-9. "
            b"doi:10.1000/retracted\n",
        )
        self.read(document)
        for words, called in (
            ("Aspirin helps", "Aspirin and stroke: a trial"),
            ("Barley grows", "Soil acidity and the growth of barley in northern Finland"),
            ("It was withdrawn", ""),
        ):
            i, one = self.check(document, words)
            self.assertEqual(
                (document.view(i, one["source"])["called"], document.state()["sources"][one["source"]]["called"]),
                (called, called),
                words,
            )

    def test_an_address_of_the_manuscript(self):
        """It is opened when the person agrees, and the agreement is kept; an address that is no web page is no link."""
        text = f"People who walk live longer [1]. It is so [2].\n\nReferences\n\n1. Lyon Hospital. News. {self.site.base}/news\n2. Roe A. A book. javascript:alert(1), 1950.\n3. Poe B. Another. 1951."
        document = self.home.add("web.txt", text.encode())
        self.read(document)
        i, one = self.check(document, "People who walk")
        self.assertEqual((document.view(i, one["source"])["outcome"], self.site.paths()), ("address", []))
        document.again(one["source"])
        self.read(document)
        self.assertEqual(
            (document.view(i, one["source"])["outcome"], document.view(i, one["source"])["places"][0]["text"]),
            ("read", "People who walk every day live longer."),
        )
        again = self.begun().document(document.id)
        self.read(again)
        self.assertEqual(again.view(i, one["source"])["outcome"], "read")
        i, one = self.check(document, "It is so")
        document.library.sources[one["source"]]["address"] = "javascript:alert(1)"
        self.assertEqual(document.view(i, one["source"])["link"], "")

    def test_two_entries_that_fit(self):
        text = (
            "Sleep helps memory (Smith, 2020). Food helps too (Smith, 2020).\n\nReferences\n\nSmith, A. (2020). "
            "Sleep and memory in adults. Sleep, 5, 1-9.\n"
            "Smith, B. (2020). Food and memory in adults. Food, 6, 1-9.\nZola, E. (1990). Nothing to do with it. "
            "Paris Press.\n"
        )
        document = self.home.add("two.txt", text.encode())
        i, one = self.check(document, "Sleep helps")
        self.assertEqual((one["source"], one["choose"]), ("", document.paper.entries[:2]))
        self.assertEqual(document.shown()["citations"], [0, 2])
        self.assertEqual([piece[1:] for piece in document.shown()["text"][0]][:3], [[i, 0], [i, 1], [i, 0]])
        self.assertEqual(
            document.choose(i, cite=one["cite"], said="Smith 2020"), {"choose": document.paper.entries[:2]}
        )
        document.choose(i, cite=one["cite"], entry=document.paper.entries[0])
        food, other = self.check(document, "Food helps")
        # remembered for the same words
        self.assertEqual(
            (document.shown()["citations"], other["source"], other["mine"]), ([2, 0], document.paper.entries[0], True)
        )
        self.assertEqual(
            "".join(piece[0] for block in document.shown()["text"] for piece in block), text.replace("\n", "")
        )

    def test_an_entry_that_no_citation_was_tied_to(self):
        """The window says that it was not tied, and where its author is named; "not cited" is said of the others alone."""
        listed = (
            "\n\nReferences\n\nSmith, A. (2020). Sleep and memory in adults. Sleep, 5, 1-9.\nNagle, G. (2004). "
            "Stones in a box. Boxes, 6, 1-9.\nZola, E. (1990). Nothing to do with it. Paris Press.\n"
        )
        document = self.home.add(
            "named.txt", ("Sleep helps memory (Smith, 2020). We follow Nagle in the rest of it." + listed).encode()
        )
        told = {one["text"][:4]: one.get("named") for one in document.shown()["sources"].values()}
        self.assertEqual(told, {"Smit": None, "Nagl": {"phrase": 1, "page": -1}, "Zola": None})
        document = self.home.add(
            "named.pdf",
            make_pdf(
                [
                    column(["Sleep helps memory (Smith, 2020)."], 54, 740),
                    column(["We follow Nagle in the rest of it, as others did before us."], 54, 740)
                    + [(54, 600, 12, "References")]
                    + column(listed.split("\n")[4:], 54, 580),
                ]
            ),
        )
        self.assertEqual([one["named"]["page"] for one in document.shown()["sources"].values() if "named" in one], [1])

    def test_a_source_as_a_file(self):
        document = self.home.add("manuscript.pdf", manuscript())
        self.read(document)
        i, one = self.check(document, "walking helps")
        texts = (
            [
                "A study behind a paywall",
                "",
                "We followed adults for ten years, and in this group walking helped a lot.",
            ],
            ["The town has a river and a bridge."],
            ["Its winter is mild."],
        )
        file = make_pdf([[*column(lines, 72, 700), (300, 30, 10, str(33 + n))] for n, lines in enumerate(texts)])
        document.give(i, one["source"], one["cite"], "poe 2018.pdf", file)
        view = document.view(i, one["source"])
        self.assertEqual(
            (view["outcome"], view["where"], view["given"], "doubt" in view), ("read", "a file you gave", True, False)
        )
        self.assertEqual(
            view["places"][0]["opens"],
            f"/api/documents/{document.id}/files/{one['source']}/poe%202018.pdf#page=1&:~:text=years%2C%20and%20in%20this%20group%20walking%20helped",
        )
        self.assertEqual((view["places"][0]["number"], view["title"]), ("33", "A study behind a paywall"))
        wrong = make_pdf(
            [column(["Barley in Finland", "", "Barley grows well in soils that have been limed for years."], 72, 700)]
        )
        document.give(i, one["source"], one["cite"], "other.pdf", wrong)
        self.assertIn("is it the right file?", document.view(i, one["source"])["doubt"])
        self.assertEqual(self.begun().document(document.id).view(i, one["source"])["outcome"], "read")  # kept
        document.forget(i, one["source"], one["cite"])
        self.assertEqual(document.view(i, one["source"])["outcome"], "closed")
        walk, _ = self.check(document, "People who walk")
        key = document.give(walk, "", None, "walk.txt", b"People who walk live longer, says this file of plain text.")[
            "source"
        ]
        self.assertTrue(
            document.view(walk, key)["places"][0]["opens"].endswith(
                "/walk.txt#:~:text=People%20who%20walk%20live%20longer%2C%20says%20this"
            )
        )
        document.forget(walk, key)
        self.assertEqual(document.checks.of(walk), [])
        with self.assertRaises(ValueError):
            document.give(walk, "", None, "scan.pdf", make_pdf([[]]))
        self.assertEqual(document.checks.of(walk), [])

    def test_a_source_about_something_else(self):
        """Told when two thirds of the other sources share more words with the phrase, by the beginnings of the texts
        and by the whole; with an abstract alone, nine tenths by the beginnings; with fewer than ten sources read,
        nothing is."""
        listed = "\n".join(
            f"{n}. Author{n} A. Aspirin and stroke, part {n}. J Neurol 2018;{n}:1-9." for n in range(1, 13)
        )
        document = self.home.add(
            "list.txt",
            (
                "Aspirin lowers the risk of stroke in adults [1]. Two trials agree on aspirin [2, 3].\n\nReferences\n\n"
                + listed
            ).encode(),
        )
        self.read(document)
        (i, one), (two, _) = self.check(document, "Aspirin lowers"), self.check(document, "Two trials")
        near, far = (
            "Aspirin lowers the risk of stroke. We asked adults from Lyon. ",
            "Barley grows badly on the acid soil of the north. ",
        )

        def read(n: int, text: str, part: str = "full text", outcome: str = "read") -> None:
            self.home.reader.take(
                f"{document.id}/{document.paper.entries[n]}",
                {
                    "state": "done",
                    "outcome": outcome,
                    "part": part,
                    "url": "https://x.org/",
                    "sha256": f"{part} {text}",
                    "sentences": cut(text),
                },
            )

        for n in range(1, 12):
            read(n, near)
        self.assertEqual(document.vocabulary.apart(i, one["source"]), [])  # it was not read
        for text, part, said in (
            (far, "full text", [11, 11]),
            (near, "full text", []),
            (far * 60 + near, "full text", []),
            (near + far * 60, "full text", []),
            (far, "abstract", [11, 11]),
            (near, "abstract", []),
            (far * 60 + near, "abstract", [11, 11]),
        ):
            read(0, text, part)
            self.assertEqual(document.vocabulary.apart(i, one["source"]), said, (text[:60], part))
        # so many others are as far from it
        for n, whole, abstract in ((1, [10, 11], [10, 11]), (2, [9, 11], []), (3, [8, 11], []), (4, [], [])):
            read(n, far)
            for part, said in (("full text", whole), ("abstract", abstract)):
                read(0, far, part)
                self.assertEqual(document.vocabulary.apart(i, one["source"]), said, (n, part))
        # the other source of this phrase is not counted, nor an abstract among whole texts
        self.assertEqual(document.vocabulary.apart(two, document.paper.entries[1]), [7, 9])
        for n in range(1, 5):
            read(n, near)
        read(
            0,
            "Aspirin senkt das Risiko für einen Schlaganfall. Wir haben die Erwachsenen aus der Stadt gefragt, "
            "und sie haben es auch gesagt.",
        )
        # the right paper, in German: it shares no words, whatever it says
        self.assertEqual(document.vocabulary.apart(i, one["source"]), [])
        read(0, far)
        self.assertEqual(document.view(i, one["source"])["apart"], [11, 11])
        self.assertEqual(document.view(i, one["source"])["hinted"], [0, 0])
        self.assertEqual(
            [
                self.answer(document, "Aspirin lowers", DENIES, place=0, **more)["apart"]
                for more in ({"apart": True}, {})
            ],
            [True, False],
        )
        self.assertEqual(
            document.view(i, one["source"])["hinted"], [0, 0]
        )  # the last answer was given without the hint
        self.answer(document, "Aspirin lowers", CONFIRMS, place=0, apart=True)
        self.assertEqual(document.view(i, one["source"])["hinted"], [1, 1])  # one check, whatever was said of it before
        for n in (9, 10):
            read(n, "", outcome="closed")
        self.assertEqual(document.vocabulary.apart(i, one["source"]), [9, 9])
        read(11, "", outcome="closed")
        self.assertEqual(document.vocabulary.apart(i, one["source"]), [])  # nine are read

    def test_words_that_other_sources_have(self):
        """Of the other sources that were read whole, but for those that the phrase cites as well, it is known which
        have a word."""
        listed = "\n".join(
            f"{n}. Author{n} A. Aspirin and stroke, part {n}. J Neurol 2018;{n}:1-9." for n in range(1, 7)
        )
        document = self.home.add(
            "list.txt",
            (
                "As a result aspirin lowers the risk of stroke [1, 2]. It is said that this was known to the "
                "people of the town.\n\nReferences\n\n" + listed
            ).encode(),
        )
        self.read(document)
        i, one = self.check(document, "As a result")
        self.assertEqual(document.vocabulary.common(i, one["source"]), {})
        meant, empty, town = (
            "Aspirin and stroke.",
            "The result was clear, a risk.",
            "The bridges of the town are old, and it is said that they were built by the people.",
        )
        for n, said in enumerate(
            (
                [empty, meant],
                ["Stroke."],
                ["The result and the risk of it."],
                ["The result."],
                ["The risk of a result."],
                ["Aspirin and stroke."],
            )
        ):
            item = {
                "state": "done",
                "outcome": "read",
                "part": "abstract" if n == 5 else "full text",
                "url": "https://x.org/",
                "sha256": str(n),
                "sentences": [{"text": one} for one in [town] * 25 + said],
            }
            self.home.reader.take(f"{document.id}/{document.paper.entries[n]}", item)
        self.assertEqual(
            {word: round(share, 2) for word, share in document.vocabulary.common(i, one["source"]).items()},
            {"result": 1, "aspirin": 0, "lower": 0, "risk": 0.67, "strok": 0},
        )
        self.assertEqual(document.view(i, one["source"])["places"][0]["text"], meant)

    def test_what_an_older_version_has_kept(self):
        """It is cut into sentences anew, so that it has all its marks: a source of the web is read again, a file is
        there. A source whose site shuts out the crawlers that train AI was not read then, and is now."""
        document = self.home.add("short.txt", TEXT.encode())
        self.read(document)
        i, one = self.check(document, "Aspirin lowers the risk")
        walk, _ = self.check(document, "People who walk")
        key = document.give(
            walk, "", None, "walk.txt", b"People who walk live longer [3], says this file of plain text."
        )["source"]
        for file in [*document.folder.glob("sources/*.json"), *document.folder.glob("given/*.json")]:
            kept = json.loads(file.read_text(encoding="utf-8"))
            old = {
                **{k: v for k, v in kept.items() if k != "cut"},
                **({"sentences": [{"text": "An old cut of it."}]} if "sentences" in kept else {}),
            }
            file.write_text(json.dumps(old), encoding="utf-8")
        document = self.begun().document(document.id)
        self.read(document)
        self.assertTrue(document.view(i, one["source"])["places"][0]["relays"])
        self.assertEqual(
            [(place["text"], place["relays"]) for place in document.view(walk, key)["places"]],
            [("People who walk live longer [3], says this file of plain text.", True)],
        )
        file = document.folder / "sources" / f"{one['source']}.json"
        kept = {k: v for k, v in json.loads(file.read_text(encoding="utf-8")).items() if k not in ("cut", "sentences")}
        file.write_text(json.dumps({**kept, "outcome": "refused-ai-opt-out"}), encoding="utf-8")
        document = self.begun().document(document.id)
        self.read(document)
        self.assertTrue(document.view(i, one["source"])["places"])

    def test_a_table(self):
        """A phrase is shown and printed word for word, with the head of its table. Numbers alone say nothing that could
        be checked: they are no check, neither to come nor in a measurement nor in the report."""
        rows = [("Peto R (2018)", "Risk of stroke", "0.8"), ("Virtanen O (1999)", "Growth of barley", "1.2")]
        numbers = [("[1]", "12.4", "3"), ("[2]", "0.5", "7")]
        cells = [
            (x, 640 - 14 * n, 10, cell)
            for n, row in enumerate([("Work", "Of what", "Change"), *rows])
            for x, cell in zip((40, 200, 330), row)
        ]
        cells += [(x, 560 - 14 * n, 10, cell) for n, row in enumerate(numbers) for x, cell in zip((40, 200, 330), row)]
        listed = column(
            [
                "References",
                "",
                "1. Peto R. Aspirin and stroke: a trial. J Neurol 2018;5:1-9. doi:10.1000/good",
                "2. Virtanen O. Soil acidity and the growth of barley in northern Finland. Agronomy 1999;3:44-50.",
            ],
            40,
            400,
            9,
            13,
        )
        document = self.home.add(
            "table.pdf",
            make_pdf(
                [
                    [
                        *column(
                            ["Many adults take aspirin every day [1], and barley grows in the north [2]."], 40, 720
                        ),
                        *cells,
                        *listed,
                    ]
                ]
            ),
        )
        self.read(document)
        i, one = self.check(document, "Risk of stroke")
        view = document.view(i, one["source"])
        self.assertEqual(
            ([view[k] for k in ("text", "head", "mute")], view["places"][0]["text"][:35]),
            (
                ["Peto R (2018) | Risk of stroke | 0.8", "Work | Of what | Change", False],
                "Daily aspirin lowered the risk of s",
            ),
        )
        mute = [i for i, phrase in enumerate(document.paper.phrases) if phrase["cites"] and document.paper.mute[i]]
        self.assertEqual([document.paper.wording(i)["text"] for i in mute], ["[1] | 12.4 | 3", "[2] | 0.5 | 7"])
        self.assertEqual(
            (
                document.shown()["phrases"][mute[0]]["mute"],
                "places" in document.view(mute[0], document.checks.of(mute[0])[0]["source"]),
            ),
            (True, False),
        )
        self.answer(document, "Risk of stroke", CONFIRMS, place=view["places"][0]["n"])
        text = report(document)
        self.assertIn(
            "4 checks, each of a phrase and one source of it: 1 confirmed, 0 not confirmed, 0 not found among "
            "the places shown, 3 not looked at. 2 more citations stand beside numbers alone",
            text,
        )
        self.assertIn("<span class=of>Work | Of what | Change</span><br>Peto R (2018) | Risk of stroke | 0.8<br>", text)
        self.assertNotIn("12.4", text)
        self.assertRaisesRegex(ValueError, "there are 1$", document.measure)

    def test_what_was_torn_apart(self):
        """An older SaysWhere took half an entry for all of it, or two for one: what was said of it goes to the whole
        one, or to the first."""
        for n, old in enumerate(
            (
                TEXT.replace(" a trial. J Neurol 2018;5:1-9. doi:10.1000/good", ""),
                TEXT.replace("doi:10.1000/good\n2. ", "doi:10.1000/good "),
            )
        ):
            self.assertNotEqual(old, TEXT)
            read = files.read
            with mock.patch.object(files, "read", lambda name, data: read(name, old.encode())):
                document = self.home.add("short.txt", (TEXT + "\n" * n).encode())  # another manuscript each time
                self.answer(document, "Aspirin lowers the risk", CONFIRMS)
                was = self.check(document, "Aspirin lowers the risk")[1]["source"]
            again = self.begun().document(document.id)
            one = self.check(again, "Aspirin lowers the risk")[1]
            self.assertNotEqual(one["source"], was)
            self.assertEqual((again.state()["answers"].get(one["id"]), again.homeless()), (CONFIRMS, []))

    def test_what_lost_its_label(self):
        """An older SaysWhere left the label in the text of an entry, glued two entries together, and did not see their
        citations. The answers to all of these stand; also one to a row of a table, which is kept with the head of the
        table."""
        ours, theirs = (
            "A. Roe. Counting birds in a town. J Birds 1, 1-9, 2001.",
            "Number of birds. The long list of birds.",
        )
        text = f"Birds are counted in the town every spring [Roe 2001]. On the side of theory (an older survey is [Tarn 1999]), Roe has shown that they return.\n\nReferences\n\n[Roe 2001] {ours}\n[Tarn 1999] B. Tarn. {theirs}\n"
        document = self.home.add("labels.txt", text.encode())
        (first, one), (second, other) = (
            self.check(document, "Birds are counted"),
            self.check(document, "On the side of theory"),
        )
        for n, (phrase, source, i, right) in enumerate(
            (
                ("Birds are counted in the town every spring.", f"[Roe 2001] {ours}", first, one),
                (
                    "Birds are counted in the town every spring [Roe 2001].",
                    f"[Roe 2001] {ours} \u2022 [Tarn 1999] B. Tarn. {theirs}",
                    first,
                    one,
                ),
                (
                    "On the side of theory, Roe has shown that they return.",
                    f"[Tarn 1999] B. Tarn. {theirs}",
                    second,
                    other,
                ),
            )
        ):
            self.home.answers = Answers(home.folder() / f"answers{n}.jsonl")
            self.home.answers.add(
                {
                    "id": "old",
                    "document": document.id,
                    "phrase": phrase,
                    "phrase_id": "0123456789ab",
                    "source": source,
                    "source_id": "ba9876543210",
                    "answer": DENIES,
                }
            )
            again = Document(document.folder, self.home)
            self.assertEqual((again.state()["answers"], again.homeless()), ({right["id"]: DENIES}, []), phrase)
        rows = [
            ("Work", "Of what", "Change"),
            ("Peto R (2018)", "Risk of stroke", "0.8"),
            ("Virtanen O (1999)", "Growth of barley", "1.2"),
        ]
        table = self.home.add(
            "table.pdf",
            make_pdf(
                [
                    [
                        *[
                            (x, 640 - 14 * n, 10, cell)
                            for n, row in enumerate(rows)
                            for x, cell in zip((40, 200, 330), row)
                        ],
                        *column(
                            [
                                "References",
                                "",
                                "1. Peto R. Aspirin and stroke: a trial. J Neurol 2018;5:1-9.",
                                "2. Virtanen O. Soil acidity and barley. Agronomy 1999;3:44-50.",
                            ],
                            40,
                            500,
                            9,
                            13,
                        ),
                    ]
                ]
            ),
        )
        i, one = self.check(table, "Risk of stroke")
        self.home.answers.add(
            {
                "id": "row",
                "document": table.id,
                "phrase": "Work | Of what | Change | [1] | Risk of stroke | 0.8",
                "phrase_id": "0123456789ab",
                "source": table.library.sources[one["source"]]["text"],
                "source_id": one["source"],
                "answer": DENIES,
            }
        )
        self.assertEqual(Document(table.folder, self.home).state()["answers"], {one["id"]: DENIES})

    def test_what_is_read_otherwise_now(self):
        """A newer SaysWhere reads a few phrases and entries a little otherwise: a hyphen, a point, the edge of a table.
        What the person said of them goes over to the same ones; what fits none is told in the report."""
        document = self.home.add("short.txt", TEXT.encode())
        self.read(document)
        for words, said in (
            ("Aspirin lowers the risk", CONFIRMS),
            ("It was withdrawn", DENIES),
            ("Barley grows", NOWHERE),
        ):
            self.answer(document, words, said)
        i, one = self.check(document, "walking helps")
        document.later(one["id"], True)
        walk, _ = self.check(document, "People who walk")
        mine = document.choose(walk, said="A study of people who walk every day and live longer")["source"]
        given = document.give(
            self.check(document, "Nobody has read")[0],
            self.check(document, "Nobody has read")[1]["source"],
            None,
            "book.txt",
            b"This is the last book, and nobody has read it.",
        )["source"]
        was = {name: list(getattr(document.paper, name)) for name in ("ids", "entries")}

        otherwise = (
            TEXT.replace("Aspirin lowers the risk of stroke", "Aspirin low-ers the risk of stroke")
            .replace("walking helps", "walk-ing helps")
            .replace("People who walk live longer", "People who walk live long-er")
            .replace("Aspirin and stroke: a trial", "Aspirin and stroke : a trial")
            .replace("A book that no one", "A book that no-one")
            .replace("Barley grows in acid soils", "Something else altogether is said here")
        )
        read = files.read
        with mock.patch.object(
            files,
            "read",
            lambda name, data: read(name, otherwise.encode() if data == TEXT.encode() else data),
        ):
            again = self.begun().document(document.id)
            self.read(again)
            for words in ("Aspirin low-ers", "walk-ing helps", "People who walk"):
                self.assertNotIn(again.paper.ids[self.check(again, words)[0]], was["ids"])
            answers = again.state()["answers"]
            i, one = self.check(again, "Aspirin low-ers")
            self.assertEqual(
                (answers[one["id"]], answers[self.check(again, "It was withdrawn")[1]["id"]]), (CONFIRMS, DENIES)
            )
            self.assertNotIn(one["source"], was["entries"])  # its entry is read otherwise, too
            self.assertEqual(again.state()["later"], [self.check(again, "walk-ing helps")[1]["id"]])
            self.assertEqual(
                [one["source"] for one in again.checks.of(self.check(again, "People who walk")[0])], [mine]
            )
            i, one = self.check(again, "Nobody has read")
            self.assertEqual((one["source"] == given, again.view(i, one["source"])["file"]), (False, "book.txt"))
            text = report(again)
            self.assertIn("1 confirmed, 1 not confirmed, 0 not found", text)
            self.assertIn("reads otherwise: 1</h2>", text)
            self.assertIn("<li>Barley grows in acid soils.<br><span class=of>place not found: Virtanen O.", text)
            self.assertIsNone(again.undo())  # the last answer: its phrase is not here
            self.assertEqual(
                again.undo(),
                {
                    "phrase": self.check(again, "It was withdrawn")[0],
                    "source": self.check(again, "It was withdrawn")[1]["source"],
                },
            )

    def test_a_table_that_was_no_table(self):
        """An older SaysWhere had its rows without their bars and their head; an answer to one goes over as well."""
        rows = [
            ("Work", "Of what", "Change"),
            ("Peto R (2018)", "Risk of stroke", "0.8"),
            ("Virtanen O (1999)", "Growth of barley", "1.2"),
        ]
        document = self.home.add(
            "table.pdf",
            make_pdf(
                [
                    [
                        *[
                            (x, 640 - 14 * n, 10, cell)
                            for n, row in enumerate(rows)
                            for x, cell in zip((40, 200, 330), row)
                        ],
                        *column(
                            [
                                "References",
                                "",
                                "1. Peto R. Aspirin and stroke: a trial. J Neurol 2018;5:1-9.",
                                "2. Virtanen O. Soil acidity and barley. Agronomy 1999;3:44-50.",
                            ],
                            40,
                            500,
                            9,
                            13,
                        ),
                    ]
                ]
            ),
        )
        i, one = self.check(document, "Risk of stroke")
        self.home.answers.add(
            {
                "id": "old",
                "document": document.id,
                "phrase": "Risk of stroke 0.8",
                "phrase_id": "0123456789ab",
                "source": document.library.sources[one["source"]]["text"],
                "source_id": one["source"],
                "answer": DENIES,
            }
        )
        self.assertEqual(self.begun().document(document.id).state()["answers"], {one["id"]: DENIES})

    def test_a_service_that_does_not_answer(self):
        """The reference is called neither right nor wrong; it is said in the list and in the report, and asked again
        when the manuscript is opened the next time."""
        self.services.failing = {"/crossref/": [403] * 99}
        document = self.home.add(
            "short.txt",
            b"Aspirin helps [1]. Walking helps [2].\n\nReferences\n\n1. Peto R. Aspirin and stroke: a trial. J "
            b"Neurol 2018;5:1-9. doi:10.1000/good\n"
            b"2. Virtanen O. Soil acidity and the growth of barley in northern Finland. Agronomy 1999;3:44-50.\n",
        )
        self.read(document)
        told = [document.state()["sources"][key] for key in document.paper.entries]
        self.assertEqual(
            [(one["outcome"], one["wrong"], one["unreached"][:8]) for one in told],
            [("read", [], "Crossref"), ("error", [], "Crossref")],
        )
        self.assertIn("Not fully checked, for a service did not answer: 2", report(document))
        self.services.failing = {}
        document = self.begun().document(document.id)
        self.read(document)
        self.assertEqual([one["unreached"] for one in document.state()["sources"].values()], ["", ""])
        self.assertNotIn("Not fully checked", report(document))

    def test_one_of_several_services_does_not_answer(self):
        """What the others do not have may be there: nothing is said against the reference, nothing of it is kept, and
        all are asked again when the manuscript is opened the next time."""
        self.services.failing = {"/arxiv": [403] * 99, "/datacite": [403] * 99}
        document = self.home.add(
            "short.txt",
            b"Boats of paper cross a lake [1].\n\nReferences\n\n1. Lindqvist M, Brandt Y, Fernsby O, Quist P, "
            b"Ostrom R. Paper boats that cross a lake by themselves. In ICLR, 2022.\n",
        )
        self.read(document)
        (told,), (key,) = document.state()["sources"].values(), document.paper.entries
        self.assertEqual(
            (told["outcome"], told["wrong"], told["unreached"], told["unfound"][:51]),
            ("not-found", [], "arXiv did not answer", "Not found at Crossref, Europe PMC or Open Library: c"[:51]),
        )
        self.assertIn("Not fully checked, for a service did not answer: 1", report(document))
        self.assertFalse((document.folder / "sources" / f"{key}.json").exists())
        self.services.failing = {}
        document = self.begun().document(document.id)
        self.read(document)
        (told,) = document.state()["sources"].values()
        self.assertEqual(
            (told["outcome"], told["wrong"], told["unreached"], told["unfound"], told["slips"]),
            ("read", [], "", "", []),
        )

    def test_what_may_be_read_tomorrow(self):
        """The day's allowance of OpenAlex is used up: what was read instead is shown and not kept, so that the next
        opening of the manuscript asks again."""
        document = self.home.add("short.txt", TEXT.encode())
        self.read(document)
        i, one = self.check(document, "walking helps")
        file = document.folder / "sources" / f"{one['source']}.json"
        file.unlink()
        for item, kept in (
            ({"outcome": "allowance"}, False),
            ({"outcome": "read", "part": "abstract", "without": "allowance", "sentences": []}, False),
            ({"outcome": "closed"}, True),
        ):
            document.kept(one["source"], item)
            self.assertEqual(file.is_file(), kept, item)

    def test_not_among_these(self):
        """Before the person says so there are further places and the whole text to search, and the report tells how far
        it was looked for, not that the source has no such place."""
        document = self.home.add(
            "short.txt",
            b"Aspirin was tried in the towns of the north [1].\n\nReferences\n\n1. Lee C. A study of many towns. "
            b"J Neurol 2017;8:1-9.\n",
        )
        self.read(document)
        (i, _), key = self.check(document, "Aspirin was tried"), document.paper.entries[0]
        text = (
            " ".join(f"Aspirin was tried in town number {n}, and in the towns near it." for n in range(60))
            + " A nurse of the last town said that it did not help."
        )
        self.home.reader.take(
            f"{document.id}/{key}",
            {
                "state": "done",
                "outcome": "read",
                "part": "full text",
                "url": "https://x.org/",
                "sha256": "s",
                "sentences": cut(text),
            },
        )
        self.assertEqual(
            [
                (len(view["places"]), view["more"], view["size"])
                for count in (10, 20, 50, 90)
                for view in [document.view(i, key, count)]
            ],
            [(10, True, 61), (20, True, 61), (50, False, 61), (50, False, 61)],
        )
        found = document.view(i, key, said="nurse help")
        self.assertEqual(
            ([place["text"] for place in found["places"]], found["said"], found["more"]),
            (["A nurse of the last town said that it did not help."], "nurse help", False),
        )
        self.assertTrue(found["places"][0]["opens"].startswith("https://x.org/#:~:text="))
        line = self.answer(document, "Aspirin was tried", NOWHERE, seen=20, searched=["nurse help"])
        self.assertEqual([line[k] for k in ("seen", "of", "searched")], [20, 61, ["nurse help"]])
        told = report(document)
        self.assertIn(
            "20 of its 61 sentences were shown, the closest to the phrase; the whole text was searched for "
            "\u201cnurse help\u201d.",
            told,
        )
        self.assertIn("Not found among the places shown: 1", told)

    def test_a_book_for_all_its_phrases(self):
        """A file that is given once, a whole book, say, is the source of every phrase that cites it."""
        document = self.home.add(
            "short.txt",
            b"The king may stand still [1]. The rook runs far [1]. The bishop is slow in winter "
            b"[1].\n\nReferences\n\n1. Mole K. Pieces on a farm. 6th ed. Farm Press; 2013.\n",
        )
        self.read(document)
        (first, one), (last, _) = self.check(document, "The king"), self.check(document, "The bishop")
        self.assertEqual(document.view(last, one["source"])["outcome"], "not-found")
        document.give(
            first,
            one["source"],
            one["cite"],
            "pieces.txt",
            (
                "Pieces on a farm\n\n"
                + "The barn is old. " * 400
                + "In winter the bishop is slow, and nobody knows why."
            ).encode(),
        )
        view = document.view(last, one["source"])
        self.assertEqual(
            (view["outcome"], view["places"][0]["text"]),
            ("read", "In winter the bishop is slow, and nobody knows why."),
        )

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

    def test_an_abstract_alone(self):
        document = self.home.add(
            "short.txt",
            b"Walking helps after a stroke [1].\n\nReferences\n\n1. Fox D. A study with nothing but an abstract. "
            b"J Neurol 2013;10:1-9. doi:10.1000/abstract\n",
        )
        self.read(document)
        i, one = self.check(document, "Walking helps")
        self.assertEqual([document.view(i, one["source"])[k] for k in ("part", "without")], ["abstract", "closed"])
        self.answer(document, "Walking helps", CONFIRMS, place=0)
        self.assertIn("Only the abstract was read.", report(document))

    def test_a_measurement(self):
        lines = "".join(f"Aspirin lowered the risk of stroke in town number {n} of the trial [1]. " for n in range(30))
        document = self.home.add(
            "many.txt",
            (
                lines
                + "\n\nReferences\n\n1. Peto R. Aspirin and stroke: a trial. J Neurol 2018;5:1-9. doi:10.1000/good\n"
            ).encode(),
        )
        with self.assertRaises(ValueError):
            self.home.add("few.txt", TEXT.encode()).stop_measure() or self.home.add(
                "few.txt", b"Nothing cited here, not a word of it."
            ).measure()
        self.read(document)
        run = document.measure()
        self.assertEqual((len(run["checks"]), run["done"]), (CHECKS, 0))
        alone = []
        for n in range(CHECKS):
            check = document.measurement.result()["next"]
            i, key = next(
                (i, one["source"])
                for i in range(len(document.paper.phrases))
                for one in document.checks.of(i)
                if one["id"] == check
            )
            view = document.view(i, key)
            alone.append(bool(view.get("alone")))
            self.assertEqual(alone[-1], "places" not in view)
            self.assertEqual(view["link"], "https://doi.org/10.1000/good")
            document.answer(
                {
                    "phrase": i,
                    "source": key,
                    "answer": CONFIRMS if n else NOWHERE,
                    "spent": 90 if alone[-1] else 30,
                    "paused": 10,
                    "worked": 20,
                }
            )
            self.assertTrue(document.view(i, key)["places"])  # once it is answered they may be seen
        self.assertEqual(alone, [alone[0], not alone[0]] * (CHECKS // 2))  # the two kinds take turns
        run = document.measurement.result()
        self.assertEqual(
            (run["done"], run["next"], run["shown"]["seconds"], run["alone"]["seconds"], run["times"]),
            (20, "", 20.0, 80.0, 4.0),
        )
        self.assertEqual(run["shown"]["not_found"] + run["alone"]["not_found"], 1)

        def answer(check: str, said: str, **more) -> None:
            i, key = next(
                (i, one["source"])
                for i in range(len(document.paper.phrases))
                for one in document.checks.of(i)
                if one["id"] == check
            )
            self.assertFalse(document.view(i, key).get("alone"))
            document.answer({"phrase": i, "source": key, "answer": said, "spent": 900, "worked": 20, **more})

        answer(run["checks"][3], DENIES)  # an answer changed later is no part of the measurement
        self.assertEqual({k: v for k, v in document.measurement.result().items() if k in run}, run)
        run = document.second_look()  # the one that was not found, and two others of each half
        missed = run["checks"][0]
        self.assertEqual(
            (len(run["second"]), missed in run["second"], run["next"], run["done"], run["looked"]),
            (5, True, run["second"][0], 20, 0),
        )
        self.assertRaises(ValueError, document.second_look)
        # what was said before is not shown
        self.assertEqual([check for check in run["second"] if check in document.state()["answers"]], [])
        for check in run["second"]:
            self.assertEqual(document.measurement.result()["next"], check)
            answer(check, CONFIRMS)
        run = document.measurement.result()
        self.assertEqual(
            (
                run["next"],
                run["looked"],
                run["shown"]["again"] + run["alone"]["again"],
                run["shown"]["same"] + run["alone"]["same"],
            ),
            ("", 5, 5, 4),
        )
        # of the first answers
        self.assertEqual((run["shown"]["seconds"], run["alone"]["seconds"], run["times"]), (20.0, 80.0, 4.0))
        self.assertEqual(document.state()["answers"][missed], CONFIRMS)  # the last word
        document.undo()
        self.assertEqual(document.measurement.result()["next"], run["second"][-1])
        document.stop_measure()
        self.assertIsNone(document.measurement.result())

    def test_the_usual_seconds(self):
        """The geometric mean: one long search among ten moves it little, and an answer given at once does not break it."""
        document = self.home.add(
            "many.txt",
            (
                "".join(f"Aspirin lowered the risk of stroke in town {n} [1]. " for n in range(4))
                + "\n\nReferences\n\n1. Peto R. Aspirin and stroke: a trial. J Neurol 2018;5:1-9. doi:10.1000/good\n"
            ).encode(),
        )
        self.read(document)
        document.measure()
        for seconds in (10, 0, 1000, 40):
            check = document.measurement.result()["next"]
            i, key = next(
                (i, one["source"])
                for i in range(len(document.paper.phrases))
                for one in document.checks.of(i)
                if one["id"] == check
            )
            document.answer({"phrase": i, "source": key, "answer": CONFIRMS, "spent": seconds})
        run = document.measurement.result()
        # of 10 and 1000, of 0.1 and 40
        self.assertEqual(sorted([run["shown"]["seconds"], run["alone"]["seconds"]]), [2.0, 100.0])

    def test_the_counter(self):
        """The answers of the last ten minutes of work; an undone one does not count, its time does."""
        answers = Answers(home.folder() / "counted.jsonl")
        for n in range(8):
            answers.add(
                {
                    "id": str(n),
                    "document": "d",
                    "phrase_id": str(n),
                    "source_id": "s",
                    "answer": CONFIRMS,
                    "worked": 100.0,
                }
            )
        self.assertEqual(answers.pace(), {"answers": 6, "seconds": 600})
        answers.undo("d", 50.0)
        self.assertEqual(answers.pace(), {"answers": 5, "seconds": 600})
        answers.add(
            {"id": "again", "document": "d", "phrase_id": "6", "source_id": "s", "answer": DENIES, "worked": 0.0}
        )
        self.assertEqual(answers.pace(), {"answers": 5, "seconds": 600})  # another answer to the same check
        with open(answers.path, "a", encoding="utf-8") as out:
            out.write('{"cut off')
        self.assertEqual(len(Answers(answers.path).of("d")), 7)


class WindowTests(ReviewCase):
    def setUp(self):
        super().setUp()
        self.server = make_server(self.home)
        threading.Thread(target=self.server.serve_forever, args=(0.02,), daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.base = f"http://127.0.0.1:{self.server.server_address[1]}"
        self.cookie = f"{self.server.cookie}={self.server.key}"

    def ask(self, path: str, body=None, name: str = "", **headers) -> tuple[int, bytes, dict]:
        headers = {"Cookie": self.cookie, **headers}
        if name:
            headers = {"Content-Type": "application/octet-stream", "X-Name": name, **headers}
        elif body is not None:
            body, headers = json.dumps(body).encode(), {"Content-Type": "application/json", **headers}
        request = urllib.request.Request(self.base + path, data=body, headers=headers)
        try:
            with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(request, timeout=20) as answer:
                return answer.status, answer.read(), dict(answer.headers)
        except urllib.error.HTTPError as error:
            return error.code, error.read(), dict(error.headers)

    def door(self, path: str = "/", cookie: str = "") -> tuple[int, str]:
        """What a browser gets that opens the window: the status, and the cookie with the key, or none."""
        with socket.create_connection(self.server.server_address) as line:
            line.sendall(
                f"GET {path} HTTP/1.0\r\nHost: 127.0.0.1:{self.server.server_address[1]}\r\nCookie: {cookie}\r\n\r\n".encode()
            )
            head = b"".join(iter(lambda: line.recv(65536), b"")).split(b"\r\n\r\n")[0].decode()
        return int(head.split()[1]), dict(one.split(": ", 1) for one in head.split("\r\n")[1:]).get(
            "Set-Cookie", ""
        ).removesuffix("; Path=/; Max-Age=2592000; HttpOnly; SameSite=Strict")

    def test_the_whole_way_through_the_server(self):
        status, body, headers = self.ask("/")
        self.assertEqual(
            (status, headers["Cache-Control"], "default-src 'none'" in headers["Content-Security-Policy"]),
            (200, "no-store", True),
        )
        self.assertIn(b"SaysWhere", body)
        state = json.loads(self.ask("/api/state")[1])
        self.assertEqual((state["email"], state["key"], state["documents"]), ("tests@example.org", "", []))
        key = json.loads(self.ask("/api/documents", manuscript(), name="my%20paper.pdf")[1])["id"]
        document, at = self.home.document(key), f"/api/documents/{key}"
        self.read(document)
        self.assertEqual(json.loads(self.ask(at)[1])["name"], "my paper.pdf")
        self.assertEqual(self.ask(at + "/pages/0?width=400")[1][:8], b"\x89PNG\r\n\x1a\n")
        i, one = self.check(document, "Aspirin lowers the risk")
        _, left, top, right, bottom = json.loads(self.ask(at)[1])["phrases"][str(i)]["at"][0]
        self.assertEqual(
            json.loads(self.ask(f"{at}/phrase?page=0&x={(left + right) / 2}&y={(top + bottom) / 2}")[1])["phrase"], i
        )
        self.assertEqual(json.loads(self.ask(f"{at}/phrase?page=0&x=0.99&y=0.99")[1]), {})
        view = json.loads(self.ask(f"{at}/view?phrase={i}&source={one['source']}")[1])
        self.assertEqual(view["outcome"], "read")
        said = {"phrase": i, "source": one["source"], "answer": CONFIRMS, "place": 1}
        self.assertIn(
            "read anew", json.loads(self.ask(at + "/answer", {**said, "sha256": "of another text"})[1])["error"]
        )
        said = json.loads(self.ask(at + "/answer", {**said, "sha256": view["sha256"]})[1])
        self.assertEqual(said["answers"], {one["id"]: CONFIRMS})
        self.assertEqual(json.loads(self.ask(at + "/undo", {})[1])["back"], {"phrase": i, "source": one["source"]})
        self.assertIsNone(json.loads(self.ask(at + "/undo", {})[1])["back"])
        self.ask(
            f"{at}/file?phrase={i}&source={one['source']}&cite={one['cite']}",
            b"A text of plain words, long enough.",
            name="a.txt",
        )
        status, body, headers = self.ask(f"{at}/files/{one['source']}/a.txt")
        self.assertEqual(
            (status, body, headers["Content-Type"]),
            (200, b"A text of plain words, long enough.", "text/plain; charset=utf-8"),
        )
        saved = (
            b"<!DOCTYPE html><html><body><script>alert(1)</script><p>Aspirin lowers the risk of stroke, says this "
            b"page.</p></body></html>"
        )
        self.ask(f"{at}/file?phrase={i}&source={one['source']}&cite={one['cite']}", saved, name="saved.html")
        place = json.loads(self.ask(f"{at}/view?phrase={i}&source={one['source']}")[1])["places"][0]
        self.assertEqual(
            (place["text"], place["opens"].split("#")[0]),
            ("Aspirin lowers the risk of stroke, says this page.", f"{at}/files/{one['source']}/saved.html"),
        )
        with urllib.request.urlopen(
            urllib.request.Request(self.base + place["opens"].split("#")[0], headers={"Cookie": self.cookie}),
            timeout=20,
        ) as answer:
            self.assertEqual((answer.read(), answer.headers["Content-Type"]), (saved, "text/html"))
            # no program in it runs
            self.assertTrue(
                any(
                    rule.startswith("sandbox; default-src 'none'")
                    for rule in answer.headers.get_all("Content-Security-Policy")
                )
            )
        self.assertIn(b"Citations of my paper.pdf", self.ask(at + "/report")[1])
        for path, body, status in (
            ("/api/documents/0123456789abcdef", None, 404),
            (at + "/nothing", None, 404),
            (at + "/view?phrase=999&source=x", None, 400),
            (at + "/pages/99", None, 400),
            (at + "/answer", {"phrase": i, "source": one["source"], "answer": "maybe"}, 400),
            (at + "/choose", {"phrase": i, "said": ""}, 400),
            ("/api/settings", {"email": "nobody"}, 400),
            ("/api/settings", {"email": "и@b.cd"}, 400),
        ):
            self.assertEqual(self.ask(path, body)[0], status, path)
        self.assertEqual(self.ask("/api/documents", b"\x00\x01\x02 no text", name="a.bin")[0], 400)
        self.assertEqual(self.ask(at + "/remove", {"sure": True})[0], 200)
        self.assertEqual(self.ask(at)[0], 404)

    def test_the_command(self):
        """It says where the window is; started again, it finds the one that is open."""
        with socket.socket() as free:
            free.bind(("127.0.0.1", 0))
            port = str(free.getsockname()[1])
        start = [sys.executable, "-B", "-m", "sayswhere", "--no-browser", "--port", port]
        with subprocess.Popen(start, stdout=subprocess.PIPE, text=True, cwd=Path(__file__).parent.parent) as first:
            try:
                address = first.stdout.readline().strip().removesuffix(" (Quit in the window stops it, or Ctrl+C here)")
                self.assertRegex(address, rf"^SaysWhere is at http://127\.0\.0\.1:{port}/\?key=[\w-]{{43}}$")
                again = subprocess.run(
                    start, stdout=subprocess.PIPE, text=True, timeout=30, cwd=Path(__file__).parent.parent
                )
                self.assertEqual((again.returncode, again.stdout.strip()), (0, address + " (open already)"))
                self.assertEqual((home.folder() / "window.json").stat().st_mode & 0o77 if os.name != "nt" else 0, 0)
                key = address.split("?key=")[1]
                quit_ = urllib.request.Request(
                    f"http://127.0.0.1:{port}/api/quit",
                    b"{}",
                    {"Content-Type": "application/json", "Cookie": f"sayswhere-{port}={key}"},
                )
                with urllib.request.urlopen(quit_, timeout=10) as answer:
                    self.assertEqual(answer.read(), b"{}")
                self.assertEqual((first.wait(timeout=20), (home.folder() / "window.json").exists()), (0, False))
            finally:
                first.terminate()

    def test_nobody_needs_it(self):
        """A SaysWhere without a terminal stops soon after its page was closed, or when no page asks for long; not while
        one does. One that is locked asks as well, and does not count."""

        def post(server, said, key=""):
            with contextlib.suppress(OSError):  # it is refused, or nobody is there any more
                urllib.request.urlopen(
                    urllib.request.Request(
                        f"http://127.0.0.1:{server.server_address[1]}/api/here",
                        said,
                        {"Content-Type": "application/json", "Cookie": f"{server.cookie}={key or server.key}"},
                    ),
                    timeout=2,
                ).close()

        for said, stops in ((b'{"closed": true}', True), (b"{}", False)):
            server = make_server(self.home)
            running = threading.Thread(target=server.serve_forever, args=(0.02,), daemon=True)
            running.start()
            resting = threading.Thread(target=server.rest, args=(0.05, 0.2, 60.0), daemon=True)
            resting.start()
            post(server, said)
            for _ in range(30):
                running.join(0.05)
                if stops and running.is_alive():
                    post(server, b"{}", "of an earlier start")
            self.assertEqual(running.is_alive(), not stops)
            if not stops:
                post(server, b'{"closed": true}')
                post(server, b"{}")  # another page is open
                running.join(1.0)
                self.assertTrue(running.is_alive())
                server.shutdown()
            server.server_close()

    def test_many_requests_at_once(self):
        """They wait for their turn while the server is busy: what has no room in its queue is refused, on Windows at
        once."""
        server, waiting = make_server(self.home), []  # it does not take anybody in
        try:
            for _ in range(41):
                waiting.append(socket.create_connection(server.server_address, timeout=0.5))
        except OSError:
            pass
        for one in waiting:
            one.close()
        server.server_close()
        self.assertEqual(len(waiting), 41)

    def test_nobody_else_may_ask(self):
        """Another site in the same browser, or a name that was pointed at this computer, gets nothing."""
        port = self.base.rsplit(":", 1)[1]
        for headers in (
            {"Host": f"evil.example:{port}"},
            {"Origin": "https://evil.example"},
            {"Sec-Fetch-Site": "cross-site"},
            {"Sec-Fetch-Site": "same-site"},
        ):
            for path, body in (("/api/state", None), ("/api/settings", {"email": "a@b.cd"})):
                self.assertEqual(self.ask(path, body, **headers)[0], 403, headers)
            self.assertEqual(self.ask("/logo.png", **headers)[0], 403, headers)
        self.assertEqual(self.ask("/", **{"Sec-Fetch-Site": "cross-site"})[0], 200)  # a link to the window opens it
        self.assertEqual(self.ask("/api/settings", {"email": "a@b.cd"}, **{"Content-Type": "text/plain"})[0], 415)
        self.assertEqual(self.server.server_address[0], "127.0.0.1")

    def test_the_start_does_not_wait_for_the_network(self):
        """Python's own server asks it for the name of this computer; a Mac took 35 seconds to say that there is none."""
        with (
            mock.patch("socket.getfqdn", side_effect=AssertionError("the network was asked")),
            make_server(self.home) as server,
        ):
            self.assertEqual(server.server_address[0], "127.0.0.1")

    def test_a_refusal_arrives(self):
        """Also when a large file is on its way, which nobody reads: the page says why, and not that SaysWhere does not
        run."""
        large = b"x" * 30_000_000
        self.assertEqual(self.ask("/api/documents", large, name="a.txt", Cookie="")[0], 401)
        with mock.patch.object(window, "MOST", 1000):
            status, body, _ = self.ask("/api/documents", large, name="a.txt")
        self.assertEqual((status, json.loads(body)["error"]), (413, "a file of 1 to 1,000 bytes, please"))

    def test_a_browser_that_does_not_wait(self):
        """A page that is closed says so, and its connection ends before the answer is there. That is no fault, and the
        console says nothing of it; of a fault of the program it does."""
        for fault in (None, RuntimeError("a fault of the program")):
            asked, gone, ended = threading.Event(), threading.Event(), threading.Event()

            def listed():
                asked.set()
                gone.wait(10)
                if fault:
                    raise fault
                return []

            def end(request):
                type(self.server).shutdown_request(self.server, request)
                ended.set()

            with (
                mock.patch.object(self.home, "listed", listed),
                mock.patch.object(self.server, "shutdown_request", end),
                mock.patch("sys.stderr", io.StringIO()) as said,
            ):
                with socket.create_connection(self.server.server_address) as line:
                    # nothing more is wanted of it
                    line.setsockopt(
                        socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("hh" if os.name == "nt" else "ii", 1, 0)
                    )
                    line.sendall(
                        f"GET /api/state HTTP/1.1\r\nHost: 127.0.0.1:{self.server.server_address[1]}\r\nCookie: {self.cookie}\r\n\r\n".encode()
                    )
                    self.assertTrue(asked.wait(10))
                gone.set()
                self.assertTrue(ended.wait(10))
            self.assertEqual(
                said.getvalue().splitlines()[-2:-1],
                ["RuntimeError: a fault of the program"] if fault else [],
                said.getvalue(),
            )

    def test_a_page_of_an_earlier_start(self):
        """SaysWhere was started anew, a newer one maybe, which reads the manuscript otherwise: the phrase that a page
        from before calls its twelfth may be another now. The page is told so, and nothing that it says is written down.
        """
        document = self.home.add("a.txt", TEXT.encode())
        self.read(document)
        i, one = self.check(document, "Aspirin lowers the risk")
        start = re.search(r'START = "([^"]*)"', self.ask("/")[1].decode())[1]
        said = {
            "phrase": i,
            "source": one["source"],
            "answer": CONFIRMS,
            "sha256": document.view(i, one["source"])["sha256"],
            "place": 0,
        }
        for path, body in (
            ("/api/state", None),
            ("/api/here", {}),
            (f"/api/documents/{document.id}/state", None),
            (f"/api/documents/{document.id}/answer", said),
        ):
            status, answer, _ = self.ask(path, body, **{"X-Start": "an earlier one"})
            self.assertEqual(
                (status, json.loads(answer)),
                (409, {"error": "SaysWhere was started anew: load this page once more"}),
                path,
            )
            self.assertEqual(document.answers_that_stand(), {}, path)
            self.assertEqual(self.ask(path, body, **{"X-Start": start})[0], 200, path)
        self.assertEqual(len(document.answers_that_stand()), 1)
        with make_server(self.home) as other:
            self.assertNotEqual(other.start, self.server.start)

    def test_the_key(self):
        """Nobody on this computer gets an answer without the key of this start, not even its settings. The key opens
        the window and goes into a cookie; the ticket that the browser's address holds does so once."""
        key = self.home.add("a.txt", TEXT.encode()).id
        for cookie in (
            "",
            "sayswhere=x",
            f"{self.server.cookie}=",
            f"{self.server.cookie}={self.server.key[:-1]}",
            f"sayswhere-1={self.server.key}",
            f"{self.server.cookie}=é",
        ):
            for path, body, name in (
                ("/api/state", None, ""),
                (f"/api/documents/{key}", None, ""),
                (f"/api/documents/{key}/report", None, ""),
                ("/api/settings", {"email": "a@b.cd"}, ""),
                ("/api/ticket", {}, ""),
                ("/api/documents", b"A text of plain words.", "a.txt"),
            ):
                self.assertEqual(self.ask(path, body, name=name, Cookie=cookie)[0], 401, (cookie, path))
        # the page itself holds nothing
        self.assertEqual(
            (self.ask("/", Cookie="")[0], len(self.home.listed()), home.settings()["email"]),
            (200, 1, "tests@example.org"),
        )
        self.assertEqual(self.ask("/logo.png", Cookie="")[1][:4], b"\x89PNG")
        ticket = json.loads(self.ask("/api/ticket", {})[1])["ticket"]
        with mock.patch.object(window, "own", return_value=False):  # the system does not say whose program it is
            for given, status in (
                (self.server.key, 303),
                (ticket, 303),
                (ticket, 200),
                ("wrong", 200),
                ("", 200),
                (self.server.key, 303),
            ):
                self.assertEqual(self.door(f"/?key={given}"), (status, self.cookie if status == 303 else ""), given)
        with make_server(self.home) as other:
            self.assertNotEqual(other.key, self.server.key)

    def test_the_persons_own_browser(self):
        """It needs no key, whichever browser it is and however SaysWhere was started: the system says whose program is
        asking, and the door has the key for it. Nothing else of the window is answered without the key."""
        with socket.create_connection(self.server.server_address) as line:
            ports = line.getsockname()[1], self.server.server_address[1]
            self.assertEqual(callers.own(*ports), sys.platform == "win32" or os.getuid() != 0)
            self.assertFalse(callers.own(1, ports[1]))
            self.assertFalse(callers.own(ports[0], 1))
        for own in (True, False):
            with mock.patch.object(window, "own", return_value=own) as asked:
                self.assertEqual(self.door(), (200, self.cookie if own else ""))
                self.assertEqual(self.door("/?key=of-an-earlier-start"), (303, self.cookie) if own else (200, ""))
                self.assertEqual(self.ask("/api/state", Cookie="")[0], 401)
                asked.reset_mock()
                self.assertEqual(self.door("/", self.cookie), (200, ""))
                self.assertFalse(asked.called)  # who brings the key is not looked up

    def test_a_connection_with_the_same_ports(self):
        """The person's browser may have the two numbers in a connection to a server elsewhere, and somebody else, who
        sees that, may call at the window from the same port: it is the connection within this computer that counts."""
        here, elsewhere = (
            f"{int.from_bytes(socket.inet_aton(address), sys.byteorder):08X}" for address in ("127.0.0.1", "10.1.2.3")
        )
        line = (
            "   {}: {}:D431 {}:20E9 01 00000000:00000000 00:00000000 00000000  {}        0 12345 1 0000000000000000 "
            "20 4 30 10 -1"
        ).format
        for table, person in (
            ([line(0, elsewhere, elsewhere, 1000), line(1, here, here, 1001)], 1001),
            ([line(0, here, elsewhere, 1000)], None),
            ([line(0, "0" * 16 + "FFFF0000" + here, "0" * 16 + "FFFF0000" + here, 1002)], 1002),
        ):
            with mock.patch.object(
                Path, "read_text", return_value="\n".join(["  sl  local_address rem_address   st", *table]) + "\n"
            ):
                self.assertEqual(callers.whose(0xD431, 0x20E9), person)

    @unittest.skipUnless(sys.platform == "linux", "only Linux tells whose the others are")
    def test_another_person_of_this_computer(self):
        """With the right key as well: the system says that the program is not this person's."""
        self.assertEqual(self.ask("/api/state")[0], 200)
        with socket.create_connection(self.server.server_address) as line:
            self.assertEqual(window.whose(line.getsockname()[1], self.server.server_address[1]), os.getuid())
            self.assertIsNone(window.whose(1, self.server.server_address[1]))
        for person, me, status in (
            (4321, 1234, 401),
            (1234, 1234, 200),
            (0, 1234, 200),
            (4321, 0, 200),
            (0, 0, 200),
            (None, 1234, 200),
        ):
            with (
                mock.patch.object(window, "whose", return_value=person),
                mock.patch.object(callers, "whose", return_value=person),
                mock.patch.object(os, "getuid", return_value=me),
            ):
                self.assertEqual(self.ask("/api/state")[0], status, (person, me))
                self.assertEqual(self.door(), (200, self.cookie if (person, me) == (1234, 1234) else ""), (person, me))
                with mock.patch.object(self.server, "opens", return_value=True) as asked:
                    self.ask("/?key=" + self.server.key)
                    self.assertEqual(asked.called, status == 200)

    def test_the_key_of_openalex(self):
        """It is kept as the e-mail is, and the window shows that it is there and which one, but not the whole: windows
        get photographed. What is shown can be saved again and changes nothing; an empty field does without a key."""

        def shown():
            return json.loads(self.ask("/api/state")[1])["key"]

        def kept():
            return home.settings()["openalex_key"]

        self.assertEqual(shown(), "")
        self.assertEqual(self.ask("/api/settings", {"email": "a@b.cd", "key": "qX7-made.up_key9Zk4"})[0], 200)
        self.assertEqual((shown(), kept()), ("\u2022" * 8 + "9Zk4", "qX7-made.up_key9Zk4"))
        self.assertEqual(self.ask("/api/settings", {"email": "other@b.cd", "key": shown()})[0], 200)
        self.assertEqual((home.settings()["email"], kept()), ("other@b.cd", "qX7-made.up_key9Zk4"))
        self.assertEqual(self.ask("/api/settings", {"email": "a@b.cd", "key": shown() + "x"})[0], 400)
        self.assertEqual(kept(), "qX7-made.up_key9Zk4")
        self.ask("/api/settings", {"email": "a@b.cd", "key": "short"})
        self.assertEqual((shown(), kept()), ("\u2022" * 8, "short"))
        self.ask("/api/settings", {"email": "a@b.cd", "key": ""})
        self.assertEqual((shown(), kept()), ("", ""))

    def test_nothing_is_asked_for_before_an_e_mail_is_given(self):
        (home.folder() / "settings.json").unlink()
        fresh = self.begun()
        document = fresh.add("manuscript.txt", TEXT.encode())
        i, one = self.check(document, "Aspirin lowers the risk")
        self.assertEqual(
            (fresh.reader, document.view(i, one["source"])["state"], self.services.hits), (None, "none", [])
        )
        fresh.set("someone@example.org", "key-1")
        self.read(document)
        self.assertEqual(document.view(i, one["source"])["outcome"], "read")
        self.assertEqual(Path(home.folder() / "settings.json").stat().st_mode & 0o77 if os.name != "nt" else 0, 0)


if __name__ == "__main__":
    unittest.main()
