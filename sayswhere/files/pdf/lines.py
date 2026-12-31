# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The lines of a page, out of its characters."""

from __future__ import annotations

import re
from collections import Counter
from typing import NamedTuple

from ..reading import NOWHERE
from .accents import Char, accented
from .glyphs import Glyph, Glyphs
from .writing import written


class Line(NamedTuple):
    left: float
    right: float
    base: float  # the height on the page, 0 at its bottom, 1 at its top
    size: float
    text: str
    at: list
    apart: dict  # the numbers that stand apart at its ends: side -> (number, its edges, where the rest ends, the rest)


def apart(real: list[Char]) -> dict[str, tuple]:
    """The numbers that stand apart at the ends of a line on the page, wherever the file has them, as a margin's line
    numbers do: for "left" and "right", the number, its two edges, where the text beside it begins or ends, and its
    digits."""
    out = {}
    for side, line, space in (
        ("left", sorted(real, key=lambda c: c.left), 0.4),
        ("right", sorted(real, key=lambda c: -c.right), 0.6),
    ):
        # to the next character
        inward = (lambda a, b: b.left - a.right) if side == "left" else (lambda a, b: a.left - b.right)
        run = []
        for c in line:
            if c.text.isdecimal() and (not run or -0.3 * c.size < inward(run[-1], c) < 0.5 * c.size):
                run.append(c)
                continue
            if 0 < len(run) < 5 and inward(run[-1], c) > space * c.size:
                digits = run if side == "left" else run[::-1]
                number = int("".join(d.text for d in digits))
                out[side] = (number, digits[0].left, digits[-1].right, c.left if side == "left" else c.right, digits)
            break
    return out


def page_lines(textpage, raw, number: int, frame, height: float, places: list) -> list[Line]:
    """The lines of a PDF's page, in the file's order. The place of each character goes into `places`, in shares of the
    page as it is shown (`frame`), as high as its line."""
    lines = Lines(number, frame, height, places)
    for glyph in Glyphs(textpage, raw):
        lines.take(glyph)
    return lines.all()


class Lines:
    """Puts the characters of a page into lines."""

    def __init__(self, number: int, frame, height: float, places: list):
        self.number, self.frame, self.height, self.places = number, frame, height, places
        self.done: list[Line] = []
        self.line: list[Char | None] = []  # the characters so far; None is PDFium's break

    def take(self, glyph: Glyph) -> None:
        if glyph.size is None:
            if self.line:
                self.line.append(None if glyph.text in "\r\n" else Char(" ", 0.0, 0.0, 0.0, 0.0, NOWHERE))
            return
        if glyph.text.strip() and self._is_another_line(glyph):
            self._close()
        place = NOWHERE
        if glyph.text.strip():
            place = len(self.places)
            top, foot = glyph.base + 0.78 * glyph.size, glyph.base - 0.22 * glyph.size
            self.places.append((self.number, *self.frame(glyph.left, top, glyph.right, foot)))
        self.line.append(Char(*glyph, place))

    def all(self) -> list[Line]:
        self._close()
        return self.done

    def _is_another_line(self, glyph: Glyph) -> bool:
        """Whether a character is lower, higher, or back at the left; a small line may stand close under a large one."""
        first = next((c for c in self.line if c is not None and c.text.strip()), None)
        if first is None:
            return False
        off = abs(glyph.base - first.base)
        if off > 0.6 * max(glyph.size, first.size) or glyph.left < first.left - 3 * first.size:
            return True
        last = next(c for c in reversed(self.line) if c is not None and c.text.strip())
        back = glyph.left < first.left + glyph.size and last.left > first.left + 5 * glyph.size
        return off > 0.3 * first.size and back

    def _close(self) -> None:
        whole = accented(self.line)
        self.line = []
        real = [c for c in whole if c is not None and c.text.strip()]
        if not real:
            return
        # PDFium marks a word broken at the line's end so; anywhere else it is a sign that the file does not name
        whole = [c._replace(text=" ") if c is not None and c.text == "\x02" and c is not real[-1] else c for c in whole]
        main = Counter(round(c.size, 1) for c in real).most_common(1)[0][0]
        base = Counter(round(c.base, 1) for c in real if round(c.size, 1) == main).most_common(1)[0][0]
        text, at = written(whole, main, base)
        if text:
            left, right = min(c.left for c in real), max(c.right for c in real)
            numbers = self._numbers(whole, real, main, base)
            self.done.append(Line(left, right, base / self.height, main, text, at, numbers))

    @staticmethod
    def _numbers(whole: list[Char | None], real: list[Char], main: float, base: float) -> dict[str, tuple]:
        """The numbers that stand apart at the ends of the line, each with the line as it is without it."""

        def without(gone: set[int]) -> tuple[str, list[int]]:
            return written([c for c in whole if c is None or c.place not in gone], main, base)

        own = apart(real)
        digits = {side: {d.place for d in number[4]} for side, number in own.items()}
        numbers = {side: (*number[:4], without(digits[side])) for side, number in own.items()}
        if len(own) == 2:
            numbers["both"] = without(digits["left"] | digits["right"])
        return numbers


def closes(before: str, line: str) -> bool:
    """Whether a line closes a round bracket that the text before it left open: "(Smith, Lee, & Roe," and "2000) say
    so"."""
    return before.rfind("(", -300) > before.rfind(")", -300) and bool(re.match(r"[^()]{0,120}\)", line))
