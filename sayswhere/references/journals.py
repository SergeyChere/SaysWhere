# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The place of a reference beside that of a record."""

from __future__ import annotations

import re

from ..text import plainly
from .beginnings import WORD
from .places import journal_in, place_in
from .spelling import JOINING

GENERAL = frozenset(
    """
journal j international int proceedings proc transactions trans annual conference conf review reviews rev letters lett
research res science sciences sci advances adv annals ann bulletin bull american am european eur new
""".split()
)  # words that say little of which journal it is
NUMBERED = 100000  # so large are no pages, but the numbers that journals give their papers
# "Ann. Phys. 17, 891 (1905)" stands in volume 322 for the services
COUNTED_ANEW = re.compile(r"\bannalen der physik\b", re.I)


def elsewhere(work: dict, entry: str) -> list[str] | None:
    """Where a work was printed, and the journal that a reference names, if that is quite another place: another name,
    another volume and another first page, unless that is 1, or the name alone of an article whose volume and pages were
    never registered; nothing if it is the same, and None if it cannot be told. A preprint is printed elsewhere later.
    """
    (name, _), (volume, page) = journal_in(entry), place_in(entry)
    names, its, pages = (
        [one for one in (work.get("journal") or "").split(" | ") if one],
        work.get("volume") or "",
        work.get("pages") or "",
    )
    first, numbers = (
        next(iter(re.findall(r"\d+", pages)), "").lstrip("0"),
        {one.lstrip("0") for one in re.findall(r"\d+", entry)},
    )
    if (
        not (name and volume and page and names and (its or first or work.get("kind") == "article"))
        or work.get("kind") == "preprint"
        or (name[0] < "\u0250") != (names[0][0] < "\u0250")
    ):
        return None
    known = {one for one in (its.lstrip("0"), first) if one}
    if (
        its == volume
        or first == str(page) != "1"
        or known
        and known <= numbers
        or any(may_be_one(name, one) for one in names)
    ):
        return []
    return [f"{names[0]} {its}{':' if its and pages else ''}{pages}".rstrip(), name]


def pages_of(said: str) -> tuple[int, int]:
    """The first page and the last of "345-67", "S12-S19" or "1186"; 0 of what is none."""
    found = re.match(r"\s*[A-Za-z]{0,2}(\d+)(?:\s*[-\u2010-\u2014]+\s*[A-Za-z]{0,2}(\d+))?", said)
    if not found:
        return 0, 0
    first, last = found[1], found[2] or found[1]
    return int(first), max(int(first), int(first[: max(0, len(first) - len(last))] + last))


def misplaced(work: dict, entry: str) -> dict:
    """The volume and the pages that the services have for a paper, "volume" and "page", where a reference that names
    its journal has others. Nothing where the reference may be right as well: with a page inside the paper, with page 1,
    which is that of a copy, with the number of a paper where the other gives a page, and with a volume that is called
    by its year or was counted anew."""
    (name, _), (volume, page), (first, last) = journal_in(entry), place_in(entry), pages_of(work.get("pages") or "")
    names, volumes = (
        [one for one in (work.get("journal") or "").split(" | ") if one],
        re.findall(r"\d+", work.get("volume") or ""),
    )
    if (
        work.get("kind") != "article"
        or not (name and volume and page and volumes and first)
        or any(len(one) > 3 for one in volumes)
        or any(map(COUNTED_ANEW.search, names))
    ):
        return {}
    numbers = {int(one) for one in re.findall(r"\d+", entry)}
    other = {
        **({} if numbers & {*map(int, volumes)} else {"volume": work["volume"]}),
        **({} if first <= page <= last or first in numbers else {"page": work["pages"]}),
    }
    if "page" in other and (min(page, first) < 2 or (page < NUMBERED) != (first < NUMBERED)):
        return {}
    return other if any(may_be_one(name, one, sure="page" in other) for one in names) else {}


def may_be_one(name: str, other: str, sure: bool = False) -> bool:
    """Whether two names may be those of one journal: every word of the one begins a word of the other, "J Phys", or
    most of those that say which it is; or the one is made of the first letters of the other, "PNAS". `sure`: it is that
    journal, and none with a longer name, "Nature" and "Nature Communications", nor another part of it, "Phys. Rev. B"
    and "Phys. Rev. D"."""
    short, long = sorted(
        ([word for word in WORD.findall(plainly(one)) if word not in JOINING] for one in (name, other)), key=len
    )

    def begins(one, another):
        return one.startswith(another) or another.startswith(one)

    at = 0
    for word in long:
        at += at < len(short) and begins(word, short[at])
    if "".join(word[0] for word in long) in short or at == len(short) and not sure:
        return True
    if sure:
        return at == len(short) and (at > 2 or len(long) == at > 0)
    telling = [[word for word in one if word not in GENERAL and len(word) > 2] for one in (short, long)]
    met = sum(any(begins(one, another) for another in telling[1]) for one in telling[0])
    return met > 0.5 * min(map(len, telling))
