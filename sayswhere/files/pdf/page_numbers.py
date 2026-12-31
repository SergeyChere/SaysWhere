# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The numbers that are printed on the pages."""

from __future__ import annotations

import ctypes
import re
from collections import Counter

from .lines import Line
from .running_lines import EDGE


def printed_numbers(pdf, raw, pages: list[list[Line]], alone: list[set[int]]) -> list[str]:
    """The number of each page, "" where none is known: the numbers at the top or the bottom that grow by one from page
    to page, or the file's own labels. `alone`: of each page, the numbers that stand on a line of their own."""
    seen = [numbers | _at_the_edges(lines) for numbers, lines in zip(alone, pages)]
    offsets = Counter(number - n for n, numbers in enumerate(seen) for number in numbers)
    if offsets:
        offset, times = max(offsets.items(), key=lambda pair: (pair[1], -abs(pair[0] - 1)))
        if times >= max(2, 0.6 * len(pages)):
            return [str(n + offset) if n + offset > 0 else "" for n in range(len(pages))]
    labels = [_label(pdf, raw, n) for n in range(len(pages))]
    return labels if any(label and label != str(n + 1) for n, label in enumerate(labels)) else [""] * len(pages)


def _at_the_edges(lines: list[Line]) -> set[int]:
    edge = EDGE + 0.02
    said = [line.text for line in lines if line.base < edge or line.base > 0.98 - EDGE]
    return {int(number) for text in said for number in re.findall(r"\b\d{1,5}\b", text)}


def _label(pdf, raw, n: int) -> str:
    size = raw.FPDF_GetPageLabel(pdf, n, None, 0)
    buffer = ctypes.create_string_buffer(max(size, 2))
    raw.FPDF_GetPageLabel(pdf, n, buffer, size)
    return buffer.raw[: max(0, size - 2)].decode("utf-16-le", "replace").strip()
