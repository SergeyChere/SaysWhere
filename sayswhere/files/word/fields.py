# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The fields of a Word file: what programs have written into it beside its text."""

from __future__ import annotations

import re
from dataclasses import dataclass

from ..reading import Reading
from .managers import sources_of_field

LIST = re.compile(r"ZOTERO_BIBL|CSL_BIBLIOGRAPHY|EN\.REFLIST")  # so the programs mark their lists of references


@dataclass
class Field:
    start: int  # where its text begins
    says: str = ""
    data: str = ""
    is_list: bool = False


class Fields:
    """The fields that are open, one inside another."""

    def __init__(self, reading: Reading):
        self.reading = reading
        self.open: list[Field] = []

    def begin(self, start: int, says: str = "", data: str = "") -> None:
        self.open.append(Field(start, says, data))

    def add(self, said: str) -> None:
        if self.open:
            self.open[-1].says += said

    def separate(self, start: int) -> None:
        """What the field says is at its end, and its text begins."""
        if self.open:
            self.open[-1].start = start
            self.open[-1].is_list = bool(LIST.search(self.open[-1].says))

    def is_in_a_list(self) -> bool:
        return any(field.is_list for field in self.open)

    def end(self, at: int) -> None:
        """A citation of a reference manager gives its sources, and its list of references its place."""
        if not self.open:
            return
        done = self.open.pop()
        around = self.open[-1] if self.open else None
        if done.is_list:
            self.reading.listed = (done.start, at)
        elif done.start < at:
            if sources := sources_of_field(done.says, done.data):
                self.reading.links.append((done.start, at, sources))
        elif around and not around.says.strip():
            around.says = done.says
        if around and done.data and not around.data:
            around.data = done.data  # EndNote keeps the data in a field inside its citation
