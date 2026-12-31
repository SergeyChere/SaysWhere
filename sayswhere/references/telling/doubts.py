# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""What the person is told of a reference. `item` is all that is known of it, `entry` are its words."""

from __future__ import annotations

from collections.abc import Iterator

from ..comparing import heavy
from ..reading import is_paper, unfinished
from .verdicts import is_gathered, nowhere, renamed, signed_by_others, twin
from .wording import (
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
CARE = (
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
    """That it was retracted, say; a notice may be registered twice."""
    notices = (notice for notice in item.get("notices") or [] if notice["type"] in SERIOUS)
    yield from dict.fromkeys(f"{notice['label']}, {notice['date']}".rstrip(", ") for notice in notices)


def _leads_elsewhere(item: dict) -> Iterator[str]:
    if item.get("other"):
        leads = "Its journal, volume and page lead" if item.get("by") == "place" else "Its number leads"
        what = "a work of the same people with another title" if item["other"] == "title" else "another work"
        yield f"{leads} to {what}: \u201c{item.get('title', '')}\u201d"
    if (why := item.get("why")) and not why.startswith("not at "):
        yield f"It does not exist: {why}"


def _has_other_authors(item: dict, entry: str) -> Iterator[str]:
    if heavy(told := item.get("differs") or {}):
        by = signed(item.get("people") or [])
        yield f"The work with this title is by {by}. The reference names others: {those_named(told)}"
    if signed_by_others(item, entry) and not is_gathered(item):
        yield near(item)


def _is_nowhere(item: dict, entry: str) -> Iterator[str]:
    if nowhere(item, entry):
        cited = "".join(f". {one}" for one in (beside(item), who_cites(item)) if one)
        yield f"No work with this title was found {item['why'].removeprefix('not ')}{in_its_place(item)}{cited}"
    elif item.get("there") and not item.get("found"):
        yield taken_by_another(item)


def _is_cited_otherwise(item: dict) -> Iterator[str]:
    if told := (item.get("cited") or {}).get("differs"):
        by = signed(item["cited"]["signed"])
        yield f"Other papers cite a work with this title by {by}. The reference names others: {those_named(told)}"


def _is_unfinished(entry: str) -> Iterator[str]:
    if blank := unfinished(entry):
        yield f"It is not finished: \u201c{blank}\u201d stands in it"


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
        yield f"{listed(others)} {'are' if len(others) > 1 else 'is'} none of its authors, who are {by}"
    yield from (f"{ours} is called {theirs} there" for ours, theirs in there.items())


def _spelling(told: dict) -> Iterator[str]:
    if len(told.get("spelt", ())) > 2:
        yield f"{listed(told['spelt'])} are spelt otherwise there"
        return
    for ours, theirs in zip(told.get("spelt", ()), told.get("written", ())):
        yield f"{ours} is spelt {signed([theirs])} there"


def _title(told: dict) -> Iterator[str]:
    for theirs, ours in told.get("title", ())[:2]:
        if theirs:
            yield f"its title has \u201c{theirs}\u201d" + (f", not \u201c{ours}\u201d" if ours else " as well")
        else:
            yield f"its title does not have \u201c{ours}\u201d"
    if printed := told.get("printed"):
        yield f"it was printed with another title than that of arXiv, which the reference gives: \u201c{printed}\u201d"


def _unnamed(told: dict) -> Iterator[str]:
    if told.get("unsigned"):
        yield "none of its authors is named"
    if told.get("missing"):
        yield f"{told['missing']} of its authors are not named"


def _when_and_where(item: dict, told: dict) -> Iterator[str]:
    if told.get("year"):
        yield f"it is of {told['year']}"
    if told.get("place"):  # a paper may have been printed twice
        yield "the services have it in {}, not in {}".format(*told["place"])
    numbers = (("volume", "in volume"), ("page", "on page"))
    if there := [f"{said} {told[key]}" for key, said in numbers if told.get(key)]:
        yield f"the services have it {' and '.join(there)}"
    if item.get("there") and item.get("found"):
        yield f"i{taken_by_another(item)[1:]}"


def unfound(item: dict, entry: str) -> str:
    """What is to be looked up by hand: a book or a report that no service has, and that gives no address, or a paper
    that is not printed yet, is in another language than English, or stands in a journal that none of them knows;
    whether it gives an address or not, for a page says nothing of a journal. That speaks against nothing."""
    why, outcome = item.get("why") or "", item.get("outcome")
    sought = outcome == "not-found" or outcome == "address" and is_paper(entry)
    if not sought or not why.startswith("not at ") or wrong_with(item, entry) or slips(item, entry):
        return ""
    help_ = clue(item) or "Many books, reports, web sites and papers in other languages are not there"
    return f"Not found {why.removeprefix('not ')}: check it by hand. {help_}"


def unanswered(item: dict) -> str:
    """What is not known of a reference yet, for a service did not answer; it is asked again."""
    missed = item.get("missed") or []
    return item.get("unreached") or (f"{' and '.join(missed)} did not answer" if missed else "")
