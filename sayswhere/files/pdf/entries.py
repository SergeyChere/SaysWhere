# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Where the entries of a list of references begin on a page."""

from __future__ import annotations

import re
from collections import Counter
from typing import NamedTuple

from ..listing import AUTHOR, ENTRY, HEADING, LABELLED, NAMED, SAME, bare, has_names
from ..reading import ABOVE
from ..sections import LEGEND, is_outside
from ..speaking import speaks
from .lines import Line

YEAR = re.compile(r"\b(?:19|20)\d\d")
NEAR, LONG = 15, 5  # lines below one among which other entries are looked for; and those of a long entry
MAILED = re.compile(r"\W*(?:e-?mail|electronic mail)\b[^:@]{0,20}:", re.I)


def right_edges(pages: list[list[Line]], body: float) -> list[float]:
    """Where the lines of a justified text end, a place for each of its columns; none for a ragged one."""
    rights = Counter(round(line.right) for lines in pages for line in lines if abs(line.size - body) < 0.05 * body)
    total, edges = sum(rights.values()), []
    for r, _ in rights.most_common(4):
        if sum(rights[r + d] for d in (-1, 0, 1)) >= 0.15 * total and all(abs(r - e) > 3 for e in edges):
            edges.append(r)
    return sorted(edges) if sum(rights[e + d] for e in edges for d in (-1, 0, 1)) >= 0.5 * total else []


def moved_right(line: Line, lines: list[Line]) -> bool | None:
    """Whether a line stands somewhat to the right of its column's edge; None if it stands in no column."""
    by = line.left - min(
        o.left for o in lines if abs(o.left - line.left) < 40 and abs(o.size - line.size) < 0.1 * line.size
    )
    return True if 5 < by < 45 else False if by <= 5 else None


class Setting(NamedTuple):
    """How a list of references is set: how the number of each entry is written, "[", "(" or "." for "3.", "a" for a
    label, "[Smi20]", or "" if they have none; where entries without a number begin, and whether nearly all of them do
    (`entries_begin`); how far apart they stand (`entries_parted`); the space above which a line is no part of the list
    any more; and the smallest and the largest of its letters."""

    numbered: str
    begin: bool | None
    surely: bool
    parted: float
    far: float
    sizes: tuple[float, float]


def number_of(line: Line, written: str = "") -> int:
    """The number with which an entry begins, if it is written like the others; else 0."""
    entry = ENTRY.match(line.text) if line.at[0] != ABOVE else None
    return int(entry[1] or entry[2]) if entry and written in ("", how_written(line)) else 0


def how_written(line: Line) -> str:
    return first if (first := line.text.lstrip()[0]) in "[(" else "."


def setting_of(pages: list[list[Line]], n: int, i: int) -> Setting:
    """How the list is set that begins on a page under this line."""
    lines = ListLines(pages[n][max(i, 0)].size)
    lines.read((pages[n][i + 1 :], *pages[n + 1 :]))
    return lines.setting()


