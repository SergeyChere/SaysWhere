# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The rows of tables."""

from __future__ import annotations

import re
import statistics

from ..reading import CELLS, NOWHERE, Reading
from .joining import joined
from .lines import Line

# and its number, a cell of no table
MARK = re.compile(
    r"(?:[\u2022\u25e6\u25aa\u2023\u25cf\u25a0*\u2013\u2014-]|\(?(?:\d{1,3}|[a-z]|[ivx]{1,4})[.)]|\[\d{1,3}\])", re.I
)
FORMULA_NUMBER = re.compile(r"\(\d+(?:\.\d+)*[a-z]?\)")


def word_width(line: Line, reading: Reading, page: int) -> float:
    """How wide the first word of a line is, in points."""
    word = [reading.places[i] for i in line.at[: len(line.text.split(" ", 1)[0])] if i >= 0]
    return (max(p[3] for p in word) - min(p[1] for p in word)) * reading.pages[page][0] if word else 0.0


def wide_gaps(line: Line, reading: Reading, width: float, least: float) -> list[int]:
    """Where the parts of a line begin that may stand apart, as the cells of a table do: 0, and behind each gap that is
    wider than so many letters are high; not inside brackets."""
    out, edge = [0], None
    for i, place in enumerate(line.at):
        if place >= 0:
            _, left, _, right, _ = reading.places[place]
            if (
                edge is not None
                and (left - edge) * width > least * line.size
                and line.text[i] not in ")]"
                and line.text[:i].rstrip()[-1:] not in tuple("([")
            ):
                out.append(i)
            edge = right
    return out


def pieces(line: Line, starts: list[int], reading: Reading, width: float) -> list[Line]:
    """A line cut at these characters, each piece with its own edges and its own foot: what the file gives as one line
    may be cells of several heights, each set in the middle of its row."""
    out = []
    for a, b in zip(starts, [*starts[1:], len(line.text)]):
        text = line.text[a:b].rstrip()
        at = line.at[a : a + len(text)]
        seen = [reading.places[p] for p in at if p >= 0]
        if seen:
            out.append(
                line._replace(
                    left=min(p[1] for p in seen) * width,
                    right=max(p[3] for p in seen) * width,
                    base=1 - statistics.median_low(p[4] for p in seen),
                    text=text,
                    at=at,
                    apart={},
                )
            )
    return out or [line]


