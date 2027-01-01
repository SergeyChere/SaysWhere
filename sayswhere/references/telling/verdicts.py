# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 SergeyChere
"""What follows from all that is known of a reference. `item` is that, `entry` are its words."""

from __future__ import annotations

from ..comparing import heavy, same_hands
from ..reading import SITES, is_bare, is_paper, is_preprint, never_listed, seldom_listed

TALKING = "2022-12"  # since that month everybody can have references made up by a language model
SMALL_CHANGE = 0.3  # of the words of a title: whoever cites a paper has told so many otherwise by himself
SAME_TEAM = 5  # people who are the same in a preprint and its new version, whatever the titles


def twin(item: dict) -> dict:
    """What a reference has otherwise than the work with its very title, or with that title but for mistakes of the pen,
    which is not taken for it: other authors, another year."""
    one = item.get("near")
    return one["differs"] if one and (one.get("misspelt") or not one["differs"].get("title")) else {}


def has_namesakes(item: dict) -> bool:
    """Whether several works have the title that was asked for, and no more is known of the one that is meant."""
    near = [item["near"], *(item.get("also") or ())] if item.get("near") else []
    return len(near) > 1 and not any(one["differs"] for one in near)


def signed_by_others(item: dict, entry: str) -> bool:
    """Whether a paper has the very title of another one, and other authors: a language model likes to write that. A
    book with the title of another book is none."""
    return heavy(twin(item)) and (is_paper(entry) or is_bare(entry))


def is_gathered(item: dict) -> bool:
    """Whether the closest record has no number of its own: OpenAlex gathers such ones from pages, and may take a street
    for an author."""
    return not (item.get("near") or {}).get("take")


def renamed(item: dict, entry: str) -> bool:
    """Whether the closest that a service has is a preprint of the same people with another title: it may have been
    given a new one. If the two titles have nothing in common, the reference has to say that it is a preprint."""
    one = item.get("near")
    if not one or not (told := one["differs"]).get("title"):
        return False
    if one.get("kind") != "preprint":
        return _is_told_otherwise(one, told)
    return same_hands(told) or one.get("signed", 0) >= SAME_TEAM and is_preprint(entry)


def _is_told_otherwise(one: dict, told: dict) -> bool:
    """Whether somebody has cited a printed paper with a word or two of its title told otherwise, "yig/pt", for he has
    all the people, the year and the rest of the title right."""
    if told.get("met") != told.get("of", 0) or told.get("of", 0) < 3 or {"year", "place", "missing"} & {*told}:
        return False
    other = sum(len(theirs.split()) for theirs, _ in told["title"])
    return other <= SMALL_CHANGE * len(one["title"].split())


def nowhere(item: dict, entry: str) -> bool:
    """Whether none of the services has what a reference says that it is, a paper, nor one like it by the same people.
    If one of the services knows the journal, it tells something if it has the others of that year, however old they
    are, and nothing if it has not."""
    if _may_be_elsewhere(item, entry):
        return False
    if item.get("journal"):
        return item["journal"]["all"]
    # OpenAlex has what the others seldom do: what everybody cites without saying where it is
    asked = "OpenAlex" in item["why"]
    return not seldom_listed(entry) and (is_paper(entry) or asked and is_bare(entry))


def _may_be_elsewhere(item: dict, entry: str) -> bool:
    """Whether there is a reason why no service has it. All of them have to have answered. What stands at an address of
    its own, not at a publisher's, is to be looked at there, and what others cited before a language model could invent
    it was not invented by one."""
    if not (item.get("why") or "").startswith("not at ") or item.get("missed") or item.get("unheard"):
        return True
    if item.get("outcome") == "address" and not SITES.search(item.get("link") or ""):
        return True
    known = bool(twin(item)) or has_namesakes(item) or renamed(item, entry)
    return known or never_listed(entry) or cited_before(item)


def cited_before(item: dict) -> bool:
    """Whether a paper from the time before language models cites what nobody has, and gives it the same authors."""
    one, beside = item.get("cited") or {}, item.get("beside") or {}
    is_older = 0 < beside.get("since", 0) <= int(TALKING[:4])
    return is_older or "" < one.get("since", "") < TALKING and not one.get("differs")
