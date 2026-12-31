# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The place of a reference beside that of a record."""

from __future__ import annotations

import re

from ...text import plainly
from ..reading import WORD, journal_in, place_in
from .alignment import JOINING

GENERAL = frozenset(
    """
journal j international int proceedings proc transactions trans annual conference conf review reviews rev letters lett
research res science sciences sci advances adv annals ann bulletin bull american am european eur new
""".split()
)  # words that say little of which journal it is
NUMBERED = 100000  # so large are no pages, but the numbers that journals give their papers
# "Ann. Phys. 17, 891 (1905)" stands in volume 322 for the services
COUNTED_ANEW = re.compile(r"\bannalen der physik\b", re.I)
PAGES = re.compile(r"\s*[A-Za-z]{0,2}(\d+)(?:\s*[-\u2010-\u2014]+\s*[A-Za-z]{0,2}(\d+))?")


class _Printed:
    """Where a record says that a work was printed, and where a reference says it."""

    def __init__(self, work: dict, entry: str):
        self.kind = work.get("kind")
        self.names = [one for one in (work.get("journal") or "").split(" | ") if one]
        self.volume, self.pages = work.get("volume") or "", work.get("pages") or ""
        self.name = journal_in(entry)[0]
        self.said_volume, self.page = place_in(entry)
        self.numbers = re.findall(r"\d+", entry)

    @property
    def is_said(self) -> bool:
        """Whether the reference gives all of it."""
        return bool(self.name and self.said_volume and self.page)


def elsewhere(work: dict, entry: str) -> list[str] | None:
    """Where a work was printed, and the journal that a reference names, if that is quite another place: another name,
    another volume and another first page, unless that is 1, or the name alone of an article whose volume and pages were
    never registered; nothing if it is the same, and None if it cannot be told. A preprint is printed elsewhere later.
    """
    there = _Printed(work, entry)
    first = next(iter(re.findall(r"\d+", there.pages)), "").lstrip("0")
    if not there.is_said or not there.names or not (there.volume or first or there.kind == "article"):
        return None
    if there.kind == "preprint" or (there.name[0] < "\u0250") != (there.names[0][0] < "\u0250"):
        return None
    if there.volume == there.said_volume or first == str(there.page) != "1":
        return []
    known = {one for one in (there.volume.lstrip("0"), first) if one}
    if known and known <= {one.lstrip("0") for one in there.numbers}:
        return []
    if any(may_be_one(there.name, one) for one in there.names):
        return []
    colon = ":" if there.volume and there.pages else ""
    return [f"{there.names[0]} {there.volume}{colon}{there.pages}".rstrip(), there.name]


def pages_of(said: str) -> tuple[int, int]:
    """The first page and the last of "345-67", "S12-S19" or "1186"; 0 of what is none."""
    found = PAGES.match(said)
    if not found:
        return 0, 0
    first, last = found[1], found[2] or found[1]
    return int(first), max(int(first), int(first[: max(0, len(first) - len(last))] + last))


def misplaced(work: dict, entry: str) -> dict:
    """The volume and the pages that the services have for a paper, "volume" and "page", where a reference that names
    its journal has others. Nothing where the reference may be right as well: with a page inside the paper, with page 1,
    which is that of a copy, with the number of a paper where the other gives a page, and with a volume that is called
    by its year or was counted anew."""
    there, (first, last) = _Printed(work, entry), pages_of(work.get("pages") or "")
    volumes = re.findall(r"\d+", there.volume)
    if there.kind != "article" or not there.is_said or not volumes or not first:
        return {}
    if any(len(one) > 3 for one in volumes) or any(map(COUNTED_ANEW.search, there.names)):
        return {}
    numbers, other = {int(one) for one in there.numbers}, {}
    if not numbers & {*map(int, volumes)}:
        other["volume"] = work["volume"]
    if not first <= there.page <= last and first not in numbers:
        other["page"] = work["pages"]
        if min(there.page, first) < 2 or (there.page < NUMBERED) != (first < NUMBERED):
            return {}
    return other if any(may_be_one(there.name, one, sure="page" in other) for one in there.names) else {}


def may_be_one(name: str, other: str, sure: bool = False) -> bool:
    """Whether two names may be those of one journal: every word of the one begins a word of the other, "J Phys", or
    most of those that say which it is; or the one is made of the first letters of the other, "PNAS". `sure`: it is that
    journal, and none with a longer name, "Nature" and "Nature Communications", nor another part of it, "Phys. Rev. B"
    and "Phys. Rev. D"."""
    short, long = sorted((_telling_words(name), _telling_words(other)), key=len)
    at = 0
    for word in long:
        at += at < len(short) and _begins(word, short[at])
    if "".join(word[0] for word in long) in short:
        return True
    if sure:
        return at == len(short) and (at > 2 or len(long) == at > 0)
    return at == len(short) or _share_most(short, long)


def _telling_words(name: str) -> list[str]:
    return [word for word in WORD.findall(plainly(name)) if word not in JOINING]


def _begins(one: str, other: str) -> bool:
    return one.startswith(other) or other.startswith(one)


def _share_most(short: list[str], long: list[str]) -> bool:
    """Whether most of the words that say which journal it is stand in both names."""
    ours, theirs = ([word for word in one if word not in GENERAL and len(word) > 2] for one in (short, long))
    met = sum(any(_begins(one, other) for other in theirs) for one in ours)
    return met > 0.5 * min(len(ours), len(theirs))
