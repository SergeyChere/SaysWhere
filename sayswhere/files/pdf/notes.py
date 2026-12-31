# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The footnotes of a page."""

from __future__ import annotations

import re

from ..reading import ABOVE
from .joining import joined
from .lines import Line

ENDS = ".!?:;\u2026\"'\u201d\u00bb)]"  # how a finished paragraph ends
NOTE = re.compile(r"^\s*(?:\[(\d{1,3})\]|(\d{1,3})[.)]?(?=\s|[^\W\d_])|([*\u2020\u2021\u00a7\u00b6]{1,3}))\s*")
Note = tuple[str, tuple[str, list]]  # its label, and its text with the places of its characters


def footnotes(lines: list[Line], body: float, last: int | None = None) -> tuple[list[Line], list[Note]]:
    """A page's lines without its footnotes, and the footnotes. `body`: the size of the letters of the text; `last`: the
    number of the last footnote before a list of references, whose entries look much the same."""
    page = Footnotes(lines, body, last)
    page.part()
    return page.rest, page.notes


class Footnotes:
    """Parts a page: a footnote is lines smaller than the text's at the foot of a column, and begins with a mark."""

    def __init__(self, lines: list[Line], body: float, last: int | None):
        self.lines, self.body, self.last = lines, body, last
        self.rest: list[Line] = []
        self.notes: list[Note] = []

    def part(self) -> None:
        i = 0
        while i < len(self.lines):
            end = self._end(i)
            if self._begin(i, end):
                for k in range(i, end):
                    self._take(self.lines[k], k == i)
                i = end
            else:
                self.rest.append(self.lines[i])
                i += 1

    def _end(self, i: int) -> int:
        """The line behind the small ones that follow this one."""
        j = i + 1
        while j < len(self.lines) and self._is_small(self.lines[j]) and self._is_below(j):
            j += 1
        return j

    def _is_small(self, line: Line) -> bool:
        return line.size < 0.95 * self.body

    def _is_below(self, j: int) -> bool:
        return self.lines[j].base < self.lines[j - 1].base + 0.002

    def _begin(self, i: int, end: int) -> bool:
        """Whether the footnotes of a column begin with a line."""
        first = self.lines[i]
        mark = NOTE.match(first.text)
        if not mark or not self._is_small(first) or first.base >= 0.5 or len(first.text) <= mark.end():
            return False
        if self._is_an_entry(first, mark) or mark[2] and i and self._goes_on(i):
            return False
        return not any(self._is_text_under(first, line) for line in self.lines[end:])

    def _is_an_entry(self, first: Line, mark: re.Match) -> bool:
        """Whether a line begins an entry of a list: with a number in brackets of the file's own; or beside a list, if
        it is not the next footnote, and its letters are no smaller than those of the list."""
        if first.at[0] != ABOVE:
            return bool(mark[1]) or self.last is not None
        beside = self.lines[min(1, len(self.lines) - 1)]
        return self.last is not None and mark[1] != str(self.last + 1) and first.size > 0.95 * beside.size

    def _goes_on(self, i: int) -> bool:
        """Whether a paragraph in small type goes on with a number: "this takes 12 minutes, about | 6 seconds"."""
        before, first = self.lines[i - 1], self.lines[i]
        if before.text[-1:] in ENDS or abs(before.left - first.left) >= 40:
            return False
        if abs(before.size - first.size) >= 0.05 * first.size:
            return False
        pairs = [(i, i + 1), (i - 2, i - 1)]
        steps = [self.lines[a].base - self.lines[b].base for a, b in pairs if a >= 0 and b < len(self.lines)]
        return 0 < before.base - first.base < 1.3 * next((step for step in steps if step > 0), 0.0)

    def _is_text_under(self, first: Line, line: Line) -> bool:
        return (
            line.base < first.base and line.left < first.right and line.right > first.left and not self._is_small(line)
        )

    def _take(self, line: Line, is_first: bool) -> None:
        """A line of the footnotes: the beginning of one, or more of the last."""
        mark = NOTE.match(line.text)
        label = next(filter(None, mark.groups()), "") if mark else ""
        if label and len(line.text) > mark.end() and (is_first or self._is_next(label)):
            self.notes.append((label, (line.text[mark.end() :], line.at[mark.end() :])))
        else:
            before, text = self.notes[-1]
            self.notes[-1] = (before, joined(text, (line.text, line.at)))

    def _is_next(self, label: str) -> bool:
        before = self.notes[-1][0]
        return not label.isdecimal() or not before.isdecimal() or int(label) == int(before) + 1