class ListLines:
    """The lines of a list of references, read to see how it is set. What follows the list, an appendix, say, tells
    nothing of it."""

    def __init__(self, size: float):
        self.size = size  # of the letters of its heading
        self.lines: list[tuple[Line, list[Line]]] = []  # each with those of its page
        self.number, self.written = 0, ""  # of the last entry, and how it is written
        self.last = 0  # the last line that begins an entry, as far as can be told
        self.heads: list[int] = []  # the lines that begin with a number, and those with a label
        self.labels: list[int] = []
        self.sizes: list[float] = []
        self.large: list[float] = []  # of lines that are of the list only if a number comes soon

    def read(self, pages) -> None:
        for lines in pages:
            for line in lines:
                if not self._take(line, lines):
                    return

    def setting(self) -> Setting:
        listed = self.lines[: min(self._end(), len(self.lines) - len(self.large))]
        gaps = _gaps(listed)
        parted = entries_parted([(gap, listed[k][0].text) for k, gap in gaps.items()])
        numbered = self.written * (len(self.heads) >= 3) or "a" * (len(self.labels) >= 3)
        begin = self.heads or self.labels
        between = sorted(gap for k, gap in gaps.items() if (k in begin if numbered else gap > parted))
        far = 1.6 * between[len(between) // 2] if between else 0.0
        sizes = min(self.sizes, default=0.0), max(self.sizes, default=0.0)
        return Setting(numbered, *entries_begin(listed), parted, far, sizes)

    def _end(self) -> int:
        """Behind the last entry, which has six lines at most, and ends where the text goes on."""
        ends = range(self.last + 1, min(self.last + 6, len(self.lines)))
        return next((k for k in ends if _is_text(self.lines[k][0].text)), ends.stop)

    def _take(self, line: Line, lines: list[Line]) -> bool:
        """One more line; gives whether the list goes on behind it."""
        k, this = len(self.lines), number_of(line, self.written)
        if self._is_next(this):
            self.number, self.written = this, how_written(line)
            self.sizes, self.large = [*self.sizes, *self.large, line.size], []
            self.heads.append(k)
        elif not self.sizes:
            self.sizes.append(line.size)
        elif self._is_the_end(line):
            return False
        elif line.size > 1.08 * max(self.sizes):  # a title may be set in slightly larger letters than the names
            self.large.append(line.size)
        if LABELLED.match(line.text) and (self.labels or not self.lines):
            self.labels.append(k)
        if this and self.heads[-1:] == [k] or any(one.match(line.text) for one in (LABELLED, NAMED, SAME, AUTHOR)):
            self.last = k
        elif k - self.last > 15:  # so long is no entry
            return False
        self.lines.append((line, lines))
        return True

    def _is_next(self, this: int) -> bool:
        """Whether a number is that of the next entry; the first one stands at the beginning."""
        return self.number < this <= self.number + 3 if self.number else this == 1 and len(self.lines) < 3

    def _is_the_end(self, line: Line) -> bool:
        heading = HEADING.match(line.text) and line.size > 0.9 * self.size
        return bool(heading or LEGEND.match(line.text)) or line.size > 1.2 * max(self.sizes) or len(self.large) > 3


def _gaps(listed: list[tuple[Line, list[Line]]]) -> dict[int, float]:
    """The space above each line of a list, where it stands under another one of its column."""
    pairs = enumerate(zip(listed, listed[1:]), 1)
    return {
        k: one.base - other.base
        for k, ((one, lines), (other, others)) in pairs
        if lines is others and abs(one.left - other.left) < 60 and 0 < one.base - other.base < 0.1
    }


def entries_begin(listed: list[tuple[Line, list[Line]]]) -> tuple[bool | None, bool]:
    """Where the entries of a list without numbers begin: at the edge, their other lines moved right (False), or moved
    right themselves (True); None where nothing tells. The first line of the list begins an entry, unless the others say
    clearly otherwise. And whether that is sure, for most of the lines that stand so begin with names after an end, and
    few of the others. `listed`: its lines, each with those of its page."""
    seen: dict = {True: [0, 0], False: [0, 0], None: [0, 0]}
    before, first = "", None
    for line, lines in listed:
        moved = moved_right(line, lines)
        first = moved if not sum(seen[k][0] for k in seen) else first
        seen[moved][0] += 1
        seen[moved][1] += (before[-1:] in ".)" or before[-1:].isdecimal()) and bool(AUTHOR.match(line.text))
        before = line.text
    if seen[True][0] < 2 or not seen[False][0]:
        return None, False
    share = {moved: good / whole for moved, (whole, good) in seen.items() if whole}
    begin = first if first is not None and 2 * share[first] >= share[not first] else share[True] > share[False]
    return begin, seen[begin][1] > 2 and share[begin] >= 0.5 and share[not begin] <= 0.5 * share[begin]


def entries_parted(under: list[tuple[float, str]]) -> float:
    """The space between two lines, in shares of the page, above which an entry begins in a list whose entries stand a
    little apart; 0.0 for a list whose lines are all as far from one another. `under`: the space above each line, and
    its words. A difference may be small if the lines under the wider spaces begin with names, and the others do not."""
    gaps = sorted(gap for gap, _ in under)
    usual = gaps[len(gaps) // 5] if gaps else 0.0

    def begins(text):
        return bool(NAMED.match(text) or SAME.match(text) or LABELLED.match(text))

    for least in (1.25, 1.15, 1.08):
        wide, others = (
            [text for gap, text in under if least * usual < gap < 3 * usual],
            [text for gap, text in under if gap <= least * usual],
        )
        if (
            len(wide) >= 3
            and len(wide) > 0.12 * len(gaps)
            and (
                least == 1.25
                or sum(map(begins, wide)) > 0.6 * len(wide)
                and sum(map(begins, others)) < 0.3 * len(others)
            )
        ):
            return (0.4 + 0.6 * least + 0.05 * (least == 1.25)) * usual
    return 0.0


def list_without_heading(pages: list[list[Line]]) -> tuple[int, int] | None:
    """The page and the line where a list of references begins that has no heading, as physicists print it: the first of
    five lines or more that begin with [1], [2], [3], each soon after the last; None if there is a heading."""
    first, number, since, count, best = None, 0, 0, 0, None
    for n, lines in enumerate(pages):
        for i, line in enumerate(lines):
            if HEADING.match(line.text):
                return None
            entry, since = ENTRY.match(line.text), since + 1
            if not entry or not entry[1] or line.at[0] == ABOVE:
                continue
            if entry[1] == "1":
                first, count = (n, i), 1
            elif first and since <= 15 and 0 < int(entry[1]) - number <= 3:
                count += 1
            else:
                continue
            number, since = int(entry[1]), 0
            best = first if count >= 5 else best
    return best


def addresses(lines: list[Line]) -> set[int]:
    """The lines of a page with which the addresses of the authors begin, as mathematicians print them behind the list
    of references: the last one that stands as far to the right as "Email address: ..." below it, or this one itself."""
    return {
        next((k for k in range(i - 1, max(-1, i - 7), -1) if abs(lines[k].left - line.left) < 3), i)
        for i, line in enumerate(lines)
        if MAILED.match(line.text)
    }


class Edges:
    """Where the lines of a list stand on the page: those that begin with a mark, and the others; and how far from the
    edge of their column."""

    def __init__(self):
        self.marked: set[float] = set()
        self.others: set[float] = set()
        self.moved: list[float] = []

    def add(self, left: float, moved: float, is_marked: bool) -> None:
        (self.marked if is_marked else self.others).add(round(left))
        self.moved.append(moved)

    def is_of_marks(self, left: float) -> bool:
        """Whether only marks stand there, and no line of the entries' words does."""
        near = {left + by for by in range(-3, 4)}
        marked, others = ({round(one) for one in near} & lines for lines in (self.marked, self.others))
        return bool(marked) and not others

    def is_new(self, moved: float) -> bool:
        """Whether no line has stood so far from the edge, though there were some."""
        return len(self.moved) >= LONG and all(abs(moved - one) > 4 for one in self.moved)


def seems_entry(line: Line) -> bool:
    """Whether an entry seems to begin with a line: with a label, or with names."""
    return not _is_text(line.text) and (has_names(line.text) or bool(LABELLED.match(line.text)))


def _is_text(line: str) -> bool:
    return is_outside(line) or speaks(line)


def comes_more(below: list[Line], is_text: bool) -> bool:
    """Whether entries without marks stand below a line: two that begin with names and say when, or a very near one,
    unless that line `is_text`, the heading of a section, say."""
    heads = [k for k, line in enumerate(below[:NEAR]) if seems_entry(line)]
    dated = [k for k in heads if any(YEAR.search(line.text) for line in below[k : k + LONG])]
    return len(dated) > 1 or bool(dated) and dated[0] < LONG and not is_text


def goes_on(lines: list[Line], i: int, number: int, following: int, how: Setting) -> bool:
    """Whether a list of references that a figure or a table has interrupted goes on with a line: with the next number
    or, where its entries have none, with several years and entries set as before, in the letters of the list."""
    low, high = 0.95 * how.sizes[0], 1.05 * how.sizes[1]
    if not low <= lines[i].size <= high:
        return False
    if number or following > 1:
        return (
            number < number_of(lines[i], how.numbered) <= number + 3
            or following > 1
            and bool(bare(lines[i].text, following))
        )
    rest = [line for line in lines[i : i + 15] if low <= line.size <= high]
    heads = [
        line for line in rest if seems_entry(line) and (how.begin is None or moved_right(line, lines) is how.begin)
    ]
    return (
        rest[0] in heads
        and 3 <= len(heads) < len(rest)
        and (not how.surely or sum(moved_right(line, lines) is (not how.begin) for line in rest) > 1)
        and sum(bool(YEAR.search(line.text)) for line in rest) >= 3
    )