def tables_as_rows(lines: list[Line], reading: Reading, n: int) -> list[Line]:
    """The lines of a page with each row of a table as one line of its own (`apart` holds "row", the head of the table).
    A row is cells that begin at one height, or end there, or have their middles there, one to the right of another,
    whether the file has them as one line with wide gaps or each as a small paragraph; a table is two such rows or more,
    one under another, whose cells stand under one another: by their left edges, their right ones or their middles, two
    at least and not only at the edges of the column."""
    width, height = reading.pages[n]
    # a cell may stand hardly further from the one before it than a word does
    gaps = [wide_gaps(l, reading, width, 0.45) for l in lines]
    parts = [pieces(l, starts, reading, width) for l, starts in zip(lines, gaps)]
    apart = [
        part if len(part) < 2 else pieces(l, wide_gaps(l, reading, width, 0.75), reading, width)
        for l, part in zip(lines, parts)
    ]
    spread = [
        any(two.left - one.right > 1.2 * l.size for one, two in zip(part, part[1:])) for l, part in zip(lines, apart)
    ]
    if not any(spread) and not any(
        abs(a.base - c.base) * height < 1 and c.left > a.right
        for i, a in enumerate(lines)
        for c in lines[i + 2 : i + 9]
    ):
        return lines  # nothing stands beside anything

    def begins(i: int, k: int, cell: float) -> bool:
        """Whether a piece of a line begins a cell. It may as well be a word of the cell before it, where a narrow line
        was filled by setting its words wide: then other lines of that cell, which begin at this edge, run through the
        gap. A cell has others near by that begin right there, or stands under them by its right edge or its middle."""
        one, two, size = parts[i][k - 1], parts[i][k], lines[i].size
        gap, near = two.left - one.right, [j for j in range(max(0, i - 15), min(len(lines), i + 16)) if j != i]
        behind = [p for j in near for q, p in zip(apart[j], apart[j][1:]) if p.left - q.right > 1.2 * size]
        edge = min((lines[j].left for j in near), default=0.0)
        begin = [p.left for p in behind] + [lines[j].left for j in near if lines[j].left > edge + size]
        # a line of the text around is no cell
        wide = 0.7 * max((lines[j].right - lines[j].left for j in near), default=0.0)
        table = [j for j in near if spread[j]] or [i]
        through = sum(
            abs(p.left - cell) < 2 and p.right > two.left - 0.8 * size and p.right - p.left < wide
            for j in near
            if table[0] <= j <= table[-1]
            for p in apart[j]
        )
        few, there = 1 if gap > 1.2 * size else 2, sum(abs(left - two.left) < 2 for left in begin)
        under = sum(abs(p.right - two.right) < 2 or abs(p.left + p.right - two.left - two.right) < 4 for p in behind)
        return (
            there >= few and there > through or not through and gap > 0.75 * size and (under >= few or gap > 4 * size)
        )

    cells_of = []
    for i, (l, starts, part) in enumerate(zip(lines, gaps, parts)):
        kept, cell = [0], part[0].left
        for k in range(1, len(part)) if len(part) == len(starts) else ():
            if begins(i, k, cell):
                kept, cell = [*kept, starts[k]], part[k].left
        cells_of.append(pieces(l, kept, reading, width) if len(kept) < len(part) else part)

    def below(cell: list[Line], p: Line) -> bool:  # the next line of a cell
        return 0 < (cell[-1].base - p.base) * height < 1.7 * p.size and abs(p.left - cell[0].left) < 3 * p.size

    def beside(cells: list, p: Line, j: int) -> bool:
        """Whether a further cell of a row begins with this piece of line j: at the height where another one begins, or
        so that it ends where that one ends, or has its middle there."""
        whole = [p]
        for new in cells_of[j + 1 : j + 12]:
            if not below(whole, new[0]):
                break
            whole.append(new[0])
            if len(new) > 1:
                break

        def same(a, b):
            return abs(a - b) * height < 0.3 * p.size

        return p.left > cells[-1][0].left + p.size and any(
            same(cell[0].base, p.base)
            or len(cell) + len(whole) > 2
            and (
                same(cell[-1].base, whole[-1].base)
                or same(cell[0].base + cell[-1].base, whole[0].base + whole[-1].base)
            )
            for cell in cells
        )

    rows, i = [], 0  # of each: its first line, the one after its last, its cells, each a list of lines
    while i < len(lines):
        cells, j = [[p] for p in cells_of[i]], i + 1
        while j < len(lines):
            new = cells_of[j]
            # not the next row of a table set line by line
            alone = len(cells) > 1 or len(new) == 1 or abs(new[0].base - new[1].base) * height > 0.2 * new[0].size
            if alone and below(cells[-1], new[0]):
                cells[-1].append(new[0])
                new = new[1:]
            elif not beside(cells, new[0], j):
                break
            cells += [[p] for p in new]
            j += 1
        rows.append((i, j, cells))
        i = j

    def is_row(cells: list) -> bool:  # and no formula with its number, nor a point of a list behind its mark
        return (
            1 < len(cells)
            and max(map(len, cells)) <= 12
            and not FORMULA_NUMBER.fullmatch(cells[-1][0].text)
            and not (len(cells) == 2 and MARK.fullmatch(cells[0][0].text))
        )

    def stand(cells: list) -> list[tuple]:
        edges = [(min(p.left for p in cell), max(p.right for p in cell)) for cell in cells]
        return [(left, right, (left + right) / 2, k > 0, k < len(edges) - 1) for k, (left, right) in enumerate(edges)]

    def alike(one: list, two: list) -> bool:
        shared = inner = 0
        for left, right, middle, after, before in stand(two):
            for a, b, m, _, _ in stand(one):
                same = (abs(left - a) < 3, abs(right - b) < 3, abs(middle - m) < 3)
                if any(same):
                    shared, inner = (
                        shared + 1,
                        inner + (same[0] and after or same[1] and before or same[2] and (after or before)),
                    )
                    break
        return shared >= 2 and inner >= 1

    def words(cells: list) -> bool:  # two columns of a text, which some files hold line by line
        return len(cells) == 2 and all(len(cell) == 1 and len(cell[0].text.split()) > 5 for cell in cells)

    def clear(cells: list) -> bool:  # its cells stand further apart than the words of a line set to a width ever do
        return any(
            min(p.left for p in two) - max(p.right for p in one) > 1.2 * two[0].size
            for one, two in zip(cells, cells[1:])
        )

    def told(cells: list) -> tuple[str, list]:
        text, at = "", []
        for cell in cells:
            whole = ("", [])
            for p in cell:
                whole = joined(whole, (p.text, p.at))
            text, at = (
                (text + CELLS + whole[0], [*at, *[NOWHERE] * len(CELLS), *whole[1]])
                if text
                else (whole[0], list(whole[1]))
            )
        return text, at

    def under(one: tuple, two: tuple, far: float) -> bool:  # not further than so many letters are high
        return (
            0
            < (min(p.base for cell in one[2] for p in cell) - max(p.base for cell in two[2] for p in cell)) * height
            < far * lines[two[0]].size
        )

    out, k = [], 0
    # the head of the table before, and where its rows end: a line across it may part a table into groups
    before = ("", 0)
    while k < len(rows):
        end = k
        while (
            end < len(rows)
            and is_row(rows[end][2])
            and (end == k or under(rows[end - 1], rows[end], 4.5) and alike(rows[end - 1][2], rows[end][2]))
        ):
            end += 1
        if (
            end - k < 2
            or sum(words(cells) for _, _, cells in rows[k:end]) > 0.6 * (end - k)
            or 2 * sum(clear(cells) for _, _, cells in rows[k:end]) < end - k
        ):
            out += lines[rows[k][0] : rows[k][1]]
            k += 1
            continue
        goes_on = (
            0 < k - before[1] < 3
            and before[1] > 0
            and under(rows[before[1] - 1], rows[k], 9)
            and alike(rows[before[1] - 1][2], rows[k][2])
        )
        first = (
            None
            if goes_on
            else rows[k - 1]
            if k and is_row(rows[k - 1][2]) and under(rows[k - 1], rows[k], 4.5)
            else rows[k]
        )
        # of a head whose cells stand otherwise than the rows, or of the first row
        head = before[0] if goes_on else told(first[2])[0]
        head = "" if re.search(r"\b(?:19|20)\d\d\b|\[\d", head) else head
        for a, _, cells in rows[k:end]:
            text, at = told(cells)
            out.append(
                lines[a]._replace(
                    text=text,
                    at=at,
                    right=max(p.right for cell in cells for p in cell),
                    apart={"row": head if goes_on or cells is not first[2] else ""},
                )
            )
        before, k = (head, end), end
    return out
