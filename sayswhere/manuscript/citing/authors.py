# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Citations by author and year, "(Smith and Lee, 2018, 2020a)"."""

from __future__ import annotations

import re

from ..describing import describes
from ..links import Links
from ..names import in_words, names_before
from ..patterns import DASH, ET_AL, MONTHS, PLACE, UNDATED, UP, YEAR
from ..sources import Sources
from .marks import Item

Name = tuple[str, int, int]  # with where it begins and ends
# what follows a year with a letter: ", b", " and c", "-d"
LETTER = re.compile(r"(?:\s*,\s*(?:and\s+|&\s*)?|\s+(?:and|&|и)\s+|(?P<to>\s?[\u2013-]\s?))(?P<one>[a-h])(?![\w.])")
ANOTHER_YEAR = re.compile(r"[\s,;/]+(?:and\s+|&\s*|и\s+)?((?:1[6-9]|20)\d\d)([a-z](?![a-z]))?(?![\d/])")
PLACE_BEHIND = re.compile(PLACE + r"|^\s*,\s*(?P<plain>\d{1,4}(?:" + DASH + r"\d{1,4})?)(?!\w)", re.I)
SEVERAL = re.compile(ET_AL + r"|&|\band\b|\sи\s")
WITHOUT_COMMA = re.compile(r"\([^,;]*\w \d{4}[a-z]?\)$")  # "(Smith 2020)"
MOST_NAMES = 4  # of a citation that have to stand in the entry


class Authors:
    """`cites`: the citations found so far; `known`: the names of the list that are words of the language as well, "He",
    "Will"."""

    def __init__(self, sources: Sources, links: Links, known: set[str], cites: list[dict]):
        self.sources, self.links, self.known, self.cites = sources, links, known, cites

    # ---- which entry ---------------------------------------------------------------------------------------------

    def by_name(self, names: list[Name], year: str, letter: str) -> Item:
        """The entries that names and a year may mean, all that fit, and where the names begin. The first name begins
        the entry and the others stand in it; a letter after the year must be the entry's own, or the person looks.
        Words that only led into the names go one by one."""
        for skip, (_, start, _) in enumerate(names):
            fit = self._fitting([name for name, _, _ in names[skip:]], year)
            if fit:
                exact = [n for n in fit if (year, letter) in self.sources.entries[n].years]
                item = {"found": exact or fit, "from": start}
                return {**item, "unsure": True} if letter and not exact else item
        return {"found": []}

    def _fitting(self, names: list[str], year: str) -> list[int]:
        first, *others = names[:MOST_NAMES]
        fit = [
            n
            for n, one in enumerate(self.sources.entries)
            if any(its == year for its, _ in one.years)
            and one.begins_with(first)
            and all(one.holds(name) for name in others)
        ]
        if len(fit) > 1:
            fit = [n for n in fit if self.sources.entries[n].year in ("", year)] or fit
            # "Status of Cases in Oslo", and not "Oslo in 2020"
            fit = [n for n in fit if " " in first and self.sources.entries[n].text.startswith(first)] or fit
        return [n for n in fit if n in self.sources.near] or fit  # its own list goes before the others

    def word_for_word(self, said: str, year: str = "", letter: str = "") -> list[int]:
        """The entries that begin with these very words and have this year, or none: "The pandas development team,
        2020", "pysam, 2018b"."""
        said, entries = in_words(said), self.sources.entries
        if len(said) <= (3 if year else 2):
            return []
        fit = [n for n, one in enumerate(entries) if f"{one.said} ".startswith(f"{said} ")]
        if year:
            fit = [n for n in fit if any(its == year for its, _ in entries[n].years)]
        else:
            fit = [n for n in fit if UNDATED.search(entries[n].text)]
        return [n for n in fit if (year, letter) in entries[n].years] or fit

    def of_year(self, year: str) -> list[int]:
        return [
            n
            for n, one in enumerate(self.sources.entries)
            if (one.year == year if one.year else any(its == year for its, _ in one.years))
        ]

    # ---- what the text says --------------------------------------------------------------------------------------

    def years(self, names: list[Name], said: str, at: int) -> list[Item]:
        """What follows the names: "2020", "2018, 2020a", "2018; 2020a", "2020a, b", "2020a-c", "2020, p. 15", "2020:
        15". `at`: where that stands."""
        out, stop = self._years_in_a_row(names, said, at)
        if place := PLACE_BEHIND.search(said[stop:]):
            out[-1]["page"] = place["page"] or place["plain"] or ""
        for item in out:  # a link in the file says which of two entries it is
            sure = self.links.decide([] if item.get("unsure") else item["found"], *item["at"])
            if len(sure) == 1:
                item["found"] = sure
                item.pop("unsure", None)
        return out

    def _years_in_a_row(self, names: list[Name], said: str, at: int) -> tuple[list[Item], int]:
        """The sources, and where the last year ends."""
        found, out = next(YEAR.finditer(said)), []
        year, last, start, stop = found[1], found[2], found.start(), found.end()
        while True:
            out.append({**self.by_name(names, year, last or ""), "at": (at + start, at + stop)})
            while last and (more := LETTER.match(said, stop)) and more["one"] > last:
                letters = map(chr, range(ord(last) + 1, ord(more["one"]) + 1)) if more["to"] else more["one"]
                span = at + more.start("one"), at + more.end()
                out += [{**self.by_name(names, year, one), "at": span} for one in letters]
                last, stop = more["one"], more.end()
            other = ANOTHER_YEAR.match(said, stop)
            if not other:
                return out, stop
            year, last, start, stop = other[1], other[2], other.start(1), other.end()

    def undated(self, names: list[Name], mark: str, said: str, at: tuple[int, int]) -> list[Item]:
        """A work without a year, "Smith, in press", "Inc., n.d.-a": the entries without one of these names, or that
        begin with the words that were `said`, and of several the one with this mark. "n.d." with no name before it
        means "not determined"."""
        entries = self.sources.entries
        fit = [n for n, one in enumerate(entries) if names and self._is_undated(one, names[0][0])]
        fit = fit or self.word_for_word(said.rsplit("(", 1)[-1])
        fit = [n for n in fit if mark in entries[n].text] or fit
        named = names or mark.startswith("n.") and re.search("[" + UP + r"].*,\s*$", said)
        return [{"found": fit, "at": at}] if fit or named else []

    @staticmethod
    def _is_undated(entry, name: str) -> bool:
        return bool(UNDATED.search(entry.text)) and entry.begins_with(name)

    def say_so(self, names: str) -> bool:
        """Whether names with a year that fit no entry are a citation all the same: in a text that cites by author and
        year, or where the names say so ("et al.", "and")."""
        return not self.sources.labels or bool(SEVERAL.search(names))

    def stand_without_comma(self) -> bool:
        """Whether this text has cited "(Smith 2020)" before, a name and a year with nothing between: then another such
        pair that fits no entry is a citation as well, not "(Windows 2010)"."""
        named = [one for one in self.cites if one["how"] == "named" and one["found"]]
        return sum(bool(WITHOUT_COMMA.search(one["written"])) for one in named) > 1

    def part(self, said: str, at: int) -> list[Item]:
        """One of the sources in a pair of brackets: "Smith and Lee, 2018, 2020a", "Smith, in press", "Inc., n.d.-a", or
        a source described in full. There may be more: "the store (Smith, n.d.) or the shop (Lee, 2018)"."""
        found = _Part(self, said, at)
        if any(item["found"] for item in found.items):
            return found.items
        if whole := self._word_for_word_in(said, found.years, at):
            return whole
        if describes(said):
            return [{"found": [self.sources.add(said)], "at": (at, at + len(said))}]
        return found.items if found.looks_like_one or self.stand_without_comma() else []

    def _word_for_word_in(self, part: str, years: list[re.Match], at: int) -> list[Item]:
        """ "The tables development team, 2019, 2020"; "Riddle of 2004, 2005"."""
        for said in dict.fromkeys(part[: year.start()] for year in years[:1] + years[-1:]):
            behind = [year for year in years if year.start() >= len(said)]
            fits = [(fit, year) for year in behind if (fit := self.word_for_word(said, year[1], year[2] or ""))]
            if fits:
                return [
                    {"found": fit, "at": (at + (n and year.start()), at + year.end())}
                    for n, (fit, year) in enumerate(fits)
                ]
        return []


