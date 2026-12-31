# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 SergeyChere
"""References of one list that may be mixed up with each other."""

from __future__ import annotations

from collections.abc import Iterable

from ...text import Worded, whole
from ..comparing import KNOWN, fits, may_be_one, people_of
from ..reading import Person, journal_in, place_in
from .doubts import slips, wrong_with
from .verdicts import twin
from .wording import strangers


def mixed_up(item: dict, entry: str, others: Iterable[tuple[str, dict, str]]) -> str:
    """Whether what a reference has otherwise than its work is that of another one in the same list: the people, two of
    them at least, the journal, the volume and the page, or the work to which its number leads. `others`: what each is
    called, what is known of it, its words."""
    told = item.get("differs") or twin(item)
    strange = people_of({"people": strangers(told)})
    for called, its, words in others:
        if _are_its_authors(strange, its):
            return Worded("it may be mixed up with {0}: the people whom it names are the authors of that one", called)
        if told.get("place") and _is_its_place(told["place"][1], entry, words):
            return Worded("it may be mixed up with {0}, which says the same of where it was printed", called)
        if item.get("other") and item.get("title") and whole(item["title"], words):
            return Worded("it may be mixed up with {0}, which has the title of that work", called)
    return ""


def doubted(item: dict, entry: str, others: Iterable[tuple[str, dict, str]]) -> tuple[list[str], list[str]]:
    """What is wrong with a reference, and what it has a little otherwise; and with which of the `others` in its list it
    may be mixed up."""
    wrong, small = wrong_with(item, entry), slips(item, entry)
    if (wrong or small) and (said := mixed_up(item, entry, others)):
        (wrong or small).append(said[0].upper() + said[1:] if wrong else said)
    return wrong, small


def _are_its_authors(strange: list[Person], its: dict) -> bool:
    # of a work that is only near no more than three are known
    people = people_of(its if its.get("people") else its.get("near") or {})
    met = sum(any(fits(one, other) in KNOWN for other in people) for one in strange)
    return met >= max(2, min(len(strange), len(people)))


def _is_its_place(journal: str, entry: str, words: str) -> bool:
    return place_in(words) == place_in(entry) and may_be_one(journal_in(words)[0], journal)
