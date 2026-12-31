# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The links of a PDF that lead to an entry of its list of references."""

from __future__ import annotations

from ..files import HEADING
from .sources import Sources
from .text import Manuscript

FOOT = 0.22  # of the height of a line, the tails of its letters
BESIDE, UNDER = 0.2, 0.08  # shares of the page: an entry stands at most so far beside a link's end, and under it


class Links:
    def __init__(self, manuscript: Manuscript, sources: Sources):
        self.reading = manuscript.reading
        headings = (self._place(start, start + len(line)) for start, line in manuscript.lines if HEADING.match(line))
        self.headings = [place for place in headings if place]
        self.entries = [
            (n, place) for n, one in enumerate(sources.all) if one.get("at") and (place := self._place(*one["at"]))
        ]
        ends = ((a, b, what) for a, b, what in self.reading.links if isinstance(what, tuple) and a < manuscript.end)
        self.all = [(a, b, n) for a, b, what in ends if (n := self._entry_at(*what)) is not None]

    def _place(self, start: int, end: int) -> tuple | None:
        """Page, left, top, right and bottom of the first letter of a piece of the text."""
        return next((self.reading.places[i] for i in self.reading.at[start:end] if i >= 0), None)

    def _entry_at(self, page: int, x: float | None, y: float | None) -> int | None:
        """The entry to which a link leads: the nearest one under the place, in its column. A line of the contents
        leads to the heading of the list, and to no entry."""
        if y is not None and any(place[0] == page and self._is_at_heading(place, y) for place in self.headings):
            return None
        best = None
        for n, place in self.entries:
            # its number stands to the left of it
            if place[0] != page or x is not None and abs(place[1] - x) >= BESIDE:
                continue
            height = place[4] - place[2]
            under = place[4] - FOOT * height - (y or 0.0)
            if under > 0.25 * height and (best is None or under < best[0]):
                best = under, n
        return best[1] if best and best[0] < UNDER else None

    @staticmethod
    def _is_at_heading(place: tuple, y: float) -> bool:
        height = place[4] - place[2]
        return 0 <= place[4] - FOOT * height - y < 1.6 * height

    def decide(self, found: list[int], a: int, b: int) -> list[int]:
        """What was found by the text, made exact by a link that stands on it: where the text leaves a choice or found
        nothing, the link decides; where the text is plain, it stands."""
        to = {n for start, end, n in self.all if start < b and a < end}
        return [*to] if len(found) != 1 and len(to) == 1 else found
