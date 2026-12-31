# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""What stands around the text of a page: numbers, and lines that repeat."""

from __future__ import annotations

import ctypes
import re
from collections import Counter

from ..listing import HEADING
from .lines import Line

EDGE = 0.08  # the share of a page's height, at its top and at its bottom, where running lines stand
# the number of a page, on a line of its own, or between dashes
PAGE = re.compile(r"([\u2013\u2014-]?)\s?(\d{1,5})\s?\1")
CAPTION = re.compile(r"(?:Figure|Fig\.|Table|Scheme|Box|Рисунок|Рис\.|Таблица|Appendix)\s*[A-Z]?\d+\s*[.:|]")


def without_line_numbers(pages: list[list[Line]]) -> list[list[Line]]:
    """The lines without the numbers that a manuscript has in its margins, when they come glued to the text: numbers
    one under another, growing (they may begin anew on each page), outside the block of the text, where no line of it
    begins or ends. The numbers of a list of references, which may stand apart as well, are no margin's: they stand
    in the block, and beside no text before the list nor beside its heading."""
    lines = {(i, j): line for i, page in enumerate(pages) for j, line in enumerate(page)}
    freed = set()  # the lines whose number at the left is gone
    for side in ("left", "right"):
        marked = {at: line.apart[side] for at, line in lines.items() if side in line.apart}
        flush = {
            tuple(at for at, m in marked.items() if abs(m[k] - edge) < 2)  # by their left edges, or by the right
            for k in (1, 2)
            for edge in {round(m[k]) for m in marked.values()}
        }
        for group in sorted(flush, key=len, reverse=True):
            column = {at: marked[at] for at in group if at in marked}
            numbers = [m[0] for m in column.values()]
            growing = sum(1 for one, other in zip(numbers, numbers[1:]) if 1 <= other - one <= 50)
            if len(column) < 5 or growing < 0.85 * (len(column) - 1):
                continue
            low, high = min(m[1] for m in column.values()), max(m[2] for m in column.values())
            inside = sum(
                1
                for at, line in lines.items()
                if at not in column
                and (low - 40 < line.left < high if side == "left" else low < line.right < high + 40)
            )
            # without the number
            rest = {at: lines[at].apart["both"] if at in freed else m[4] for at, m in column.items()}
            heading = max(
                (at for at, line in lines.items() if HEADING.match(rest[at][0] if at in rest else line.text)),
                default=(len(pages), 0),
            )
            before = [at for at in lines if at < heading]
            if inside > 0.2 * len(column) or (
                heading not in column and sum(1 for at in before if at in column) <= 0.04 * len(before)
            ):
                continue
            for at in column:
                line, ends = lines[at], marked.pop(at)[3]
                lines[at] = line._replace(**{side: ends}, text=rest[at][0], at=rest[at][1])
                if side == "left" and "right" in line.apart:
                    freed.add(at)
    return [[lines[i, j] for j in range(len(page))] for i, page in enumerate(pages)]


def without_lone_numbers(lines: list[Line], height: float) -> list[Line]:
    """The lines of a page without the numbers that stand alone, those of pages and of a margin's lines. A number with
    words to the left of it at its height stays, as the last cell of a table's row, unless it stands in a column that
    counts; and so does one that ends the line above it, "ApJ, 704," and "1387" below, or "10.2308/accr-". The number of
    a page may stand between dashes."""
    lines = [l for l in lines if 0.1 < l.base < 0.9 or not PAGE.fullmatch(l.text)]
    lone = [l for l in lines if re.fullmatch(r"\d{1,5}", l.text)]
    cells = (
        [
            l
            for l in lone
            if 0.1 < l.base < 0.9
            and any(o.right < l.left and abs(o.base - l.base) * height < 0.3 * l.size for o in lines if o not in lone)
        ]
        if lone
        else []
    )
    # by their left edges, or by their right ones
    for side, edge in {(side, round(l[side])) for l in cells for side in (0, 1)}:
        column = sorted((l for l in cells if abs(l[side] - edge) < 2), key=lambda l: -l.base)
        steps = {int(two.text) - int(one.text) for one, two in zip(column, column[1:])}
        if len(column) > 2 and len(steps) == 1 and min(steps) > 0:
            cells = [l for l in cells if l not in column]
    begun = (
        [l for l in lines if l not in lone and re.search(r"[^\W\d_]{4}.*[,\-\u2010-\u2013\u00ad\x02]$", l.text)]
        if lone
        else []
    )

    def ends(l):
        return 0.1 < l.base < 0.9 and any(
            0.9 < (o.base - l.base) * height / l.size < 1.6 and -1 < l.left - o.left < 2 * l.size for o in begun
        )

    return [l for l in lines if l not in lone or l in cells or ends(l)]


