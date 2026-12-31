# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""What the person is told of a reference."""

import unittest

from sayswhere.references.comparing.comparison import compare
from sayswhere.references.telling.doubts import slips, unfound, wrong_with

BOATS = {
    "title": "Paper boats that cross a lake by themselves",
    "people": ["Lindqvist, Mira", "Brandt, Yuki", "Fernsby, Otto", "Quist, Pilar", "Ostrom, Ravi"],
    "year": 2021,
}
PEOPLE, SAID = "Lindqvist M, Brandt Y, Fernsby O, Quist P, Ostrom R.", "Paper boats that cross a lake by themselves."
ASKED = "not at Crossref, arXiv, Europe PMC or Open Library"


class ToldCase(unittest.TestCase):
    def told(self, entry: str, **more) -> tuple[list[str], list[str], str]:
        """Of a reference and what is known of it: what is wrong, what is a little otherwise, what is to be looked up by
        hand."""
        return wrong_with(more, entry), slips(more, entry), unfound(more, entry)

    def found(self, entry: str, work: dict = BOATS) -> tuple:
        return self.told(
            entry, outcome="read", found=True, title=work["title"], people=work["people"], differs=compare(work, entry)
        )

    def closest(self, entry: str, work: dict = BOATS, take: str = "arXiv:2101.00077") -> tuple:
        one = {
            "at": "arXiv" if take else "OpenAlex",
            "title": work["title"],
            "people": work["people"][:3],
            "more": max(0, len(work["people"]) - 3),
            "year": work["year"],
            "kind": work.get("kind", ""),
            "take": take,
            "differs": compare(work, entry),
        }
        return self.told(entry, outcome="not-found", found=False, why=ASKED, near=one)
