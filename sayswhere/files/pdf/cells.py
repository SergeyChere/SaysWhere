# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The cells of a line: where it may be cut, and where a cell begins."""

from __future__ import annotations

import statistics

from ..reading import Reading
from .lines import Line


def word_width(line: Line, reading: Reading, page: int) -> float:
    """How wide the first word of a line is, in points."""
    word = [reading.places[i] for i in line.at[: len(line.text.split(" ", 1)[0])] if i >= 0]
    return (max(p[3] for p in word) - min(p[1] for p in word)) * reading.pages[page][0] if word else 0.0


def wide_gaps(line: Line, reading: Reading, width: float, least: float) -> list[int]:
    """Where the parts of a line begin that may stand apart, as the cells of a table do: 0, and behind each gap that is
    wider than so many letters are high; not inside brackets."""
    out, edge = [0], None
    for i, place in enumerate(line.at):
        if place >= 0:
            _, left, _, right, _ = reading.places[place]
            if (
                edge is not None
                and (left - edge) * width > least * line.size
                and line.text[i] not in ")]"
                and line.text[:i].rstrip()[-1:] not in tuple("([")
            ):
                out.append(i)
            edge = right
    return out


def pieces(line: Line, starts: list[int], reading: Reading, width: float) -> list[Line]:
    """A line cut at these characters, each piece with its own edges and its own foot: what the file gives as one line
    may be cells of several heights, each set in the middle of its row."""
    out = []
    for a, b in zip(starts, [*starts[1:], len(line.text)]):
        text = line.text[a:b].rstrip()
        at = line.at[a : a + len(text)]
        seen = [reading.places[p] for p in at if p >= 0]
        if seen:
            out.append(
                line._replace(
                    left=min(p[1] for p in seen) * width,
                    right=max(p[3] for p in seen) * width,
                    base=1 - statistics.median_low(p[4] for p in seen),
                    text=text,
                    at=at,
                    apart={},
                )
            )
    return out or [line]


class Cells:
    """The lines of a page cut into the pieces that may be cells of tables."""

    def __init__(self, lines: list[Line], reading: Reading, n: int):
        self.lines, self.reading = lines, reading
        self.width, self.height = reading.pages[n]
        # a cell may stand hardly further from the one before it than a word does
        self.gaps = [self._gaps(line, 0.45) for line in lines]
        self.parts = [self._cut(line, starts) for line, starts in zip(lines, self.gaps)]
        self.apart = [
            part if len(part) < 2 else self._cut(line, self._gaps(line, 0.75)) for line, part in zip(lines, self.parts)
        ]
        self.spread = [
            any(two.left - one.right > 1.2 * line.size for one, two in zip(part, part[1:]))
            for line, part in zip(lines, self.apart)
        ]

    def _gaps(self, line: Line, least: float) -> list[int]:
        return wide_gaps(line, self.reading, self.width, least)

    def _cut(self, line: Line, starts: list[int]) -> list[Line]:
        return pieces(line, starts, self.reading, self.width)

    def is_text(self) -> bool:
        """Whether nothing on the page stands beside anything."""
        return not any(self.spread) and not any(
            abs(one.base - other.base) * self.height < 1 and other.left > one.right
            for i, one in enumerate(self.lines)
            for other in self.lines[i + 2 : i + 9]
        )

    def of(self, i: int) -> list[Line]:
        """The cells that a line holds."""
        starts, part = self.gaps[i], self.parts[i]
        kept, cell = [0], part[0].left
        for k in range(1, len(part)) if len(part) == len(starts) else ():
            if self._begins(i, k, cell):
                kept, cell = [*kept, starts[k]], part[k].left
        return self._cut(self.lines[i], kept) if len(kept) < len(part) else part

    def _begins(self, i: int, k: int, cell: float) -> bool:
        """Whether a piece of a line begins a cell. It may as well be a word of the cell before it, where a narrow line
        was filled by setting its words wide: then other lines of that cell, which begin at this edge, run through the
        gap. A cell has others near by that begin right there, or stands under them by its right edge or its middle."""
        one, two, size = self.parts[i][k - 1], self.parts[i][k], self.lines[i].size
        near = [j for j in range(max(0, i - 15), min(len(self.lines), i + 16)) if j != i]
        behind = [p for j in near for p in self._behind_a_gap(j, size)]
        gap, through = two.left - one.right, self._running_through(near, i, cell, two.left - 0.8 * size)
        few = 1 if gap > 1.2 * size else 2
        there = sum(abs(left - two.left) < 2 for left in [p.left for p in behind] + self._indented(near, size))
        if there >= few and there > through:
            return True
        under = sum(abs(p.right - two.right) < 2 or abs(p.left + p.right - two.left - two.right) < 4 for p in behind)
        return not through and gap > 0.75 * size and (under >= few or gap > 4 * size)

    def _behind_a_gap(self, j: int, size: float) -> list[Line]:
        part = self.apart[j]
        return [two for one, two in zip(part, part[1:]) if two.left - one.right > 1.2 * size]

    def _indented(self, near: list[int], size: float) -> list[float]:
        """Where those of the lines near by begin that do not begin at the left edge."""
        edge = min((self.lines[j].left for j in near), default=0.0)
        return [self.lines[j].left for j in near if self.lines[j].left > edge + size]

    def _running_through(self, near: list[int], i: int, cell: float, gap: float) -> int:
        """How many lines of the table begin with this cell and run through the gap; a line of the text around is
        none."""
        wide = 0.7 * max((self.lines[j].right - self.lines[j].left for j in near), default=0.0)
        table = [j for j in near if self.spread[j]] or [i]
        inside = [p for j in near if table[0] <= j <= table[-1] for p in self.apart[j]]
        return sum(abs(p.left - cell) < 2 and p.right > gap and p.right - p.left < wide for p in inside)
