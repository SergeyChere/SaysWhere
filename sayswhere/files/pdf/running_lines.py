# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The lines that stand at the top or at the foot of page after page."""

from __future__ import annotations

import re
from collections import Counter

from .lines import Line

EDGE = 0.08  # the share of a page's height, at its top and at its bottom, where running lines stand
CAPTION = re.compile(r"(?:Figure|Fig\.|Table|Scheme|Box|Рисунок|Рис\.|Таблица|Appendix)\s*[A-Z]?\d+\s*[.:|]")
Ends = dict[str, list[tuple[int, Line]]]  # the words of a line -> the pages that end with such a one


def without_running_lines(pages: list[list[Line]], numbers: list[str]) -> list[list[Line]]:
    """The pages without the names of the authors, the title of the paper and the like. `numbers`: those that are
    printed on them."""
    said = Counter(where for lines in pages for where in {_words(line) for line in lines if _is_at_the_edge(line)})
    running = {where for where, count in said.items() if _runs(where, count, len(pages))}

    def is_running(line: Line, number: str) -> bool:
        return _is_at_the_edge(line) and (_words(line) in running or _is_in_capitals(line, number))

    kept = [[line for line in lines if not is_running(line, number)] for lines, number in zip(pages, numbers)]
    return without_heads(kept)


def _words(line: Line) -> str:
    """What a line says, whatever its numbers."""
    return re.sub(r"\d+", "#", line.text)


def _is_at_the_edge(line: Line) -> bool:
    return line.base < EDGE or line.base > 1 - EDGE


def _runs(where: str, count: int, pages: int) -> bool:
    often = len(re.findall(r"[^\W\d_]", where)) > 5 and count > 0.05 * pages
    return count >= 3 and (count > pages / 2 or often)


def _is_in_capitals(line: Line, number: str) -> bool:
    """Whether a line is in capitals and has the number of the page beside it."""
    beside = rf"{number}\s+(?:[^\W\d_].{{5,}})|[^\W\d_].{{5,}}\s{number}"
    return bool(number) and line.text.upper() == line.text and bool(re.fullmatch(beside, line.text))


def without_heads(pages: list[list[Line]]) -> list[list[Line]]:
    """The pages without the first line, or the last one, where it stands further from the edge than most running lines
    do, and comes again in the same place. A line below such a one may be another."""
    while True:
        gone = {
            id(line)
            for end in (max, min)
            for alike in _ends(pages, end).values()
            if _is_a_head(alike, pages)
            for _, line in alike
        }
        if not gone:
            return pages
        pages = [[line for line in lines if id(line) not in gone] for lines in pages]


def _ends(pages: list[list[Line]], end) -> Ends:
    """The first lines of the pages, or the last ones, by their words."""
    out: Ends = {}
    for n, lines in enumerate(pages):
        line = end(lines, key=lambda one: one.base, default=None)
        if line is None or 0.2 < line.base < 0.8 or CAPTION.match(line.text):
            continue
        if len(re.findall(r"[^\W\d_]", line.text)) > 2:
            out.setdefault(_words(line), []).append((n, line))
    return out


def _is_a_head(alike: list[tuple[int, Line]], pages: list[list[Line]]) -> bool:
    """Whether such lines stand on three pages at least, each with its own number in it, or on most of the left pages,
    of the right ones, or of all."""
    if len(alike) < 3:
        return False
    sides = {n % 2 for n, _ in alike}
    among = sum(bool(lines) and n % 2 in sides for n, lines in enumerate(pages))
    steps = [{int(number) - n for number in re.findall(r"\d+", line.text)} for n, line in alike]
    return 2 * len(alike) > among or bool(set.intersection(*steps))
