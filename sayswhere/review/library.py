# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The sources of a manuscript, and what is told of each."""

from __future__ import annotations

import hashlib
from collections.abc import Iterator

from ..catalogues import Record, words
from ..references import Neighbour, doubted, link_of, signed, with_neighbours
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
        """What is known of a source; and if no service has it, which of the others cite it as well."""
        return with_neighbours(self.shelf.item(key), self.entry(key), self._others(key))

    def _others(self, key: str) -> Iterator[Neighbour]:
        """The sources that have their own lists of references, from the first to the last."""
        for other, one in self.sources.items():
            if other != key and (listed := self.shelf.item(other).get("cites_words")):
                yield Neighbour(_called(one), self.entry(other), listed)

    def doubts(self, key: str) -> tuple[list[str], list[str]]:
        """What is wrong with a reference, and what it has a little otherwise; and with which other one of the list it
        may be mixed up."""
        others = ((_called(one), self.item(k), self.entry(k)) for k, one in self.sources.items() if k != key)
        return doubted(self.item(key), self.entry(key), others)

    def missing(self) -> dict:
        """The works that several of these cite and the manuscript does not, and how many of these have their own lists
        of references at Crossref. The names of the works are asked for there."""
        items = {key: self.item(key) for key in self.sources}
        lists = {key: item["cites"] for key, item in items.items() if item.get("cites")}
        own = {(item.get("ids") or {}).get("doi", "") for item in items.values()}
        if not lists or not self.shelf.reader:
            return {"lists": len(lists), "works": []}
        found = self.shelf.reader.finder.works.missing.of(lists, own, [*self.texts().values()])
        return {"lists": len(lists), "works": [_of_work(one["work"], one["by"]) for one in found]}

    def called(self, key: str) -> str:
        """The title of a work whose entry does not give it, or what the person has typed in its place, a DOI, say: it
        may be mistyped. "" for one that stands there, and for one that is told as the title of another work."""
        item = self.item(key)
        if key in self.shelf.given or item.get("other"):
            return ""
        title = item.get("title") or ""
        return title if 2 * len(words(title) & words(self.entry(key))) < len(words(title)) else ""


def _of_work(work: Record, by: list[str]) -> dict:
    """`by`: the sources that cite it."""
    journal, link = work["journal"].split(" | ")[0], link_of(work["ids"])
    said = {"people": signed(work["people"]), "journal": journal, "link": link, "by": by}
    return {"title": work["title"], "year": work["year"], **said}


def _called(source: dict) -> str:
    return f"[{source['label']}]" if source.get("label") else f"\u201c{short(source['text'], 80)}\u201d"
