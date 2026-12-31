# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Where the entries of a list of references begin on a page."""

from __future__ import annotations

import re
from collections import Counter
from typing import NamedTuple

from ..listing import AUTHOR, ENTRY, HEADING, LABELLED, LEGEND, NAMED, SAME, bare
from ..reading import ABOVE
from .lines import Line

MAILED = re.compile(r"\W*(?:e-?mail|electronic mail)\b[^:@]{0,20}:", re.I)


def right_edges(pages: list[list[Line]], body: float) -> list[float]:
    """Where the lines of a justified text end, a place for each of its columns; none for a ragged one."""
    rights = Counter(round(l.right) for lines in pages for l in lines if abs(l.size - body) < 0.05 * body)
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
    """How the list is set that begins on a page under this line: what follows the list, an appendix, say, tells nothing
    of it. A title may be set in slightly larger letters than the names before it."""
    listed: list[tuple[Line, list[Line]]] = []
    number, last, sizes, heads, labels, written, large = 0, 0, [], [], [], "", []
    for lines in (pages[n][i + 1 :], *pages[n + 1 :]):
        for l in lines:
            this = number_of(l, written)
            # the first of them stands at the beginning
            if number < this <= (number + 3 if number else len(listed) < 3):
                number, written, sizes, large = this, how_written(l), [*sizes, *large, l.size], []
                heads.append(len(listed))
            elif not sizes:
                sizes.append(l.size)
            elif (
                HEADING.match(l.text)
                and l.size > 0.9 * pages[n][max(i, 0)].size
                or LEGEND.match(l.text)
                or l.size > 1.2 * max(sizes)
                or len(large) > 3
            ):
                break
            elif l.size > 1.08 * max(sizes):
                large.append(l.size)  # of the list, if a number comes soon
            labels += [len(listed)] * bool(LABELLED.match(l.text) and (labels or not listed))
            if (
                this
                and heads[-1:] == [len(listed)]
                or any(begins.match(l.text) for begins in (LABELLED, NAMED, SAME, AUTHOR))
            ):
                last = len(listed)
            elif len(listed) - last > 15:
                break  # so long is no entry
            listed.append((l, lines))
        else:
            continue
        break
    listed = listed[: min(last + 6, len(listed) - len(large))]
    gaps = {
        k + 1: one.base - other.base
        for k, ((one, lines), (other, others)) in enumerate(zip(listed, listed[1:]))
        if lines is others and abs(one.left - other.left) < 60 and 0 < one.base - other.base < 0.1
    }
    parted, numbered = (
        entries_parted([(gap, listed[k][0].text) for k, gap in gaps.items()]),
        written * (len(heads) >= 3) or "a" * (len(labels) >= 3),
    )
    between = sorted(gap for k, gap in gaps.items() if (k in (heads or labels) if numbered else gap > parted))
    return Setting(
        numbered,
        *entries_begin(listed),
        parted,
        1.6 * between[len(between) // 2] if between else 0.0,
        (min(sizes, default=0.0), max(sizes, default=0.0)),
    )


def entries_begin(listed: list[tuple[Line, list[Line]]]) -> tuple[bool | None, bool]:
    """Where the entries of a list without numbers begin: at the edge, their other lines moved right (False), or moved
    right themselves (True); None where nothing tells. The first line of the list begins an entry, unless the others say
    clearly otherwise. And whether that is sure, for most of the lines that stand so begin with names after an end, and
    few of the others. `listed`: its lines, each with those of its page."""
    seen: dict = {True: [0, 0], False: [0, 0], None: [0, 0]}
    before, first = "", None
    for l, lines in listed:
        moved = moved_right(l, lines)
        first = moved if not sum(seen[k][0] for k in seen) else first
        seen[moved][0] += 1
        seen[moved][1] += (before[-1:] in ".)" or before[-1:].isdecimal()) and bool(AUTHOR.match(l.text))
        before = l.text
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
        for i, l in enumerate(lines):
            if HEADING.match(l.text):
                return None
            entry, since = ENTRY.match(l.text), since + 1
            if not entry or not entry[1] or l.at[0] == ABOVE:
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
        next((k for k in range(i - 1, max(-1, i - 7), -1) if abs(lines[k].left - l.left) < 3), i)
        for i, l in enumerate(lines)
        if MAILED.match(l.text)
    }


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
    rest = [l for l in lines[i : i + 15] if low <= l.size <= high]
    heads = [
        l
        for l in rest
        if (LABELLED.match(l.text) or NAMED.match(l.text)) and (how.begin is None or moved_right(l, lines) is how.begin)
    ]
    return (
        rest[0] in heads
        and 3 <= len(heads) < len(rest)
        and (not how.surely or sum(moved_right(l, lines) is (not how.begin) for l in rest) > 1)
        and sum(bool(re.search(r"\b(?:19|20)\d\d", l.text)) for l in rest) >= 3
    )
