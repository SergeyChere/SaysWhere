# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The lines of all pages as one text: its paragraphs, the entries of its lists, and its footnotes."""

from __future__ import annotations

from ..ending import End, belongs
from ..listing import HEADING
from ..reading import Reading
from .entries import addresses, list_without_heading, right_edges, setting_of
from .finish import into_reading
from .joining import joined
from .lines import Line
from .links import led_to, onto_lines
from .listed import NO_SETTING, ReferenceList
from .notes import footnotes
from .page import Page, Stand
from .paragraphs import EMPTY, Before, Paragraphs, Piece
from .tables import tables_as_rows

GAP = 0.08  # of the height of a page, some lines


def assembled(pages: list[list[Line]], body: float, reading: Reading, links: list) -> Reading:
    """`body`: the size of the letters of the text; `links`: those of the file, which come to stand on its text."""
    return Assembly(pages, body, reading, links).run()


class Assembly:
    """Goes through the lines and gives each to the text or to the list of references."""

    def __init__(self, pages: list[list[Line]], body: float, reading: Reading, links: list):
        self.pages, self.reading, self.links = pages, reading, links
        self.edges, self.unheaded = right_edges(pages, body), list_without_heading(pages)
        self.lowest = min((lines[-1].base for lines in pages if lines), default=0.0)  # the last line of a full page
        self.text = Paragraphs(body)
        self.notes: list[tuple[str, Piece, int]] = []  # each with its label and its page
        first = next(((n, i) for n in range(len(pages)) if (i := self._heading(n)) < len(pages[n])), None)
        self.list = ReferenceList(setting_of(pages, *first) if first else NO_SETTING)
        self.in_list = False
        self.held: list[Piece] | None = None  # the text with a list that a figure or a table has interrupted
        self.aside: list[Piece] = []  # what stood inside the list
        onto_lines(pages, reading, links, first or (len(pages), 0), self.list.how.begin)

    def run(self) -> Reading:
        for n in range(len(self.pages)):
            page, above = self._page(n), None
            for i in range(len(page.lines)):
                above = self._take(page, i, above)
        return into_reading(self.reading, self._whole(), self.notes, self.links, self.pages)

    def _heading(self, n: int) -> int:
        """The line with which a list begins on a page: its heading, or its first entry if it has none."""
        lines = self.pages[n]
        return next(
            (i for i, line in enumerate(lines) if HEADING.match(line.text) or (n, i) == self.unheaded), len(lines)
        )

    def _page(self, n: int) -> Page:
        lines, heading = self.pages[n], 0 if self.in_list else self._heading(n)
        kept, found = footnotes(lines[:heading], self.text.body)
        kept = tables_as_rows(kept, self.reading, n)
        last = max((int(label) for label, *_ in [*self.notes, *found] if label.isdecimal()), default=0)
        listed, later = footnotes(lines[heading:], self.text.body, last)
        self.notes += [(label, text, n) for label, text in found + later]
        page = Page(n, kept + listed, self.reading, self.edges)
        page.later = [line for lines in self.pages[n + 1 : n + 3] for line in lines]
        page.follows_a_gap = n > 0 and bool(self.pages[n - 1]) and self.pages[n - 1][-1].base > self.lowest + GAP
        page.begins = len(kept) if (n, heading) == self.unheaded else -1
        inward = [what for _, _, what in self.links if isinstance(what, tuple)]
        targets = [(x, y) for to, x, y in inward if to == n and y is not None]
        page.linked, page.signed = led_to(page.lines, targets, self.reading.pages[n]), addresses(page.lines)
        return page

    def _take(self, page: Page, i: int, above: float | None) -> float | None:
        """A line more; gives the height at which the last line of a paragraph stood."""
        text, at = self.text, page.stand(i, self.text.before, above)
        if at.room:  # so the line before was the last of its paragraph
            text.before = text.before._replace(full=False)
        if self.in_list and i == 0 and self.list.is_head(at.line):
            return above
        self._interrupt_or_go_on(at, page)
        if HEADING.match(at.line.text) or i == page.begins:
            self._begin_list(at, page)
            if i != page.begins:
                return above
        if "row" in at.line.apart:
            text.row(at.line)
            return above
        if self.in_list:
            self.list.take(at, page, text)
        else:
            text.add(at.line)
        text.before = Before(at.line.left, at.full, at.line.size, at.line.right)
        return at.line.base

    def _interrupt_or_go_on(self, at: Stand, page: Page) -> None:
        text = self.text
        if self.in_list and text.pieces[-1][0] and self.list.ends(at, page, text):
            self.held, text.pieces, self.in_list = text.pieces, [], False
            text.part()
        elif self.held is not None and self.list.goes_on(page.lines, at.i):
            before, (low, high), pieces = text.before, self.list.how.sizes, text.pieces
            alike = before is not None and 0.95 * low < before.size < 1.05 * high
            if alike and pieces and pieces[-1][0] and belongs(self.held[-1][0], pieces[-1][0], End.MAYBE):
                self.held[-1] = joined(self.held[-1], pieces.pop())  # the end of an entry that was parted
            self.aside, text.pieces, self.held, self.in_list = self.aside + pieces, self.held, None, True
            text.part()

    def _begin_list(self, at: Stand, page: Page) -> None:
        line, headed = at.line, at.i != page.begins
        there = next((k for k, other in enumerate(self.pages[page.n]) if other is line), at.i)
        self.list = ReferenceList(setting_of(self.pages, page.n, there - (not headed)), line.size)
        self.text.pieces = self._whole() + ([EMPTY, (line.text, line.at), EMPTY] if headed else [EMPTY])
        self.held, self.aside, self.in_list = None, [], True
        self.text.part()

    def _whole(self) -> list[Piece]:
        """All paragraphs, those that stood inside a list behind it."""
        if self.held is not None:
            return [*self.held, EMPTY, *self.aside, *self.text.pieces]
        return [*self.text.pieces, EMPTY, *self.aside] if self.aside else self.text.pieces
