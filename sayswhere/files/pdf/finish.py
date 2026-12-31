# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Paragraphs and footnotes written into a reading."""

from __future__ import annotations

import re
from collections import Counter

from ..reading import ABOVE, NOWHERE, ROW, Reading
from .joining import settled
from .lines import Line
from .links import covered
from .paragraphs import Piece


def into_reading(
    reading: Reading, pieces: list[Piece], notes: list[tuple[str, Piece, int]], links: list, pages: list[list[Line]]
) -> Reading:
    """`notes`: each with its label and its page; `pages`: all lines, by which the hyphens at their ends are judged."""
    inside = " ".join(line.text for lines in pages for line in lines).lower()
    said = Counter(re.findall(r"[^\W\d_]+-[^\W\d_]+", inside)), Counter(re.findall(r"[^\W\d_]+", inside))
    at = _paragraphs(reading, _trimmed(pieces), said)
    at = _notes(reading, notes, said, at)
    reading.at = at[: len(reading.text)]
    _marks(reading)
    reading.links = covered(reading, links)
    return reading


def _trimmed(pieces: list[Piece]) -> list[Piece]:
    """The paragraphs without the empty ones at the beginning and at the end."""
    full = [n for n, (text, _) in enumerate(pieces) if text]
    return pieces[full[0] : full[-1] + 1] if full else []


def _paragraphs(reading: Reading, pieces: list[Piece], said: tuple[Counter, Counter]) -> list:
    text, at = [], []
    for piece in pieces:
        paragraph, where = settled(*piece, *said)
        if paragraph[:1] == ROW:
            _, head, paragraph = paragraph.split(ROW, 2)
            where = where[len(where) - len(paragraph) :]
            reading.rows[len(at)] = (len(at) + len(paragraph), head)
        text.append(paragraph)
        at += where + [NOWHERE]
    reading.text = "\n".join(text).replace("\x02", "-")
    reading.end = len(reading.text)
    return at


def _notes(reading: Reading, notes: list[tuple[str, Piece, int]], said: tuple[Counter, Counter], at: list) -> list:
    for label, piece, page in notes:
        paragraph, where = settled(*piece, *said)
        start = len(reading.text) + 1
        reading.notes.append((start, start + len(paragraph), label, page))
        reading.text += "\n" + paragraph
        at += where + [NOWHERE]
    return at


def _marks(reading: Reading) -> None:
    """The raised numbers of the text, and which of them is the mark of a footnote on its page."""
    text = reading.text
    reading.raised = [m.span() for m in re.finditer(r"\[[^\]\n]*\]", text) if reading.at[m.start()] == ABOVE]
    by_page = {(page, label): k for k, (_, _, label, page) in enumerate(reading.notes)}
    for a, b in reading.raised:
        note = by_page.get((reading.page_of(a), text[a + 1 : b - 1])) if a < reading.end else None
        if note is not None:
            reading.marks.append((a, b, note))
