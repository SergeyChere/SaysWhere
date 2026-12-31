# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The characters of a line as text."""

from __future__ import annotations

import unicodedata

from ..powers import RAISED, raised
from ..reading import ABOVE, NOWHERE
from .accents import Char


def written(line: list[Char | None], main: float, base: float) -> tuple[str, list[int]]:
    """A line as text, with the place of each character. `main`: the size of most of its letters, `base`: the height on
    which they stand."""
    writer = Writer(main, base)
    for c in line:
        writer.take(c)
    return writer.text()


class Writer:
    """Takes one character after another. A run of small raised digits is the numbers of sources and becomes "[12]", or
    a power and becomes "^2" (`raised`); a lowered one, as in CO2, stays where it is."""

    def __init__(self, main: float, base: float):
        self.main, self.base = main, base
        self.out: list[tuple[str, int]] = []
        self.run: list[tuple[str, int]] = []
        self.said = ""  # what stands before, as the file writes it: a letter of mathematics tells a power
        self.broken = False  # whether PDFium has broken the line here

    def take(self, c: Char | None) -> None:
        if c is None:
            self.broken = True
        elif c.text.strip() and self._is_raised(c):
            self.run += self._letters(c)
            self.broken = False  # a raised number stands right after its word
        elif self.run and not c.text.strip():
            self.run.append((" ", NOWHERE))
        else:
            closes = bool(self.run) and c.text in ".,;:)]"  # a mark right after a raised number stands next to it
            self._end_run(c.text)
            if self.broken and not closes:
                self._add([(" ", NOWHERE)], " ")
            self._add(self._letters(c), c.text)
            self.broken = False

    def text(self) -> tuple[str, list[int]]:
        """What was written, with one space in a row and none at the ends."""
        self._end_run()
        text, at = [], []
        for letter, place in self.out:
            if not letter.isspace():
                text.append(letter)
                at.append(place)
            elif text and text[-1] != " ":
                text.append(" ")
                at.append(NOWHERE)
        if text and text[-1] == " ":
            text.pop()
            at.pop()
        return "".join(text), at

    def _is_raised(self, c: Char) -> bool:
        return c.size < 0.9 * self.main and c.base - self.base > 0.15 * self.main or c.text in RAISED

    @staticmethod
    def _letters(c: Char) -> list[tuple[str, int]]:
        return [(letter, c.place) for letter in unicodedata.normalize("NFKC", c.text)]

    def _add(self, letters: list[tuple[str, int]], said: str) -> None:
        self.out += letters
        self.said += said

    def _end_run(self, after: str = "") -> None:
        text = "".join(letter for letter, _ in self.run)
        inside = self.run[: len(text.rstrip())]
        if inside:
            mark = raised(self.said, text.rstrip(), after)
            self._add(self._marked(mark, inside), mark)
            if len(text) > len(text.rstrip()):
                self.out.append((" ", NOWHERE))
        self.run.clear()

    @staticmethod
    def _marked(mark: str, inside: list[tuple[str, int]]) -> list[tuple[str, int]]:
        """The digits of a run with the signs of its mark around them, "^2", "^(2)" or "[2]"."""
        if mark.startswith("^"):
            kept = [(letter, place) for letter, (_, place) in zip(mark[1:].strip("()"), inside)]
            return [("^", NOWHERE), *([("(", NOWHERE), *kept, (")", NOWHERE)] if mark[1] == "(" else kept)]
        return [("[", ABOVE), *inside, ("]", ABOVE)] if len(mark) > len(inside) else inside
