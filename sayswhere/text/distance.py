# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""How far one word or text is from another."""

from __future__ import annotations

import difflib


def likeness(one: str, other: str) -> float:
    """From 0, nothing in common, to 1, the same."""
    return difflib.SequenceMatcher(None, one, other, autojunk=False).ratio()


def apart(one: str, other: str) -> int:
    """How many letters have to be changed, added or left out to make one text of another (Levenshtein), counted as
    Myers does (1999): a column of the table is two numbers, whose bits say where the count goes up and where it goes
    down."""
    places: dict[str, int] = {}
    for n, letter in enumerate(one):
        places[letter] = places.get(letter, 0) | 1 << n
    every, last = (1 << len(one)) - 1, 1 << len(one) >> 1
    up, down, count = every, 0, len(one)
    for letter in other if one else ():
        same = places.get(letter, 0) | down
        level = ((same & up) + up ^ up) | same
        right, left = down | ~(level | up) & every, up & level
        count += bool(right & last) - bool(left & last)
        right, left = (right << 1 | 1) & every, left << 1 & every
        up, down = left | ~(same | right) & every, right & same
    return count if one else len(other)


def is_turned(one: str, other: str) -> bool:
    """Whether two letters that stand side by side have changed places: "thye"."""
    unlike = [n for n, (a, b) in enumerate(zip(one, other)) if a != b]
    return (
        len(one) == len(other)
        and len(unlike) == 2
        and unlike[1] == unlike[0] + 1
        and one[unlike[0]] == other[unlike[1]]
        and one[unlike[1]] == other[unlike[0]]
    )
