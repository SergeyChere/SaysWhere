# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""A reference beside the record of its work."""

import unittest

from sayswhere.references.comparing.comparison import compare

BOATS = {
    "title": "Paper boats that cross a lake by themselves",
    "people": ["Lindqvist, Mira", "Brandt, Yuki T.", "de la Quist, Pilar", "Müller, Otto", "Ostrom, Xiao-Ming"],
    "year": 2021,
}
SAID = "Paper boats that cross a lake by themselves"


class CompareCase(unittest.TestCase):
    def told(self, people: str, title: str = SAID, more: str = "J Ponds 2021;3:4-9.", work: dict = BOATS) -> dict:
        return compare(work, f"{people} {title}. {more}")
