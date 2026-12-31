# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The lines of one page, and how each of them stands there."""

from __future__ import annotations

from collections.abc import Iterator
from itertools import chain
from typing import NamedTuple

from ..reading import Reading
from .cells import word_width
from .lines import Line
from .paragraphs import Before


class Stand(NamedTuple):
    """How a line stands on its page, and to the line before it."""

    i: int
    line: Line
    left: float  # how far from the left edge of its column it begins
    full: bool  # whether it runs to the right edge of its column
    near: bool  # whether it stands in the column of the line before
    top: bool  # whether it is the first of the page, or of a column
    gap: float  # the space above it, 0.0 if that says nothing
    room: bool  # whether its first word had room on the line before


class Page:
    """The lines of a page: its footnotes are taken out, and the rows of its tables are lines."""

    def __init__(self, n: int, lines: list[Line], reading: Reading, edges: list[float]):
        self.n, self.lines, self.reading, self.edges = n, lines, reading, edges
        self.later: list[Line] = []  # those of the next pages, as they are
        self.follows_a_gap = False  # whether the page before had room for more lines
        self.linked: set[int] = set()  # the lines to which links of the file lead
        self.signed: set[int] = set()  # those with which the addresses of the authors begin
        self.begins = -1  # the line with which a list without a heading begins

    def below(self, i: int) -> Iterator[Line]:
        """The lines that come after one, on this page and on the next ones."""
        return chain(self.lines[i + 1 :], self.later)

    def stand(self, i: int, before: Before | None, above: float | None) -> Stand:
        """`above`: the height of the line before, if it is on this page."""
        line = self.lines[i]
        column = self._column(line)
        near = before is not None and abs(line.left - before.left) < 60
        return Stand(
            i,
            line,
            line.left - min(left for left, _ in column),
            self._is_full(line, column),
            near,
            i == 0 or line.base > self.lines[i - 1].base + 0.1,
            above - line.base if above is not None and near else 0.0,
            near and self._had_room(line, before, max(right for _, right in column)),
        )

    def _column(self, line: Line) -> list[tuple[float, float]]:
        """Both ends of the lines of its size that begin near it; a title may run across columns."""
        return [
            (one.left, one.right)
            for one in self.lines
            if abs(one.left - line.left) < 40
            and abs(one.size - line.size) < 0.1 * line.size
            and ("row" not in one.apart or one is line)
        ]

    def _is_full(self, line: Line, column: list[tuple[float, float]]) -> bool:
        own = next((e for e in self.edges if e > line.left + 0.1 * self.reading.pages[self.n][0]), None)
        if own is not None and line.right < own + 3:  # in a justified text only the last line of a paragraph ends short
            return line.right > own - 3
        longest = sorted(right for _, right in column)[-max(1, len(column) // 3) :]
        wide = longest[len(longest) // 2] - line.left
        return len(column) >= 3 and 0.8 * wide < line.right - line.left < 1.1 * wide

    def _had_room(self, line: Line, before: Before, edge: float) -> bool:
        needed = word_width(line, self.reading, self.n) + 0.4 * line.size
        return before.right > line.left and before.right + needed < edge
