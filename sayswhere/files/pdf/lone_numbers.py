# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The numbers that stand alone on a page."""

from __future__ import annotations

import re

from .lines import Line

# the number of a page, on a line of its own, or between dashes
PAGE = re.compile(r"([\u2013\u2014-]?)\s?(\d{1,5})\s?\1")
GOES_ON = re.compile(r"[^\W\d_]{4}.*[,\-\u2010-\u2013\u00ad\x02]$")  # a line that a number may end


def without_lone_numbers(lines: list[Line], height: float) -> list[Line]:
    """The lines of a page without the numbers of pages and of a margin's lines."""
    lines = [line for line in lines if _is_inside(line) or not PAGE.fullmatch(line.text)]
    lone = [line for line in lines if re.fullmatch(r"\d{1,5}", line.text)]
    if not lone:
        return lines
    others = [line for line in lines if line not in lone]
    cells = _without_columns([line for line in lone if _is_a_cell(line, others, height)])
    return [line for line in lines if line not in lone or line in cells or _ends_another(line, others, height)]


def _is_inside(line: Line) -> bool:
    return 0.1 < line.base < 0.9


def _is_a_cell(line: Line, others: list[Line], height: float) -> bool:
    """Whether words stand to the left of a number at its height: it is the last cell of a table's row."""
    return _is_inside(line) and any(
        one.right < line.left and abs(one.base - line.base) * height < 0.3 * line.size for one in others
    )


def _without_columns(cells: list[Line]) -> list[Line]:
    """The numbers that do not stand in a column which counts, by their left edges, or by their right ones."""
    for side, edge in {(side, round(line[side])) for line in cells for side in (0, 1)}:
        column = sorted((line for line in cells if abs(line[side] - edge) < 2), key=lambda line: -line.base)
        steps = {int(two.text) - int(one.text) for one, two in zip(column, column[1:])}
        if len(column) > 2 and len(steps) == 1 and min(steps) > 0:
            cells = [line for line in cells if line not in column]
    return cells


def _ends_another(line: Line, others: list[Line], height: float) -> bool:
    """Whether a number ends the line above it: "ApJ, 704," and "1387" below, or "10.2308/accr-"."""
    return _is_inside(line) and any(
        0.9 < (one.base - line.base) * height / line.size < 1.6 and -1 < line.left - one.left < 2 * line.size
        for one in others
        if GOES_ON.search(one.text)
    )
