# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The entries of a list of references, as its lines come one after another."""

from __future__ import annotations

import re
from itertools import islice, takewhile

from ..ending import End, belongs
from ..listing import AUTHOR, DRAWN, ENTRY, FAMILY, HEADING, LABELLED, SAME, bare
from ..sections import LEGEND, is_outside
from ..speaking import speaks
from .entries import Edges, Setting, comes_more, goes_on, moved_right, number_of
from .joining import joined
from .lines import Line
from .page import Page, Stand
from .paragraphs import Before, Paragraphs

# "A PROOFS": so small capitals are written, in the heading of an appendix
APPENDED = re.compile(r"[A-Z](?:\.\d{1,2})*\.?\s+[A-Z][A-Z\s&:-]{5,}$")
NO_SETTING = Setting("", None, False, 0.0, 0.0, (0.0, 0.0))
FAR = 120  # lines below one, among which the next number is looked for


class ReferenceList:
    """A list as far as it has been read: how it is set, and with which number its last entry begins."""

    def __init__(self, how: Setting = NO_SETTING, size: float = 0.0):
        self.how = how
        self.size = size  # of the letters of its heading
        self.number = 0
        self.following = 1  # the next number of a list whose numbers stand bare; 0 if they do not
        self.plain = False  # whether its entries have no numbers
        self.edges = Edges()

    def is_head(self, line: Line) -> bool:
        """Whether a line is the running head of the list's second page, "74 References"."""
        said = re.sub(r"^\d+\s+|\s+\d+$", "", line.text)
        return line.size < 0.9 * self.size and bool(HEADING.match(said))

    def goes_on(self, lines: list[Line], i: int) -> bool:
        return goes_on(lines, i, self.number, self.following, self.how)

    @property
    def is_numbered(self) -> bool:
        return bool(self.how.numbered or self.number) or self.following > 1

    def ends(self, at: Stand, page: Page, text: Paragraphs) -> bool:
        """Whether a line is no part of the list any more: a figure, or the text again."""
        line, (low, high) = at.line, self.how.sizes
        foreign = at.i in page.signed or self._is_foreign(at, text.before) or at.top and line.size < 0.8 * low
        if not foreign and not self._is_behind(at, page, text):
            return False
        return not (low <= line.size <= high and not LEGEND.match(line.text) and self.goes_on(page.lines, at.i))

    def _is_behind(self, at: Stand, page: Page, text: Paragraphs) -> bool:
        """Whether a line that is not marked as an entry stands behind the last one, and is no more of it."""
        line, marked = at.line.text, self._is_marked(at.line)
        begins = self._begins(at, page, text, marked)
        if begins and (marked or self.is_numbered):
            return False
        more = self._comes_more(at, page)
        if begins or more and not self.is_numbered:
            return not more and (is_outside(line) or speaks(line))
        return not belongs(text.pieces[-1][0], line, self._end_above(at, page, more))

    def _is_marked(self, line: Line) -> bool:
        entry = ENTRY.match(line.text)
        if self.plain and entry and (entry[1] or entry[2]) != "1":
            return False  # "239. doi:10.1000/a": the page on which the work stands
        return bool(entry or LABELLED.match(line.text) or bare(line.text, self.following))

    def _end_above(self, at: Stand, page: Page, more: bool) -> End:
        """How sure it is that the last entry has ended above a line: its next word would have had room there; or there
        is a space between them, or the line stands where only the marks of the entries do, or none of their lines."""
        parted = 0 < self.how.parted < at.gap or 0 < self.how.far < at.gap
        apart = self.edges.is_of_marks(at.line.left) or self.edges.is_new(at.left)
        sign = 2 if parted or apart else int(at.room or at.i == 0 and page.follows_a_gap)
        return End(min(sign, 1) if more else 1 + sign)

    def _comes_more(self, at: Stand, page: Page) -> bool:
        """Whether more entries stand below a line, before the next list."""
        below = [*islice(takewhile(_is_of_this_list, page.below(at.i)), FAR)]
        if self.is_numbered:
            return any(self._is_next(line) or self.how.numbered == "a" and self._is_marked(line) for line in below)
        return comes_more(below, is_outside(at.line.text))

    def _is_foreign(self, at: Stand, before: Before | None) -> bool:
        line = at.line
        other = (
            line.size > 1.08 * self.how.sizes[1]
            or LEGEND.match(line.text)
            or APPENDED.match(line.text)
            and at.left < 5
            or self.how.far
            and at.gap > self.how.far
        )
        return bool(other) and (before is None or not before.full or at.top) and not self._is_next(line)

    def _is_next(self, line: Line) -> bool:
        return self.number < number_of(line, self.how.numbered) <= self.number + 3

    def take(self, at: Stand, page: Page, text: Paragraphs) -> None:
        """A line of the list: the beginning of an entry, or more of the last one."""
        line = at.line
        entry, unmarked = ENTRY.match(line.text), bare(line.text, self.following)
        if text.before is None and not self.number:
            self.plain = not (entry or unmarked)
        marked = self._is_marked(line)
        entry = entry if marked else None
        self.following = self.following + 1 if unmarked else 0 if marked and self.following == 1 else self.following
        self.edges.add(line.left, at.left, marked)
        if self._begins(at, page, text, marked):
            text.pieces.append((line.text, line.at))
            self.number = int(entry[1] or entry[2]) if entry else self.number
        else:
            text.pieces[-1] = joined(text.pieces[-1], (line.text, line.at))

    def _begins(self, at: Stand, page: Page, text: Paragraphs, marked: bool) -> bool:
        """Whether a line begins an entry: by its number or its label, or as the entries of this list begin."""
        line, how, before, said = at.line, self.how, text.before, text.pieces[-1][0]
        dash, moved = said[-1:] in "-\u2013" and bool(said), moved_right(line, page.lines)
        if how.numbered == "a":
            return before is None or bool(LABELLED.match(line.text))
        if how.numbered:
            return before is None and not self.number or self._is_next(line) or self._is_unnumbered(at, before, said)
        if how.surely and self.following == 1 and moved is not None and before is not None:
            # a line may be drawn for the authors of the one before
            drawn = bool(DRAWN.match(line.text)) and at.gap > how.parted > 0
            return moved is how.begin and not dash or bool(SAME.match(line.text)) or drawn
        if how.parted and at.gap > 0 and self.following == 1 and at.i not in page.linked:
            return at.gap > how.parted
        if before is None or at.i in page.linked or SAME.match(line.text):
            return True
        return not dash and (marked or self._is_moved(moved) or self._is_at_the_edge(at, before, said))

    def _is_unnumbered(self, at: Stand, before: Before | None, said: str) -> bool:
        """Whether an entry without a number begins at the edge of a numbered list."""
        if before is None or at.left >= 5 or said[-1:] != "." or not AUTHOR.match(at.line.text) or speaks(at.line.text):
            return False
        return not before.full or bool(FAMILY.match(at.line.text))

    def _is_moved(self, moved: bool | None) -> bool:
        return self.how.begin is not None and self.following == 1 and moved is self.how.begin

    def _is_at_the_edge(self, at: Stand, before: Before, said: str) -> bool:
        """Whether a line at the left edge comes behind one that ended short or stood further right, or begins with an
        author behind a full stop."""
        if self.how.begin is True or at.left >= 5:
            return False
        further = at.near and at.line.left < before.left - 5
        return not before.full or further or said[-1:] == "." and bool(AUTHOR.match(at.line.text))


def _is_of_this_list(line: Line) -> bool:
    return not HEADING.match(line.text) and number_of(line) != 1