def without_running_lines(pages: list[list[Line]], numbers: list[str]) -> list[list[Line]]:
    """The pages without the lines that stand at the top or at the foot of several of them, whatever their numbers: the
    names of the authors on the left pages, and the title on the right ones. `numbers`: those that are printed on them,
    one beside such a line."""

    def edge(l):
        return l.base < EDGE or l.base > 1 - EDGE

    said = Counter(where for lines in pages for where in {re.sub(r"\d+", "#", l.text) for l in lines if edge(l)})
    running = {
        where
        for where, count in said.items()
        if count >= 3
        and (count > len(pages) / 2 or len(re.findall(r"[^\W\d_]", where)) > 5 and count > 0.05 * len(pages))
    }

    def capitals(l, number):
        return (
            bool(number)
            and l.text.upper() == l.text
            and bool(re.fullmatch(rf"{number}\s+(?:[^\W\d_].{{5,}})|[^\W\d_].{{5,}}\s{number}", l.text))
        )

    return without_heads(
        [
            [l for l in lines if not (edge(l) and (re.sub(r"\d+", "#", l.text) in running or capitals(l, number)))]
            for lines, number in zip(pages, numbers)
        ]
    )


def without_heads(pages: list[list[Line]]) -> list[list[Line]]:
    """The pages without the first line, or the last one, where it stands further from the edge than most running lines
    do, and comes again in the same place, its numbers aside: on three pages at least, each with its own number in it,
    or on most of the left pages, of the right ones, or of all. A line below such a one may be another."""
    while True:
        gone = set()
        for end in (max, min):
            ends: dict[str, list[tuple[int, Line]]] = {}
            for n, lines in enumerate(pages):
                line = end(lines, key=lambda l: l.base, default=None)
                if (
                    line
                    and not 0.2 < line.base < 0.8
                    and len(re.findall(r"[^\W\d_]", line.text)) > 2
                    and not CAPTION.match(line.text)
                ):
                    ends.setdefault(re.sub(r"\d+", "#", line.text), []).append((n, line))
            for alike in ends.values():
                sides = {n % 2 for n, _ in alike}
                among = sum(bool(lines) and n % 2 in sides for n, lines in enumerate(pages))
                if len(alike) > 2 and (
                    2 * len(alike) > among
                    or set.intersection(
                        *({int(number) - n for number in re.findall(r"\d+", line.text)} for n, line in alike)
                    )
                ):
                    gone |= {id(line) for _, line in alike}
        if not gone:
            return pages
        pages = [[line for line in lines if id(line) not in gone] for lines in pages]


def printed_numbers(pdf, raw, pages: list[list[Line]], alone: list[set[int]]) -> list[str]:
    """The number printed on each page: the file's own labels, or the numbers at the top or the bottom of the pages that
    grow by one from page to page; "" where neither says."""
    labels = []
    for n in range(len(pages)):
        size = raw.FPDF_GetPageLabel(pdf, n, None, 0)
        buffer = ctypes.create_string_buffer(max(size, 2))
        raw.FPDF_GetPageLabel(pdf, n, buffer, size)
        labels.append(buffer.raw[: max(0, size - 2)].decode("utf-16-le", "replace").strip())
    seen = [
        numbers
        | {
            int(n)
            for line in lines
            if line.base < EDGE + 0.02 or line.base > 0.98 - EDGE
            for n in re.findall(r"\b\d{1,5}\b", line.text)
        }
        for numbers, lines in zip(alone, pages)
    ]
    offsets = Counter(number - n for n, numbers in enumerate(seen) for number in numbers)
    if offsets:
        offset, times = max(offsets.items(), key=lambda pair: (pair[1], -abs(pair[0] - 1)))
        if times >= max(2, 0.6 * len(pages)):
            return [str(n + offset) if n + offset > 0 else "" for n in range(len(pages))]
    return labels if any(label and label != str(n + 1) for n, label in enumerate(labels)) else [""] * len(pages)
