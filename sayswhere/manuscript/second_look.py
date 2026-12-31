# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The entries of the list that no citation was tied to, looked for once more."""

from __future__ import annotations

import re

from .patterns import ET_AL, UP
from .phrases import Phrases
from .sources import Sources
from .text import Manuscript

# "H1N1^3", "(a + b)^2": a number that was read as a power
POWER = re.compile(r"([^\s()\[\]/=^]+|\((?:[^()\n]|\([^()\n]*\)){1,80}\))\^(\d{1,3})(?!\d)")
SQUARED = re.compile(r"[^\W\d_]\d?|\d+[^\W\d_]")  # "R^2", "x1^2"
UNIT = re.compile(r"(?:^|\D)10$|(?:^|\W|\d)(?:[cdkmn\u00b5μ]?m|s)$")  # "10^3", "cm^2"
# what stands behind a name that is a word as well: "He et al.", "He and Li", "He, Li, and", "He ("
AS_NAME = r"(?=\s+(?:" + ET_AL + r"|and\b|&)|,\s+[" + UP + r"][\w'\u2019-]+,|\s*\()"
UP_TO_YEAR = r"(?:\[[^\[\]\d]+\]|(?![)\];]|[.!?]\s+[" + UP + r"])[\s\S]){0,80}?"
IN_BRACKETS = 60  # characters behind a year up to the bracket that closes

Place = tuple[int, int, int]  # where it begins and ends, and where its number stands


class SecondLook:
    """The name of an author with the year of the entry near by is a citation that the first reading did not see, or a
    question to the person. Of an entry that has not even that, where its author's name stands is told."""

    def __init__(self, manuscript: Manuscript, sources: Sources, phrases: Phrases, known: set[str]):
        self.manuscript, self.sources, self.phrases, self.known = manuscript, sources, phrases, known
        self.text = manuscript.text
        self.tied = {n for one in phrases.cites for n in one["found"]}

    def by_names(self) -> None:
        for n, entry in enumerate(self.sources.entries):
            for name in entry.called() if n not in self.tied else ():
                places = self._places_of(name)
                if places:
                    self.sources.all[n].setdefault("named", places[0].start())
                years = entry.year or "|".join(year for year, _ in entry.years) or "(?!)"
                dated = re.compile(UP_TO_YEAR + r"(?<!\d)(?:" + years + r")[a-z]?(?!\d)")
                for m in places:
                    if near := dated.match(self.text, m.end()):
                        self.phrases.ask(n, m.start(), self._end_of(m.start(), near.end()))

    def _places_of(self, name: str) -> list[re.Match]:
        """Where a name stands in the text. "He" alone says nothing."""
        behind = AS_NAME if name in self.known else r"(?!\w)"
        said = re.compile(r"(?<!\w)" + re.escape(name).replace(r"\ ", r"\s+") + behind)
        found = said.finditer(self.text, 0, self.manuscript.end)
        return [m for m in found if not self.manuscript.is_apart(m.start())]

    def _end_of(self, start: int, end: int) -> int:
        """With the bracket that closes behind the year: "Nagle (Riddle of the Month, March 2004, a puzzle)"."""
        if self.text.count("(", start, end) <= self.text.count(")", start, end):
            return end
        return max(end, self.text.find(")", end, end + IN_BRACKETS) + 1)

    def by_raised_numbers(self) -> None:
        """Where sources are cited by raised numbers, one that was read as a power may be a source's all the same:
        behind a name with a digit in it or of one capital letter, "H1N1", "p53", "vitamin D"; and, if no citation was
        tied to its entry, behind anything but a ten or a unit, there where the numbers, counted in the order of the
        text, have their gap."""
        alone: dict[int, list[Place]] = {}
        for m in POWER.finditer(self.text[: self.manuscript.end]):
            self.sources.turn_to(m.start())
            n = self.sources.labels.get(m[2])
            if n is None or "\\" in m[1] or self.manuscript.is_apart(m.start()):
                continue
            if _is_behind_name(m[1], m[2]):
                self.phrases.ask(n, *m.span(), m.end(1))
            elif n not in self.tied and not UNIT.search(m[1]):
                alone.setdefault(n, []).append((*m.span(), m.end(1)))
        first = {n: min(one["at"][0] for one in self.phrases.cites if n in one["found"]) for n in self.tied}
        for n, places in alone.items():
            fit = self._in_gap(n, places, first)
            if fit or len(places) == 1:
                self.phrases.ask(n, *(fit or places)[0])

    def _in_gap(self, n: int, places: list[Place], first: dict[int, int]) -> list[Place]:
        """The places between those where the sources before and behind this one in the list are cited first."""
        after = next((first[k] for k in range(n - 1, -1, -1) if k in first), 0)
        before = next((first[k] for k in range(n + 1, len(self.sources.entries)) if k in first), 0)
        return [place for place in places if after <= place[0] < (before or self.manuscript.end)]


def _is_behind_name(word: str, number: str) -> bool:
    named = word[0] != "(" and re.search(r"\d", word) and re.search(r"[^\W\d_]", word) or re.fullmatch(r"[A-Z]", word)
    return bool(named) and not (number in "23" and SQUARED.fullmatch(word))
