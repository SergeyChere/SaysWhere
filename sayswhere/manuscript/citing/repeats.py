# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Notes that name a source of an earlier note again: "Smith, op. cit., p. 5", "Smith, Aspirin, 15"."""

from __future__ import annotations

import re

from ...text import plainly
from ..entry import Entry
from ..patterns import DASH, PLACE, UP, YEAR
from .marks import Item

NAME = re.compile(
    r"\s*(?:see\s+|см\.\s+)?((?:["
    + UP
    + r"]\.\s?){0,3}(?:(?:van|von|de|der|den|di|la)\s+){0,3}["
    + UP
    + r"][\w'\u2019-]+)\s*[,.(]"
)
PAGE = re.compile(PLACE + r"|,\s*(?P<plain>\d{1,4}(?:" + DASH + r"\d{1,4})?)\s*\.?\s*$", re.I)
LONGEST = 150  # characters of such a note
NO_TITLE = {"cit.", "supra", "note"}


def _long_words(text: str) -> set[str]:
    return {plainly(word) for word in re.findall(r"[^\W\d_]{4,}", text)}


def shortened(note: str, before: dict[int, str]) -> list[Item]:
    """`before`: the sources of the earlier notes, the number of each and its words."""
    first = NAME.match(note)
    if not first or len(note) > LONGEST or YEAR.search(note):
        return []
    fit = [n for n, text in before.items() if Entry(text).begins_with(first[1])]
    if not fit:
        return []
    words = _long_words(note[first.end() :]) - NO_TITLE
    named = [n for n in fit if words and words <= _long_words(before[n])]
    place = PAGE.search(note[first.end() - 1 :])
    return [{"found": named or fit, "page": (place["page"] or place["plain"] or "") if place else ""}]
