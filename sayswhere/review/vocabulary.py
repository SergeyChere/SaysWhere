# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The words of the sources of a manuscript, by which a phrase and a source are compared."""

from __future__ import annotations

from typing import NamedTuple

from ..text import keys, language, shares
from .checks import Checks
from .hints import BEGINNING, far
from .library import Library
from .paper import BEGINNING as TELLS_LANGUAGE
from .paper import Paper


class Words(NamedTuple):
    """Of the beginning of a source, which names its subject, and of the whole, if it was read whole."""

    beginning: set[str]
    whole: set[str]


class Vocabulary:
    def __init__(self, paper: Paper, checks: Checks, library: Library):
        self.paper, self.checks, self.library = paper, checks, library
        self.kept: dict[str, tuple[str, Words | None]] = {}  # with the fingerprint of the text that they are from

    def apart(self, i: int, key: str) -> list[int]:
        """Whether a source may be about something else than a phrase that cites it: how many of the other sources read
        share more words with the phrase, and of how many; [] if it need not be. The phrase's other sources are left
        out, and so is every source in another language than the manuscript's, which shares no words with it whatever it
        says."""
        return far(keys(self.paper.claims[i]), self._beside(i, key), key)

    def common(self, i: int, key: str) -> dict[str, float]:
        """Which share of the other sources that were read whole has each word of a phrase."""
        others = [words.whole for one, words in self._beside(i, key).items() if words.whole and one != key]
        return shares(keys(self.paper.claims[i]), others)

    def _beside(self, i: int, key: str) -> dict[str, Words]:
        """The words of a source and of all others that have been read, but for those that the phrase cites as well."""
        cited = {one["source"] for one in self.checks.of(i)} - {key}
        found = {one: self._words(one) for one in dict.fromkeys([key, *self.paper.entries]) if one not in cited}
        return {one: words for one, words in found.items() if words}

    def _words(self, key: str) -> Words | None:
        """None of one that was not read, or is in another language than the manuscript's."""
        item = self.library.item(key)
        if item.get("outcome") != "read":
            return None
        known, words = self.kept.get(key, ("", None))
        if known != item["sha256"]:
            words = self._read(item)
            self.kept[key] = item["sha256"], words
        return words

    def _read(self, item: dict) -> Words | None:
        text = " ".join(one["text"] for one in item["sentences"])
        if language(text[:TELLS_LANGUAGE]) != self.paper.language:
            return None
        return Words(keys(text[:BEGINNING]), keys(text) if item["part"] == "full text" else set())
