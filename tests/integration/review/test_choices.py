# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""What the person says of an entry or of a citation: which work is meant, and which entry."""

import unittest

from sayswhere.review.answers import NOWHERE
from sayswhere.review.report import report
from sayswhere.sources.cutting import cut
from tests.support.cases import TEXT, ReviewCase, manuscript
from tests.support.files import column, make_pdf


class ChoiceTests(ReviewCase):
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
        """The window says that it was not tied, and where its author is named; "not cited" is said of the others
        alone."""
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


if __name__ == "__main__":
    unittest.main()
