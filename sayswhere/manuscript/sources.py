# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The sources of a manuscript: the entries of its lists of references, and what it describes in other places."""

from __future__ import annotations

import re
from typing import NamedTuple

from ..references import identifiers
from ..text import plainly
from .entry import Entry
from .patterns import NUMBERED

LONG_TITLE = 12  # letters: a longer one is that of one work


class PartList(NamedTuple):
    """The list of one part of the text: where it ends, its labels, "12" or "smi20", each with the number of its
    source, and its sources."""

    end: int
    labels: dict[str, int]
    sources: range


class Sources:
    """`all`: the entries first, then the others; a citation knows them by their numbers there. `entries`: the same
    ones, as a citation by author and year looks for them. `labels` and `near` belong to the part of the text that is
    read (`turn_to`)."""

    def __init__(self) -> None:
        self.all: list[dict] = []
        self.entries: list[Entry] = []
        self.lists: list[PartList] = []
        self.labels: dict[str, int] = {}
        self.near = range(0)

    @property
    def are_listed(self) -> bool:
        return bool(self.lists)

    def add_list(self, end: int, labels: dict[str, int], entries: list[dict]) -> None:
        self.lists.append(PartList(end, labels, range(len(self.all), len(self.all) + len(entries))))
        self.all += entries
        self.entries += [Entry(one["text"]) for one in entries]
        self.labels = self._labels_of_all()

    def _labels_of_all(self) -> dict[str, int]:
        return {label: n for one in reversed(self.lists) for label, n in one.labels.items()}

    def turn_to(self, start: int) -> None:
        """The list that this place of the text goes by: a list stands after its text, so it is the next one; a number
        or a name that it does not have is looked for in the others."""
        if self.lists:
            own = next((one for one in self.lists if one.end > start), self.lists[-1])
            self.near, self.labels = own.sources, {**self._labels_of_all(), **own.labels}

    def add(self, text: str, **more) -> int:
        """A source that no list holds, by its number; one described before in the same words is the same source."""
        text = " ".join(text.split())
        for n in range(len(self.entries), len(self.all)):
            if self.all[n]["text"] == text:
                self.all[n].update(more)
                return n
        self.all.append({"text": text, "label": "", "listed": False, "ids": identifiers(text), **more})
        return len(self.all) - 1

    def at_address(self, address: str) -> int:
        """The entry with an address or a number, that of a preprint in any of its versions; a source of its own where
        none has it."""
        ids = identifiers(address)
        for n, one in enumerate(self.all):
            if any(one["ids"].get(kind) == number for kind, number in ids.items()):
                return n
            if not ids and _holds_address(one["text"], address):
                return n
        return self.add(address)

    def of_field(self, one: dict) -> int:
        """A source of a reference manager: the entry of the list with its DOI or its title, or the source as it is."""
        title = _only_words(one["title"])
        for n, entry in enumerate(self.entries):
            if one["doi"] and self.all[n]["ids"].get("doi") == one["doi"]:
                return n
            if len(title) > LONG_TITLE and title in _only_words(entry.text):
                return n
        return self.add(one["text"], managed=True)

    def with_title(self, title: str) -> int | None:
        title = _only_words(title)
        return next((n for n, one in enumerate(self.entries) if f" {title} " in f" {_only_words(one.text)} "), None)


def _only_words(text: str) -> str:
    return " ".join(re.findall(r"\w+", plainly(text)))


def _holds_address(entry: str, address: str) -> bool:
    if not NUMBERED.fullmatch(address):
        return address.rstrip("/") in entry
    number = re.sub(r"(?<=\d)v\d+$", "", _without_spaces(address.rstrip("/")))
    return bool(re.search(re.escape(number) + r"(?!\d)", _without_spaces(entry)))


def _without_spaces(text: str) -> str:
    """The number of a preprint may be cut in two by the end of a line."""
    return re.sub(r"(xiv:)\s+", r"\1", text, flags=re.I).lower()
