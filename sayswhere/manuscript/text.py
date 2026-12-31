# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The text of a manuscript, line by line."""

from __future__ import annotations

from ..files import Reading

SPEAKS = 15  # small words in a paragraph that says something: a title, an address and a list of authors have fewer


class Manuscript:
    """The text, and which parts of it are not the author's own words: his list of references, and his notes."""

    def __init__(self, reading: Reading):
        self.reading, self.text, self.end = reading, reading.text, reading.end
        self.lines: list[tuple[int, str]] = []  # each with the place where it begins
        at = 0
        for line in self.text[: self.end].split("\n"):
            self.lines.append((at, line))
            at += len(line) + 1
        self.apart: list[tuple[int, int]] = []

    def is_apart(self, at: int) -> bool:
        return any(a <= at < b for a, b in self.apart)

    @property
    def body(self) -> list[tuple[int, str]]:
        """The lines of the author's own words."""
        return [(start, line) for start, line in self.lines if not self.is_apart(start)]

    def line_at(self, start: int) -> str:
        """The rest of a line."""
        return self.text[start:].split("\n", 1)[0]

    def begins(self) -> int:
        """Where the text begins, after its title, its authors and their addresses."""
        for start, line in self.lines:
            if line.rstrip().endswith((".", ":", "?", "!")) and sum(w[0].islower() for w in line.split()) >= SPEAKS:
                return start
        return self.end
