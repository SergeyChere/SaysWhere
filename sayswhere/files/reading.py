# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""A file as text."""

from __future__ import annotations

from dataclasses import dataclass, field

MAX_TEXT = 50_000_000  # characters of one document: a very long book; more is refused
# between the cells of a row; around the head of its table, before the row, until the text is whole
CELLS, ROW = " | ", "\ue003"
NOWHERE, ABOVE = -1, -2  # in `at`: a character that the file does not have, and the brackets put around a raised number


class DocumentError(ValueError):
    pass


@dataclass
class Reading:
    """A file as text. Of a PDF, `at` holds for each character of the text the number of its place in `places`, or
    NOWHERE; a place is a page and the left, top, right and bottom of the character in shares of the page."""

    text: str
    end: int = 0  # where the text ends and the footnotes begin
    at: list[int] = field(default_factory=list)
    places: list[tuple] = field(default_factory=list)
    pages: list[tuple[float, float]] = field(default_factory=list)  # the width and the height of each page, in points
    numbers: list[str] = field(default_factory=list)  # the number printed on each page, "" where none is known
    raised: list[tuple[int, int]] = field(default_factory=list)  # where a raised number of sources became "[12]"
    # what the file itself says of a piece of its text, (start, end, what): (page, x, y), where a link leads; an
    # address;
    # or the list of sources that a reference manager wrote into a citation
    links: list[tuple] = field(default_factory=list)
    notes: list[tuple[int, int, str, int]] = field(default_factory=list)  # footnotes: start, end, label, page
    marks: list[tuple[int, int, int]] = field(default_factory=list)  # start, end of a footnote's mark, and which note
    listed: tuple[int, int] | None = None  # where a reference manager's list of references stands
    folded: bool = False  # whether a line may be a piece of a paragraph, as in a text file
    # a row of a table: its start -> its end, the head of its table
    rows: dict[int, tuple[int, str]] = field(default_factory=dict)

    def rectangles(self, start: int, end: int) -> list[list[float]]:
        """Where a piece of the text stands on the pages: a rectangle a line, [page, left, top, right, bottom]."""
        out: list[list[float]] = []
        for i in self.at[start:end]:
            if i < 0:
                continue
            page, left, top, right, bottom = self.places[i]
            last = out[-1] if out else None
            middle = (top + bottom) / 2
            if (
                last
                and last[0] == page
                and (
                    (last[2] < middle < last[4] or top < (last[2] + last[4]) / 2 < bottom)
                    and left > last[1] - 0.01
                    and left - last[3] < 0.08
                    or abs(left - last[1]) + abs(right - last[3]) < 1e-4
                    and top - 0.05 < last[4]
                    and bottom + 0.05 > last[2]
                )
            ):
                # beside the last one on its line, or under it on a page that is shown turned
                last[1:] = [min(last[1], left), min(last[2], top), max(last[3], right), max(last[4], bottom)]
            else:
                out.append([page, left, top, right, bottom])
        return [[r[0], *(round(v, 5) for v in r[1:])] for r in out]

    def page_of(self, start: int) -> int:
        """The page, from 0, where a piece of the text begins; -1 if the file has none."""
        return next((self.places[i][0] for i in self.at[start:] if i >= 0), -1)
