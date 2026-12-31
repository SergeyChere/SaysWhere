# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The rows of a table, out of the cells of its lines."""

from __future__ import annotations

import re
from typing import NamedTuple

from ..reading import CELLS, NOWHERE
from .joining import joined
from .lines import Line

# what begins a point of a list, and its number, a cell of no table
MARK = re.compile(
    r"(?:[\u2022\u25e6\u25aa\u2023\u25cf\u25a0*\u2013\u2014-]|\(?(?:\d{1,3}|[a-z]|[ivx]{1,4})[.)]|\[\d{1,3}\])", re.I
)
FORMULA_NUMBER = re.compile(r"\(\d+(?:\.\d+)*[a-z]?\)")
Cell = list[Line]  # the lines of a cell, one under another


class Row(NamedTuple):
    """Cells that stand beside one another: a row of a table, or a line of a text."""

    first: int  # its first line
    end: int  # the line behind its last
    cells: list[Cell]

    def is_of_a_table(self) -> bool:
        """Not a formula with its number, nor a point of a list behind its mark."""
        first, *others = self.cells
        if not others or max(map(len, self.cells)) > 12 or FORMULA_NUMBER.fullmatch(others[-1][0].text):
            return False
        return not (len(others) == 1 and MARK.fullmatch(first[0].text))

    def is_text(self) -> bool:
        """Two columns of a text, which some files hold line by line."""
        return len(self.cells) == 2 and all(len(cell) == 1 and len(cell[0].text.split()) > 5 for cell in self.cells)

    def is_clear(self) -> bool:
        """Whether its cells stand further apart than the words of a line set to a width ever do."""
        return any(
            min(p.left for p in two) - max(p.right for p in one) > 1.2 * two[0].size
            for one, two in zip(self.cells, self.cells[1:])
        )

    def edges(self) -> list[tuple[float, float]]:
        return [(min(p.left for p in cell), max(p.right for p in cell)) for cell in self.cells]

    def is_alike(self, other: Row) -> bool:
        """Whether the cells of two rows stand under one another, two at least, and not only at the edges."""
        mine, theirs, shared, inner = self.edges(), other.edges(), 0, 0
        for k, (left, right) in enumerate(theirs):
            after, before = k > 0, k < len(theirs) - 1
            for a, b in mine:
                same = abs(left - a) < 3, abs(right - b) < 3, abs((left + right) / 2 - (a + b) / 2) < 3
                if any(same):
                    shared += 1
                    inner += same[0] and after or same[1] and before or same[2] and (after or before)
                    break
        return shared >= 2 and inner >= 1

    def text(self) -> tuple[str, list]:
        """Its cells as one line, and where each of its characters stands."""
        text, at = "", []
        for cell in self.cells:
            whole = ("", [])
            for p in cell:
                whole = joined(whole, (p.text, p.at))
            if text:
                text, at = text + CELLS + whole[0], [*at, *[NOWHERE] * len(CELLS), *whole[1]]
            else:
                text, at = whole[0], list(whole[1])
        return text, at


class Rows:
    """Puts the cells of a page into rows: cells that begin at one height, or end there, or have their middles there."""

    def __init__(self, cells: list[list[Line]], height: float):
        self.cells, self.height = cells, height  # those of each line, and the height of the page

    def all(self) -> list[Row]:
        out, i = [], 0
        while i < len(self.cells):
            out.append(self._row(i))
            i = out[-1].end
        return out

    def _row(self, i: int) -> Row:
        cells, j = [[p] for p in self.cells[i]], i + 1
        while j < len(self.cells):
            new = self.cells[j]
            if self._may_go_on(cells, new) and self._is_below(cells[-1], new[0]):
                cells[-1].append(new[0])
                new = new[1:]
            elif not self._is_beside(cells, new[0], j):
                break
            cells += [[p] for p in new]
            j += 1
        return Row(i, j, cells)

    def _may_go_on(self, cells: list[Cell], new: list[Line]) -> bool:
        """Not the next row of a table that is set line by line."""
        return len(cells) > 1 or len(new) == 1 or abs(new[0].base - new[1].base) * self.height > 0.2 * new[0].size

    def _is_below(self, cell: Cell, p: Line) -> bool:
        """Whether a piece is the next line of a cell."""
        return 0 < (cell[-1].base - p.base) * self.height < 1.7 * p.size and abs(p.left - cell[0].left) < 3 * p.size

    def _is_beside(self, cells: list[Cell], p: Line, j: int) -> bool:
        """Whether a further cell of a row begins with this piece of line j: at the height where another one begins, or
        so that it ends where that one ends, or has its middle there."""
        whole = self._cell_from(p, j)

        def same(a: float, b: float) -> bool:
            return abs(a - b) * self.height < 0.3 * p.size

        def level(cell: Cell) -> bool:
            middles = cell[0].base + cell[-1].base, whole[0].base + whole[-1].base
            return len(cell) + len(whole) > 2 and (same(cell[-1].base, whole[-1].base) or same(*middles))

        return p.left > cells[-1][0].left + p.size and any(same(cell[0].base, p.base) or level(cell) for cell in cells)

    def _cell_from(self, p: Line, j: int) -> Cell:
        """The whole cell that begins with a piece of line j."""
        whole = [p]
        for new in self.cells[j + 1 : j + 12]:
            if not self._is_below(whole, new[0]):
                break
            whole.append(new[0])
            if len(new) > 1:
                break
        return whole
