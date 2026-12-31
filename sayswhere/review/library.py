# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The sources of a manuscript, and what is told of each."""

from __future__ import annotations

import hashlib

from ..catalogues import words
from ..references import mixed_up, slips, wrong_with
from ..text import short
from .answers import fingerprint
from .choices import Choices
from .paper import Paper
from .shelf import Shelf


class Library:
    """`sources`: the entries of the list, and what the person named beside them, each by its key."""

    def __init__(self, paper: Paper, choices: Choices, shelf: Shelf):
        self.choices, self.shelf = choices, shelf
        self.sources: dict[str, dict] = {**choices.sources, **dict(zip(paper.entries, paper.parsed["sources"]))}

    def add(self, source: dict, data: bytes = b"") -> str:
        """A source that the person named, or gave as a file."""
        key = fingerprint("mine", source["text"], hashlib.sha256(data).hexdigest())
        self.sources[key] = self.choices.sources[key] = source
        return key

    def texts(self) -> dict[str, str]:
        return {key: one["text"] for key, one in self.sources.items()}

    def to_read(self, key: str) -> dict | None:
        """What is looked up for a source: what the person has said that it is, else what the manuscript has; None for
        a file."""
        if self.sources[key].get("file"):
            return None
        source = self.choices.works.get(key) or self.sources[key]
        return {**source, "agreed": source.get("agreed") or key in self.choices.agreed}

    def entry(self, key: str) -> str:
        """The words of a reference: what the person has said that it is, else what the manuscript has."""
        return self.choices.works.get(key, self.sources[key]).get("text", "")

    def item(self, key: str) -> dict:
        return self.shelf.item(key)

    def doubts(self, key: str) -> tuple[list[str], list[str]]:
        """What is wrong with a reference, and what it has a little otherwise; and with which other one of the list it
        may be mixed up."""
        item, entry = self.item(key), self.entry(key)
        wrong, small = wrong_with(item, entry), slips(item, entry)
        if wrong or small:
            others = [(_called(one), self.item(k), self.entry(k)) for k, one in self.sources.items() if k != key]
            if said := mixed_up(item, entry, others):
                (wrong or small).append(said[0].upper() + said[1:] if wrong else said)
        return wrong, small

    def called(self, key: str) -> str:
        """The title of a work whose entry does not give it, or what the person has typed in its place, a DOI, say: it
        may be mistyped. "" for one that stands there, and for one that is told as the title of another work."""
        item = self.item(key)
        if key in self.shelf.given or item.get("other"):
            return ""
        title = item.get("title") or ""
        return title if 2 * len(words(title) & words(self.entry(key))) < len(words(title)) else ""


def _called(source: dict) -> str:
    return f"[{source['label']}]" if source.get("label") else f"\u201c{short(source['text'], 80)}\u201d"
