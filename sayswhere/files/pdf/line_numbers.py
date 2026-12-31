# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The numbers of lines that a manuscript has in its margins."""

from __future__ import annotations

from ..listing import HEADING
from .lines import Line

At = tuple[int, int]  # a page, and a line of it
LEAST = 5  # numbers one under another: fewer are no margin's


def without_line_numbers(pages: list[list[Line]]) -> list[list[Line]]:
    """The lines without the numbers of the margin, when they come glued to the text."""
    margins = Margins(pages)
    for side in ("left", "right"):
        margins.clear(side)
    return margins.pages()


class Margins:
    """The lines of all pages, and the numbers that stand apart at their ends. Those of the margin stand one under
    another and grow (they may begin anew on each page), outside the block of the text. The numbers of a list of
    references are none: they stand in the block, and beside no text before the list nor beside its heading."""

    def __init__(self, pages: list[list[Line]]):
        self.sizes = [len(page) for page in pages]
        self.lines: dict[At, Line] = {(i, j): line for i, page in enumerate(pages) for j, line in enumerate(page)}
        self.freed: set[At] = set()  # the lines whose number at the left is gone, and that have one at the right

    def pages(self) -> list[list[Line]]:
        return [[self.lines[i, j] for j in range(size)] for i, size in enumerate(self.sizes)]

    def clear(self, side: str) -> None:
        marked = {at: line.apart[side] for at, line in self.lines.items() if side in line.apart}
        for group in sorted(self._flush(marked), key=len, reverse=True):
            column = {at: marked[at] for at in group if at in marked}
            if not self._counts(column) or self._stands_inside(column, side):
                continue
            # the lines without their numbers
            rest = {at: self.lines[at].apart["both"] if at in self.freed else m[4] for at, m in column.items()}
            if self._is_of_a_list(column, rest):
                continue
            for at in column:
                self._cut(at, side, marked.pop(at)[3], rest[at])

    @staticmethod
    def _flush(marked: dict[At, tuple]) -> set[tuple[At, ...]]:
        """The numbers that stand under one another by their left edges, or by their right ones."""
        return {
            tuple(at for at, m in marked.items() if abs(m[k] - edge) < 2)
            for k in (1, 2)
            for edge in {round(m[k]) for m in marked.values()}
        }

    @staticmethod
    def _counts(column: dict[At, tuple]) -> bool:
        numbers = [m[0] for m in column.values()]
        growing = sum(1 <= other - one <= 50 for one, other in zip(numbers, numbers[1:]))
        return len(column) >= LEAST and growing >= 0.85 * (len(column) - 1)

    def _stands_inside(self, column: dict[At, tuple], side: str) -> bool:
        """Whether other lines begin or end where the numbers stand."""
        low, high = min(m[1] for m in column.values()), max(m[2] for m in column.values())

        def inside(line: Line) -> bool:
            return low - 40 < line.left < high if side == "left" else low < line.right < high + 40

        return sum(inside(line) for at, line in self.lines.items() if at not in column) > 0.2 * len(column)

    def _is_of_a_list(self, column: dict[At, tuple], rest: dict[At, tuple]) -> bool:
        headings = (at for at, line in self.lines.items() if HEADING.match(rest[at][0] if at in rest else line.text))
        heading = max(headings, default=(len(self.sizes), 0))
        before = [at for at in self.lines if at < heading]
        return heading not in column and sum(at in column for at in before) <= 0.04 * len(before)

    def _cut(self, at: At, side: str, edge: float, rest: tuple[str, list]) -> None:
        line = self.lines[at]
        self.lines[at] = line._replace(**{side: edge}, text=rest[0], at=rest[1])
        if side == "left" and "right" in line.apart:
            self.freed.add(at)
