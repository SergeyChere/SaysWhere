# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The entries of a list of references, as its lines come one after another."""

from __future__ import annotations

import re

from ..listing import AUTHOR, DRAWN, ENTRY, FAMILY, HEADING, LABELLED, LEGEND, SAME, bare
from .entries import Setting, goes_on, moved_right, number_of
from .joining import joined
from .lines import Line
from .page import Page, Stand
from .paragraphs import Before, Paragraphs

# "A PROOFS": so small capitals are written, in the heading of an appendix
APPENDED = re.compile(r"[A-Z](?:\.\d{1,2})*\.?\s+[A-Z][A-Z\s&:-]{5,}$")
NO_SETTING = Setting("", None, False, 0.0, 0.0, (0.0, 0.0))


class ReferenceList:
    """A list as far as it has been read: how it is set, and with which number its last entry begins."""

    def __init__(self, how: Setting = NO_SETTING, size: float = 0.0):
        self.how = how
        self.size = size  # of the letters of its heading
        self.number = 0
        self.following = 1  # the next number of a list whose numbers stand bare; 0 if they do not
        self.plain = False  # whether its entries have no numbers

    def is_head(self, line: Line) -> bool:
        """Whether a line is the running head of the list's second page, "74 References"."""
        said = re.sub(r"^\d+\s+|\s+\d+$", "", line.text)
        return line.size < 0.9 * self.size and bool(HEADING.match(said))

    def goes_on(self, lines: list[Line], i: int) -> bool:
        return goes_on(lines, i, self.number, self.following, self.how)

    def ends(self, at: Stand, page: Page, before: Before | None) -> bool:
        """Whether a line is no part of the list any more: a figure, or the text again."""
        line, (low, high) = at.line, self.how.sizes
        if not (at.i in page.signed or self._is_foreign(at, before) or at.top and line.size < 0.8 * low):
            return False
        return not (low <= line.size <= high and not LEGEND.match(line.text) and self.goes_on(page.lines, at.i))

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
        if self.plain and entry and (entry[1] or entry[2]) != "1":
            entry, marked = None, None  # "239. doi:10.1000/a": the page on which the work stands
        else:
            marked = entry or LABELLED.match(line.text)
        self.following = self.following + 1 if unmarked else 0 if marked and self.following == 1 else self.following
        if self._begins(at, page, text, bool(marked or unmarked)):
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
        if before is None or at.left >= 5 or said[-1:] != "." or not AUTHOR.match(at.line.text):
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
