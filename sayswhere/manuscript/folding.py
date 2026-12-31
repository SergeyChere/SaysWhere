# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""A list of references in a text whose lines are broken at some width, as in an e-mail."""

from __future__ import annotations

import re

from ..files import End, belongs, has_names
from .entries import SKIPPED, Lines, number_of, says_when_or_where

WIDEST = 120  # characters: longer lines are paragraphs
OFFICE = re.compile(r"[^\W\d_a-z][^().]{3,120}\. \((?:19|20)\d\d[a-z]?\)\.")  # "Office of the Lakes. (2020)."
FEWEST, SHARE = 3, 1 / 3  # lines that run up to the width, and their share of those with another one below


def unfolded(lines: Lines) -> Lines:
    """The lines as paragraphs, each with the place where it begins. Those that are paragraphs stay as they are."""
    width = _width([line for _, line in lines])
    if not width:
        return lines
    out: Lines = []
    before, number = "", 0
    for start, line in lines:
        begins = number < number_of(line) <= number + SKIPPED
        if out and before.strip() and line.strip() and not begins and _is_more(out[-1][1], before, line, width, number):
            out[-1] = (out[-1][0], f"{out[-1][1]} {line}")  # as long as it was with the end of the line
        else:
            out.append((start, line))
        before, number = line, number_of(line) if begins else number
    return out


def _width(lines: list[str]) -> int:
    """At how many characters the lines are broken; 0 if they are not. A line of one long word does not tell."""
    pairs = [(line, below) for line, below in zip(lines, lines[1:]) if line.strip() and below.strip()]
    width = max((len(line) for line in lines if " " in line.strip()), default=0)
    full = sum(_is_full(line, below, width) for line, below in pairs)
    return width if width <= WIDEST and full >= max(FEWEST, SHARE * len(pairs)) else 0


def _is_full(line: str, below: str, width: int) -> bool:
    """Whether the next word had no room on a line."""
    return len(line) + 1 + len(below.split()[0]) > width


def _is_more(said: str, before: str, line: str, width: int, number: int) -> bool:
    """Whether a line goes on with a paragraph, of which the line `before` is the last."""
    if line[:1].isspace() and not said[:1].isspace():
        return True
    if not _is_full(before, line, width):
        return False
    begins = not number and bool(has_names(line) or OFFICE.match(line))  # as an entry does, where none has a number
    if begins and says_when_or_where(line) and said[-1] in ".)]":
        return False
    return belongs(said, line.strip(), End.LIKELY if begins else End.MAYBE)
