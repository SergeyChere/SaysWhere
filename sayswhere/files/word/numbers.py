# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The numbers that Word itself counts for the paragraphs of its lists: they are nowhere in the text."""

from __future__ import annotations

from collections import Counter

from .names import W
from .parts import Parts


class Numbers:
    def __init__(self, parts: Parts):
        self.starts = self._first_numbers(parts.part("numbering"))
        self.styles = self._lists_of_styles(parts.part("styles"))
        self.counted: Counter = Counter()

    def of(self, paragraph) -> int | None:
        """The number of the next paragraph; None if it is in no list that counts in digits."""
        own, style = paragraph.find(f"{W}pPr/{W}numPr/{W}numId"), paragraph.find(f"{W}pPr/{W}pStyle")
        which = own.get(W + "val") if own is not None else ""
        if own is None and style is not None:
            which = self.styles.get(style.get(W + "val"), "")
        if which not in self.starts:
            return None
        self.counted[which] += 1
        return self.starts[which] + self.counted[which] - 1

    @staticmethod
    def _first_numbers(numbering) -> dict[str, int]:
        """The lists that are numbered in digits, each with its first number."""
        levels = {one.get(W + "abstractNumId"): one.find(W + "lvl") for one in numbering.iter(W + "abstractNum")}
        out = {}
        for one in numbering.iter(W + "num"):
            kind = one.find(W + "abstractNumId")
            level = levels.get(kind.get(W + "val")) if kind is not None else None
            form = level.find(W + "numFmt") if level is not None else None
            if level is not None and (form is None or form.get(W + "val") == "decimal"):
                start = level.find(W + "start")
                first = start.get(W + "val", "") if start is not None else ""
                out[one.get(W + "numId")] = int(first) if first.isdecimal() else 1
        return out

    @staticmethod
    def _lists_of_styles(styles) -> dict[str, str]:
        """The list to which a style of paragraphs belongs."""
        numbers = {one.get(W + "styleId"): one.find(f"{W}pPr/{W}numPr/{W}numId") for one in styles.iter(W + "style")}
        return {style: number.get(W + "val") for style, number in numbers.items() if number is not None}
