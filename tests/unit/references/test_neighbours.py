# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""A reference that no service has, on the lists of those that are cited beside it."""

import unittest

from sayswhere.references import Neighbour, unfound, with_neighbours, wrong_with

BOOK = "Lindqvist M. Boats of the north and their makers. 2nd ed. Oslo: Lake Press; 1968."
PAPER = "Lindqvist M, Brandt Y. Glass boats sink in the first night of winter. J Ponds 2016;3:4-9."
NOWHERE = {"outcome": "not-found", "found": False, "why": "not at Crossref, arXiv, Europe PMC or Open Library"}
OLDER = "Quist P. What the ducks have seen. J Ponds 2019;4:1-9."
NEWER = "Zoega A. What the ducks see now. J Ponds 2025;25:1-9."


def beside(entry: str, *lists: tuple[str, str, str]) -> dict:
    """What is known of a reference beside others, each of which has one reference on its list."""
    return with_neighbours(NOWHERE, entry, [Neighbour(called, one, [said]) for called, one, said in lists])


class NeighboursTests(unittest.TestCase):
    def test_a_book_that_others_cite_as_well(self):
        """In their own words. That is told as a clue for the person who looks it up."""
        said = "M. Lindqvist (1961) Boats of the North, and their Makers. Lake Press, Oslo"
        item = beside(BOOK, ("[3]", OLDER, said), ("[4]", OLDER, "Holm O. Bread. 1950"), ("[5]", NEWER, said))
        self.assertEqual(item["beside"], {"by": ["[3]", "[5]"], "said": said, "since": 2019})
        told = f"[3], [5] cite it as well: \u201c{said}\u201d"
        self.assertEqual(unfound(item, BOOK), f"Not found {NOWHERE['why'][4:]}: check it by hand. {told}")

    def test_another_work_is_none(self):
        """Of the same people, or with the same title by somebody else, or another part of it."""
        for said in (
            "Lindqvist M. Boats of the south. Oslo; 1970",
            "Brandt Y. Boats of the north and their makers. Oslo; 1968",
        ):
            self.assertIs(beside(BOOK, ("[3]", OLDER, said)), NOWHERE, said)
        part = "Lindqvist M. Boats of the north, part 2. Oslo; 1968."
        self.assertIs(beside(part, ("[3]", OLDER, "Lindqvist M. Boats of the north, part 1. Oslo; 1966")), NOWHERE)

    def test_what_was_cited_before_language_models(self):
        """A paper that nobody has is told as wrong, unless somebody has cited it when nothing could make it up."""
        said = "Lindqvist, Brandt. Glass boats sink in the first night of winter, 2016"
        self.assertTrue(wrong_with(NOWHERE, PAPER)[0].startswith("No work with this title was found"))
        self.assertEqual(wrong_with(beside(PAPER, ("[3]", OLDER, said)), PAPER), [])
        (told,) = wrong_with(beside(PAPER, ("[4]", NEWER, said)), PAPER)
        self.assertTrue(told.endswith(f". [4] cites it as well: \u201c{said}\u201d"), told)

    def test_a_work_that_was_found(self):
        found = {"outcome": "read", "found": True, "title": "Boats of the north and their makers"}
        self.assertIs(with_neighbours(found, BOOK, [Neighbour("[3]", OLDER, [BOOK])]), found)


if __name__ == "__main__":
    unittest.main()
