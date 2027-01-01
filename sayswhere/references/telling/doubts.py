# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 SergeyChere
"""What the person is told of a reference. `item` is all that is known of it, `entry` are its words."""

from __future__ import annotations

from collections.abc import Iterator

from ...text import Worded, joined
from ..comparing import heavy
from ..reading import is_paper, unfinished
from .verdicts import has_namesakes, is_gathered, nowhere, renamed, signed_by_others, twin
from .wording import (
    all_of,
    asked,
    beside,
    called,
    clue,
    in_its_place,
    listed,
    near,
    signed,
    strangers,
    taken_by_another,
    those_named,
    who_cites,
)

SERIOUS = ("retraction", "withdrawal", "removal", "expression_of_concern")  # notices that say something is wrong
# tests/measurements/invented.py measures them
CARE = Worded(
    "So the services say that know papers. Of 100 right references 3 or so stand here all the same: look before you "
    "write it."
)


def wrong_with(item: dict, entry: str) -> list[str]:
    """What is wrong with a reference itself, as the services tell it."""
    return [
        *_notices(item),
        *_leads_elsewhere(item),
        *_has_other_authors(item, entry),
        *_is_nowhere(item, entry),
        *_is_cited_otherwise(item),
        *_is_unfinished(entry),
    ]


def _notices(item: dict) -> Iterator[str]:
    """That it was retracted, say; a notice may be registered twice, and once without its day."""
    notices = [notice for notice in item.get("notices") or [] if notice["type"] in SERIOUS]
    dated = {notice["label"] for notice in notices if notice["date"]}
    told = [notice for notice in notices if notice["date"] or notice["label"] not in dated]
    yield from dict.fromkeys(joined([*filter(None, (notice["label"], notice["date"]))]) for notice in told)


def _leads_elsewhere(item: dict) -> Iterator[str]:
    if item.get("other"):
        same = Worded("a work of the same people with another title")
        what, title = same if item["other"] == "title" else Worded("another work"), item.get("title", "")
        if item.get("by") == "place":
            yield Worded("Its journal, volume and page lead to {0}: \u201c{1}\u201d", what, title)
        else:
            yield Worded("Its number leads to {0}: \u201c{1}\u201d", what, title)
    if stray := item.get("stray"):  # of two numbers the second one
        if stray["title"]:
            yield Worded("Its number {0} leads to another work: \u201c{1}\u201d", stray["number"], stray["title"])
        else:
            yield Worded("Its number {0} does not exist", stray["number"])
    if (why := item.get("why")) and not why.startswith("not at "):
        yield Worded("It does not exist: {0}", why)


def _has_other_authors(item: dict, entry: str) -> Iterator[str]:
    if heavy(told := item.get("differs") or {}):
        by = signed(item.get("people") or [])
        yield Worded("The work with this title is by {0}. The reference names others: {1}", by, those_named(told))
    if signed_by_others(item, entry) and not is_gathered(item):
        yield near(item)


def _is_nowhere(item: dict, entry: str) -> Iterator[str]:
    if nowhere(item, entry):
        first = Worded("No work with this title was found at {0}", asked(item["why"]))
        clues = [one for one in (beside(item), who_cites(item)) if one]
        yield joined([joined([first, in_its_place(item)], ""), *clues], ". ")
    elif item.get("there") and not item.get("found"):
        yield taken_by_another(item)


def _is_cited_otherwise(item: dict) -> Iterator[str]:
    if told := (item.get("cited") or {}).get("differs"):
        by = signed(item["cited"]["signed"])
        others = those_named(told)
        yield Worded("Other papers cite a work with this title by {0}. The reference names others: {1}", by, others)


def _is_unfinished(entry: str) -> Iterator[str]:
    if blank := unfinished(entry):
        yield Worded("It is not finished: \u201c{0}\u201d stands in it", blank)


def slips(item: dict, entry: str) -> list[str]:
    """What a reference has a little otherwise than its work."""
    beside = twin(item) and not heavy(twin(item)) or renamed(item, entry)
    if beside or signed_by_others(item, entry) and is_gathered(item):
        return [near(item)]
    told = item.get("differs") or {}
    return [*_people(item, told), *_spelling(told), *_title(told), *_unnamed(told), *_when_and_where(item, told)]


def _people(item: dict, told: dict) -> Iterator[str]:
    if heavy(told):
        return
    there = called(told)
    if others := [one for one in strangers(told) if one not in there]:
        by = signed(item.get("people") or [])
        if len(others) > 1:
            yield Worded("{0} are none of its authors, who are {1}", listed(others), by)
        else:
            yield Worded("{0} is none of its authors, who are {1}", *others, by)
    yield from (Worded("{0} is called {1} there", ours, theirs) for ours, theirs in there.items())


def _spelling(told: dict) -> Iterator[str]:
    if len(told.get("spelt", ())) > 2:
        yield Worded("{0} are spelt otherwise there", listed(told["spelt"]))
        return
    for ours, theirs in zip(told.get("spelt", ()), told.get("written", ())):
        yield Worded("{0} is spelt {1} there", ours, signed([theirs]))


def _title(told: dict) -> Iterator[str]:
    for theirs, ours in told.get("title", ())[:2]:
        if theirs and ours:
            yield Worded("its title has \u201c{0}\u201d, not \u201c{1}\u201d", theirs, ours)
        elif theirs:
            yield Worded("its title has \u201c{0}\u201d as well", theirs)
        else:
            yield Worded("its title does not have \u201c{0}\u201d", ours)
    if printed := told.get("printed"):
        yield Worded(
            "it was printed with another title than that of arXiv, which the reference gives: \u201c{0}\u201d", printed
        )


def _unnamed(told: dict) -> Iterator[str]:
    if told.get("unsigned"):
        yield Worded("none of its authors is named")
    if told.get("missing"):
        yield Worded("{0} of its authors are not named", told["missing"])


def _when_and_where(item: dict, told: dict) -> Iterator[str]:
    if told.get("year"):
        yield Worded("it is of {0}", told["year"])
    if told.get("place"):  # a paper may have been printed twice
        yield Worded("the services have it in {0}, not in {1}", *told["place"])
    volume, page = told.get("volume"), told.get("page")
    if volume and page:
        yield Worded("the services have it in volume {0} and on page {1}", volume, page)
    elif volume:
        yield Worded("the services have it in volume {0}", volume)
    elif page:
        yield Worded("the services have it on page {0}", page)
    if item.get("there") and item.get("found"):
        yield Worded("its journal, volume and page are those of {0}", *taken_by_another(item).parts)


def unfound(item: dict, entry: str) -> str:
    """What is to be looked up by hand: a book or a report that no service has, and that gives no address, or a paper
    that is not printed yet, is in another language than English, or stands in a journal that none of them knows;
    whether it gives an address or not, for a page says nothing of a journal. That speaks against nothing."""
    why, outcome = item.get("why") or "", item.get("outcome")
    sought = outcome == "not-found" or outcome == "address" and is_paper(entry)
    if not sought or not why.startswith("not at ") or wrong_with(item, entry) or slips(item, entry):
        return ""
    if has_namesakes(item):
        return Worded("Several works have this very title: take the one that is meant")
    help_ = clue(item) or Worded("Many books, reports, web sites and papers in other languages are not there")
    return Worded("Not found at {0}: check it by hand. {1}", asked(why), help_)


def unanswered(item: dict) -> str:
    """What is not known of a reference yet, for a service did not answer; it is asked again."""
    missed = item.get("missed") or []
    return item.get("unreached") or (Worded("{0} did not answer", all_of(missed)) if missed else "")
