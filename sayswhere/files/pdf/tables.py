# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Tables, each of their rows as one line of the text."""

from __future__ import annotations

import re
from typing import NamedTuple

from ..reading import Reading
from .cells import Cells
from .lines import Line
from .rows import Row, Rows


def tables_as_rows(lines: list[Line], reading: Reading, n: int) -> list[Line]:
    """The lines of a page with each row of a table as one line of its own (`apart` holds "row", the head of the table).
    A table is two rows or more, one under another, whose cells stand under one another."""
    cells = Cells(lines, reading, n)
    if cells.is_text():
        return lines
    return Tables(lines, Rows([cells.of(i) for i in range(len(lines))], cells.height).all(), cells.height).as_lines()


class Head(NamedTuple):
    """The words above the columns of a table, and the row behind its last one."""

    said: str = ""
    end: int = 0


class Tables:
    """The tables among the rows of a page."""

    def __init__(self, lines: list[Line], rows: list[Row], height: float):
        self.lines, self.rows, self.height = lines, rows, height

    def as_lines(self) -> list[Line]:
        out, k, before = [], 0, Head()
        while k < len(self.rows):
            end = self._end(k)
            if not self._is_table(self.rows[k:end]):
                out += self.lines[self.rows[k].first : self.rows[k].end]
                k += 1
                continue
            goes_on = self._goes_on(before, k)
            first = None if goes_on else self._first(k)
            before = Head(before.said if goes_on else self._head(first), end)
            out += [self._line(row, before.said if row is not first else "") for row in self.rows[k:end]]
            k = end
        return out

    def _end(self, k: int) -> int:
        """The row behind the last one of the table that begins with this row."""
        end = k
        while end < len(self.rows) and self.rows[end].is_of_a_table() and (end == k or self._follow(end - 1, end, 4.5)):
            end += 1
        return end

    def _follow(self, one: int, two: int, far: float) -> bool:
        return self._is_under(self.rows[one], self.rows[two], far) and self.rows[one].is_alike(self.rows[two])

    def _is_under(self, one: Row, two: Row, far: float) -> bool:
        """Whether a row stands under another one, not further than so many letters are high."""
        foot, top = min(p.base for cell in one.cells for p in cell), max(p.base for cell in two.cells for p in cell)
        return 0 < (foot - top) * self.height < far * self.lines[two.first].size

    @staticmethod
    def _is_table(rows: list[Row]) -> bool:
        many = len(rows)
        return (
            many >= 2 and sum(r.is_text() for r in rows) <= 0.6 * many and 2 * sum(r.is_clear() for r in rows) >= many
        )

    def _goes_on(self, before: Head, k: int) -> bool:
        """Whether the table before goes on here: a line across it may part a table into groups."""
        return before.end > 0 and 0 < k - before.end < 3 and self._follow(before.end - 1, k, 9)

    def _first(self, k: int) -> Row:
        """The row with the head of a table: one above it whose cells stand otherwise, or the first of its own."""
        above = self.rows[k - 1] if k else None
        return above if above and above.is_of_a_table() and self._is_under(above, self.rows[k], 4.5) else self.rows[k]

    @staticmethod
    def _head(first: Row) -> str:
        said = first.text()[0]
        return "" if re.search(r"\b(?:19|20)\d\d\b|\[\d", said) else said

    def _line(self, row: Row, head: str) -> Line:
        text, at = row.text()
        right = max(p.right for cell in row.cells for p in cell)
        return self.lines[row.first]._replace(text=text, at=at, right=right, apart={"row": head})
