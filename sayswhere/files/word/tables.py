# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The paragraphs that stand in the tables of a Word file."""

from __future__ import annotations

from typing import NamedTuple

from ..reading import CELLS
from .names import W


class Cell(NamedTuple):
    """How a paragraph stands in a table."""

    parted: str  # what parts it from the paragraph before
    row: list[int] = []  # of the first paragraph of a row, all paragraphs of the row, by their ids
    head: list[int] = []  # and those of the first row of the table


def cells_of(root) -> dict[int, Cell]:
    """The paragraphs that stand in tables, by their ids. A table of one column is a frame around text."""
    out: dict[int, Cell] = {}
    for table in root.iter(W + "tbl"):
        rows = [[list(cell.iter(W + "p")) for cell in row.findall(W + "tc")] for row in table.findall(W + "tr")]
        if any(len(row) > 1 for row in rows):
            head = _ids(rows[0]) if len(rows[0]) > 1 else []
            for row in rows:
                out.update(_cells(row, head))
    return out


def _ids(row: list[list]) -> list[int]:
    return [id(paragraph) for cell in row for paragraph in cell]


def _cells(row: list[list], head: list[int]) -> dict[int, Cell]:
    whole, out = _ids(row), {}
    for cell in row:
        for k, paragraph in enumerate(cell):
            first = id(paragraph) == whole[0]
            out[id(paragraph)] = Cell("\n", whole, head) if first else Cell(" " if k else CELLS, [], head)
    return out