class _Part:
    """A piece of a pair of brackets, read from one year to the next. `looks_like_one`: whether it is a citation though
    no entry fits it."""

    def __init__(self, authors: Authors, said: str, at: int):
        self.authors, self.said, self.at = authors, said, at
        self.marks = sorted([*YEAR.finditer(said), *UNDATED.finditer(said)], key=lambda m: m.start())
        self.years = [m for m in self.marks if m.re is YEAR]
        self.items: list[Item] = []
        self.looks_like_one = False
        self.stop = 0  # where the last source ends
        self.last: list[Name] = []  # the names before the last mark
        for i, m in enumerate(self.marks):
            if m.start() >= self.stop:
                self._read(i, m, self._names_before(m))

    def _names_before(self, m: re.Match) -> list[Name]:
        """The names before a year; those of the last one in "Smith, n.d., 2018"."""
        names = names_before(self.said, m.start(), self.stop, self.authors.known)
        return names or ([] if self.said[self.stop : m.start()].strip(" ,") else self.last)

    def _read(self, i: int, m: re.Match, names: list[Name]) -> None:
        if m.re is UNDATED:
            self._read_undated(m, names)
        elif names and not self._is_date(m, names):
            self._read_years(i, m, names)

    def _is_date(self, year: re.Match, names: list[Name]) -> bool:
        """Whether it says "(May 2016)"."""
        return names[-1][0].lower() in MONTHS and "," not in self.said[names[-1][2] : year.start()]

    def _read_undated(self, m: re.Match, names: list[Name]) -> None:
        # "Smith, submitted, 2018" has its year
        if m[0].startswith("n.") or not YEAR.match(self.said[m.end() :].lstrip(" ,")):
            start = names[0][1] if names else self.stop
            between, span = self.said[self.stop : m.start()], (self.at + start, self.at + m.end())
            self.items += self.authors.undated(names, m[0], between, span)
            self.looks_like_one = self.looks_like_one or bool(self.items)
        self.stop, self.last = m.end(), names

    def _read_years(self, i: int, year: re.Match, names: list[Name]) -> None:
        between = self.said[names[0][1] : year.start()]
        if "," in between or SEVERAL.search(between) or year[2]:
            self.looks_like_one = True
        until = self._next_names(i, year.end())
        there = [(name, self.at + a, self.at + b) for name, a, b in names]
        items = self.authors.years(there, self.said[year.start() : until], self.at + year.start())
        items[0]["at"] = (items[0].get("from", there[0][1]), items[0]["at"][1])
        self.items += items
        self.stop = until

    def _next_names(self, i: int, end: int) -> int:
        """Where the names of the next source begin."""
        behind = (names_before(self.said, m.start(), end, self.authors.known) for m in self.marks[i + 1 :])
        return next((names[0][1] for names in behind if names), len(self.said))
