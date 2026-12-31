# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Footnotes."""

from __future__ import annotations

import re

from ..reading import ABOVE
from .joining import joined
from .lines import Line

ENDS = ".!?:;\u2026\"'\u201d\u00bb)]"  # how a finished paragraph ends
NOTE = re.compile(r"^\s*(?:\[(\d{1,3})\]|(\d{1,3})[.)]?(?=\s|[^\W\d_])|([*\u2020\u2021\u00a7\u00b6]{1,3}))\s*")


def footnotes(lines: list[Line], body: float, last: int | None = None) -> tuple[list[Line], list[tuple[str, tuple]]]:
    """A page's lines without its footnotes, and the footnotes, each with its label: lines smaller than the text's at
    the foot of a column, the first of them beginning with a mark. A number in brackets of the file's own begins an
    entry of a list and no footnote, and neither does a number with which a line of a paragraph happens to begin. Beside
    a list, whose entries look much the same, only the footnote after the `last` one counts, or one in smaller letters
    than the list."""
    rest: list[Line] = []
    notes: list[tuple[str, tuple]] = []
    i = 0
    while i < len(lines):
        first = lines[i]
        mark = NOTE.match(first.text)
        if mark and (
            mark[1]
            and first.at[0] != ABOVE
            or last is not None
            and (first.at[0] != ABOVE or mark[1] != str(last + 1) and first.size > 0.95 * lines[1].size)
        ):
            mark = None
        if (
            mark
            and mark[2]
            and i
            and lines[i - 1].text[-1:] not in ENDS
            and abs(lines[i - 1].size - first.size) < 0.05 * first.size
            and abs(lines[i - 1].left - first.left) < 40
        ):
            steps = [
                one.base - two.base
                for one, two in (
                    *zip(lines[i : i + 1], lines[i + 1 : i + 2]),
                    *zip(lines[max(0, i - 2) : i - 1], lines[i - 1 : i]),
                )
            ]
            if 0 < lines[i - 1].base - first.base < 1.3 * next((step for step in steps if step > 0), 0.0):
                # a paragraph in small type goes on: "this takes 12 minutes, about | 6 seconds for every bird"
                mark = None
        j = i + 1
        while j < len(lines) and lines[j].size < 0.95 * body and lines[j].base < lines[j - 1].base + 0.002:
            j += 1
        under = [
            l
            for l in lines[j:]
            if l.base < first.base and l.left < first.right and l.right > first.left and l.size >= 0.95 * body
        ]
        if mark and first.size < 0.95 * body and first.base < 0.5 and not under and len(first.text) > mark.end():
            for line in lines[i:j]:
                mark = NOTE.match(line.text)
                label = next(filter(None, mark.groups()), "") if mark else ""
                if (
                    label
                    and len(line.text) > mark.end()
                    and (
                        line is first
                        or not label.isdecimal()
                        or not notes[-1][0].isdecimal()
                        or int(label) == int(notes[-1][0]) + 1
                    )
                ):
                    notes.append((label, (line.text[mark.end() :], line.at[mark.end() :])))
                else:
                    notes[-1] = (notes[-1][0], joined(notes[-1][1], (line.text, line.at)))
            i = j
        else:
            rest.append(first)
            i += 1
    return rest, notes
