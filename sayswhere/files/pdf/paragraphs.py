# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The paragraphs of a text, as its lines come one after another."""

from __future__ import annotations

import re
from typing import NamedTuple

from ..ending import closes
from ..reading import NOWHERE, ROW
from .joining import HYPHENS, joined
from .lines import Line
from .notes import ENDS
from .running_lines import CAPTION

BULLET = re.compile(r"[\u2022\u25e6\u25aa\u2023\u25cf\u25a0]\s")  # what begins a point of a list
Piece = tuple[str, list]  # a paragraph, and where each of its characters stands
EMPTY: Piece = ("", [])


class Before(NamedTuple):
    """The line before, as far as the next one is measured by it."""

    left: float
    full: bool  # whether it ran to the right edge of its column
    size: float
    right: float


class Paragraphs:
    """The text as far as it has been read, and which of its paragraphs may go on."""

    def __init__(self, body: float):
        self.body = body  # the size of the letters of the text
        self.pieces: list[Piece] = []
        self.before: Before | None = None
        self.unfinished: int | None = None  # a paragraph that a figure or a table has interrupted
        self.on: int | None = None  # one that has gone on behind it

    def part(self) -> None:
        """Whatever comes next goes on with nothing."""
        self.before = self.unfinished = self.on = None

    def row(self, line: Line) -> None:
        """A row of a table stands alone; the paragraph that the table interrupts goes on below."""
        last = self._last()
        if last is not None and self._is_open(last) and (self.before.full or self._may_wait(last)):
            self.unfinished = last
        mark = ROW + line.apart["row"] + ROW
        self.pieces += [EMPTY, (mark + line.text, [NOWHERE] * len(mark) + line.at), EMPTY]
        self.before = self.on = None

    def add(self, line: Line) -> None:
        """A line of the text: more of a paragraph, here or in the next column or page, or the beginning of one."""
        last, piece = self._last(), (line.text, line.at)
        if last is not None and self._goes_on(last, line):
            self.pieces[last] = joined(self.pieces[last], piece)
        elif self.unfinished is not None and self._is_the_rest(line):
            self.pieces[self.unfinished] = joined(self.pieces[self.unfinished], piece)
            self.on, self.unfinished = self.unfinished, None
        else:
            if last is not None and self._is_open(last) and self.before.full:
                self.unfinished = last
            self.pieces, self.on = [*self.pieces, EMPTY, piece], None

    def _last(self) -> int | None:
        if self.on is not None:
            return self.on
        return next((i for i in range(len(self.pieces) - 1, -1, -1) if self.pieces[i][0]), None)

    def _is_open(self, last: int) -> bool:
        """Whether the last line was one of the text, and its paragraph has no end."""
        before = self.before
        return (
            before is not None
            and abs(before.size - self.body) < 0.05 * self.body
            and self.pieces[last][0][-1] not in ENDS
        )

    def _may_wait(self, last: int) -> bool:
        return self.unfinished is None and not CAPTION.match(self.pieces[last][0])

    def _goes_on(self, last: int, line: Line) -> bool:
        """Whether a line goes on with the last paragraph; one of another size, such as a heading, does not."""
        before, said = self.before, self.pieces[last][0]
        if before is None or abs(line.size - before.size) >= 0.1 * line.size:
            return False
        if CAPTION.match(line.text) or BULLET.match(line.text):
            return False
        broken = said[-1] in HYPHENS and said[-2:-1].isalpha()
        return before.full or said[-1] not in ENDS and (line.text[:1].islower() or broken)

    def _is_the_rest(self, line: Line) -> bool:
        """Whether a line goes on with the paragraph that was interrupted."""
        fits = line.text[:1].islower() or closes(self.pieces[self.unfinished][0], line.text)
        return fits and abs(line.size - self.body) < 0.05 * self.body
