# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""How far a manuscript can be checked."""

from sayswhere.review.report import report
from tests.support.cases import TEXT, ReviewCase

ONE_BY_ONE = "Nobody has read this book [5]. Nobody has seen that one [9]. Winter was withdrawn and never came [2, 5]."


class ReachTests(ReviewCase):
    def beginnings(self, document) -> dict[str, list[str]]:
        """The first two words of the phrases of each kind."""
        found = document.state()["reach"]
        return {
            kind: [" ".join(document.paper.wording(i)["text"].split()[:2]) for i in numbers]
            for kind, numbers in found.items()
            if numbers
        }

    def test_what_can_be_read_for_each_phrase(self):
        """The best of its sources counts. What rests on a work that was withdrawn, and on one that nobody has, rests on
        nothing sure."""
        text = TEXT.replace("People who walk", f"{ONE_BY_ONE} People who walk")
        document = self.home.add("aspirin.txt", text.encode())
        self.read(document)
        self.assertEqual(
            self.beginnings(document),
            {
                "whole": ["Aspirin lowers", "The trial"],
                "nothing": [
                    *("It was", "Barley grows", "A closed", "Nobody has", "A made-up", "Nobody has", "Winter was"),
                ],
                "untied": ["Nobody has"],
                "wrong": ["A made-up", "Winter was"],
                "unfound": ["Nobody has"],
            },
        )
        said = report(document)
        self.assertIn("10 phrases cite something. SaysWhere read a source whole for 2 of them, an abstract or a", said)
        self.assertIn("<h2>Phrases that rest on nothing but a reference with something wrong: 2</h2>", said)
        self.assertIn("<li>Winter was withdrawn and never came [2, 5].</li>", said)
        self.assertIn("<h2>Phrases that rest on nothing but works that were not found: 1</h2>", said)

    def test_while_it_is_read_and_with_a_file(self):
        self.services.failing["/crossref"] = [500] * 99
        document = self.home.add(
            "short.txt", b"The rook runs far [1].\n\nReferences\n\n1. Mole K. Pieces. Farm Press; 2013.\n"
        )
        self.assertEqual({*self.beginnings(document)}, {"coming"})
        i, one = self.check(document, "The rook")
        document.give(i, one["source"], one["cite"], "pieces.txt", b"Pieces\n\nThe rook runs far and wide on a farm.")
        self.assertEqual(self.beginnings(document), {"whole": ["The rook"]})

    def test_a_manuscript_that_cites_nothing(self):
        document = self.home.add("nothing.txt", b"The rook runs far. The king is old.")
        self.assertEqual(self.beginnings(document), {})
        self.assertNotIn("cite something", report(document))
