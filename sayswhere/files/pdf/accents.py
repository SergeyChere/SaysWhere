# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Accents that a file sets beside their letters, put on them."""

from __future__ import annotations

import unicodedata
from typing import NamedTuple

from ..reading import NOWHERE

ACCENTS = {
    "\u00a8": "\u0308",
    "\u00b4": "\u0301",
    "`": "\u0300",
    "\u02c6": "\u0302",
    "^": "\u0302",
    "\u02dc": "\u0303",
    "~": "\u0303",
    "\u00b8": "\u0327",
    "\u02c7": "\u030c",
    "\u02d8": "\u0306",
    "\u02da": "\u030a",
    "\u00af": "\u0304",
    "\u02d9": "\u0307",
    "\u02dd": "\u030b",
    "\u02db": "\u0328",
    # some files write an accent as the one that belongs to a letter, and set it beside it none the less
    **{chr(n): chr(n) for n in (*range(0x300, 0x30D), 0x327, 0x328)},
}


class Char(NamedTuple):
    """A character on a page; its place is its number in `Reading.places`."""

    text: str
    size: float
    base: float
    left: float
    right: float
    place: int


def accented(line: list[Char | None]) -> list[Char | None]:
    """The line with an accent that the file sets beside its letter put on it: LaTeX's older fonts have no letter with
    an accent, and "Muller" with its two dots comes as the dots and the u under them, near one another or not."""
    out = list(line)
    for k, mark in enumerate(line):
        if mark is not None and mark.text in ACCENTS and (n := _letter_of(mark, k, out)) is not None:
            whole = unicodedata.normalize("NFC", ("i" if out[n].text == "ı" else out[n].text) + ACCENTS[mark.text])
            if len(whole) == 1:
                out[n], out[k] = out[n]._replace(text=whole), mark._replace(text="")
                _close_up(out, k)
    return [c for c in out if c is None or c.text]


def _letter_of(mark: Char, k: int, line: list[Char | None]) -> int | None:
    """The letter that stands nearest under an accent; an i without its dot waits for the one that stands before it."""

    def is_under(n: int, c: Char | None) -> bool:
        if c is None or len(c.text) != 1 or not c.text.isalpha() or c.text in ACCENTS:
            return False
        waits = c.text == "ı" and n == k + 1 and c.left - mark.right < 0.3 * c.size
        return c.left < mark.right and mark.left < c.right or waits

    middle = (mark.left + mark.right) / 2
    under = [n for n, c in enumerate(line) if is_under(n, c)]
    return min(under, key=lambda n: abs((line[n].left + line[n].right) / 2 - middle), default=None)


def _close_up(line: list[Char | None], k: int) -> None:
    """Takes out the spaces that PDFium sets around an accent which it finds out of its place."""
    for side in (k - 1, k + 1):
        c = line[side] if 0 <= side < len(line) else None
        if c is not None and c.place == NOWHERE and not c.text.strip():
            line[side] = c._replace(text="")
