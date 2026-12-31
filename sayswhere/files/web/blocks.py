# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The text of a page as it comes, block after block."""

from __future__ import annotations

import re

from ...text import GAP, REF

# a block of fewer words, more of whose letters are links to other pages, is a menu (Kohlschuetter and others, 2010)
LINKED, FEW = 0.6, 25
OF_A_LIST = re.compile(r"\b(?:1[89]|20)\d\d\b|\b10\.\d{4,}/|https?://")  # a year, a DOI or an address


class Blocks:
    def __init__(self) -> None:
        self.parts: list[str] = []
        self.start = 0  # where the open block began
        self.linked = 0  # how many of its letters are in links to other pages
        self.listed: int | None = None  # where the part under a heading "References" began

    def add(self, text: str, is_linked: bool = False) -> None:
        self.parts.append(text)
        self.linked += len(re.sub(r"\s", "", text)) * is_linked

    def end(self, is_heading: bool = False) -> str:
        """A block ends: a menu goes, with every other short one that is hardly more than links. Gives its words."""
        said = "".join(self.parts[self.start :])
        letters = len(re.sub(r"\s", "", said))
        if letters and not is_heading and self.linked > LINKED * letters and len(said.split()) < FEW:
            del self.parts[self.start :]
        self.parts.append("\n\n")
        self.linked, self.start = 0, len(self.parts)
        return said

    def begin_list(self) -> None:
        self.listed = len(self.parts)

    def end_list(self) -> None:
        """What stood under a heading "References" goes when the next heading comes, or the end, if most of its pieces
        are entries of a list. An appendix behind it stays."""
        if self.listed is not None:
            text = "".join(self.parts[self.listed :])
            pieces = [piece for piece in text.split("\n\n") if piece.strip(f" \n{GAP}{REF}")]
            if 2 * sum(bool(OF_A_LIST.search(piece)) for piece in pieces) > len(pieces):
                del self.parts[self.listed :]
                self.start = len(self.parts)
        self.listed = None
