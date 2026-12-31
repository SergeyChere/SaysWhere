# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""A manuscript as it is read: its phrases, and what they cite. Nothing that the person says is here."""

from __future__ import annotations

import bisect
import re

from .. import manuscript
from ..files import Reading
from ..references import identifiers
from ..text import language, plainly
from .answers import fingerprint

BEGINNING = 20000  # characters by which the language is told
NEAR = 0.03  # shares of a page between a click and a letter
SHORT_NAME = 60  # characters of what names an entry: more is a title
NAMES = 80  # characters of an entry in which its authors stand


class Paper:
    """Phrases and entries are known by the fingerprints of their words (`ids`, `entries`), which stay the same when
    another part of the manuscript is read otherwise."""

    def __init__(self, reading: Reading):
        self.reading, self.parsed = reading, manuscript.parse(reading)
        self.phrases, self.cites = self.parsed["phrases"], self.parsed["cites"]
        self.claims = [manuscript.claim_of(reading.text, self.parsed, phrase) for phrase in self.phrases]
        self.ids = [fingerprint(claim) for claim in self.claims]
        # numbers alone, as in a table without a head: nothing to check
        self.mute = [not re.search(r"[^\W\d_]{2}", claim) for claim in self.claims]
        self.entries = [fingerprint(one["text"]) for one in self.parsed["sources"]]
        self.language = language(reading.text[:BEGINNING])

    def words_of(self, at: list[int]) -> str:
        return " ".join(self.reading.text[slice(*at)].split())

    def wording(self, i: int) -> dict:
        """A phrase word for word, and, of a row of a table, what the table's head says."""
        return {"text": self.words_of(self.phrases[i]["at"]), "head": self.phrases[i].get("head", "")}

    def written(self, cite: dict) -> str:
        """A citation as it is written, by which what the person said of it is found again: its own words where they
        name somebody, or a number; otherwise with the brackets around it."""
        own = self.words_of(cite["at"]).strip("[]()")
        return own if re.search(r"[^\W\d_]{2}", own) or own.isdecimal() else f"{cite['written']} {own}"

    def phrase_before(self, at: int) -> int:
        """The last phrase that begins before a place of the text, or there; -1 if none does."""
        return bisect.bisect_right([phrase["at"][0] for phrase in self.phrases], at) - 1

    def phrase_at(self, page: int, x: float, y: float) -> int | None:
        """The phrase under a point of a page, whether it cites or not."""
        best = None
        for i, place in enumerate(self.reading.at):
            if place >= 0 and self.reading.places[place][0] == page:
                off = _distance(self.reading.places[place], x, y)
                if off < NEAR and (best is None or off < best[0]):
                    best = off, i
        n = self.phrase_before(best[1]) if best else -1
        return n if n >= 0 and best[1] < self.phrases[n]["at"][1] else None

    def named(self, said: str) -> list[str]:
        """The entries of the list that a few words name: a number or a label, or an author, with the year or
        without."""
        listed = [(key, one) for key, one in zip(self.entries, self.parsed["sources"]) if one.get("listed")]
        plain = said.strip("[]() .").lower()
        found = [key for key, one in listed if plain and (one.get("label") or "").lower() == plain]
        if not found and len(said) < SHORT_NAME and not identifiers(said) and "://" not in said:
            years = re.findall(r"\b(?:1[6-9]|20)\d\d[a-z]?\b", said)
            names = {*re.findall(r"[^\W\d_]{2,}", plainly(re.sub(r"\bet al\b|\band\b", "", said)))}
            found = [key for key, one in listed if names and _has(one["text"], names, years)]
        return [*dict.fromkeys(found)]


def _has(entry: str, names: set[str], years: list[str]) -> bool:
    return names <= {*re.findall(r"\w+", plainly(entry)[:NAMES])} and all(year in entry for year in years)


def _distance(place: tuple, x: float, y: float) -> float:
    """How far a point is from a letter; one under another line counts more."""
    _, left, top, right, bottom = place
    return max(left - x, x - right, 0) + 3 * max(top - y, y - bottom, 0)
