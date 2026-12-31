# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""What stands in the place that a reference gives."""

from __future__ import annotations

import re
from collections.abc import Callable

from ...references import (
    KNOWN,
    NUMBERED,
    Person,
    Title,
    closest,
    compare,
    fits,
    journal_in,
    may_be_one,
    pages_of,
    people_end,
    people_in,
    people_of,
    place_alone,
    place_in,
    signers,
    title_in,
    years_in,
)
from ...text import whole
from ..services import Record
from .agreement import has_number, names_journal, same_people, same_place
from .matching import is_other

FIRST_AUTHORS = 3  # so many are told of another work
YEARS = 3  # a place may be given with a year that is so many off, less one
FEW_VOLUMES = 4  # a journal with so many in a year numbers its papers in some other way


def in_its_place(papers: list[Record], entry: str) -> dict:
    """What a journal has where a reference says that its paper stands: another one on that page; or no such volume in
    that year."""
    volume, page = place_in(entry)
    if not volume:
        return {}
    volumes = sorted({one["volume"] for one in papers if one["volume"]}, key=lambda said: (len(said), said))
    if volume not in volumes:
        return {"volume": volume, "volumes": volumes} if 0 < len(volumes) < FEW_VOLUMES else {}
    there = [one for one in papers if one["volume"] == volume and _holds_page(one, page)]
    if not there:
        return {}
    one = max(there, key=lambda one: pages_of(one["pages"])[0])
    return {"volume": volume, "page": page, **_named(one)}


def _holds_page(work: Record, page: int) -> bool:
    first, last = pages_of(work["pages"])
    return 0 < first <= page <= last


def _named(work: Record) -> dict:
    people = work["people"]
    return {
        "title": work["title"].rstrip("."),
        "people": people[:FIRST_AUTHORS],
        "more": max(0, len(people) - FIRST_AUTHORS),
    }


def stands_there(work: Record, entry: str) -> bool:
    """Whether a work stands where a reference says that its own does: in that journal, in that volume and about that
    year, and from that page on. On page 1 there are many; and "L44" and "44" are two papers."""
    if title_in(entry):
        name, (volume, page) = journal_in(entry)[0], place_in(entry)
    else:
        name, _, volume, page = place_alone(entry)
    if not name or page < 2 or work["volume"] != volume or pages_of(work["pages"])[0] != page:
        return False
    if not _letters(work["pages"], page) & _letters(entry, page):
        return False
    years = years_in(entry)
    if work["year"] and years and all(abs(work["year"] - year) >= YEARS for year in years):
        return False
    return any(may_be_one(name, other, sure=True) for other in work["journal"].split(" | ") if other)


def _letters(said: str, page: int) -> set[str]:
    """What stands before the number of a page: "l" in "L44"; an "e" says nothing."""
    return {one.lower().strip("e") for one in re.findall(rf"\b([A-Za-z]{{0,2}})0*{page}\b", said)}


def in_that_place(records: list[Record], entry: str, title: str) -> Record | None:
    """The work of a reference among some, by its first author, its year and its place; or if it gives no title, the
    only one of which it has but the page otherwise."""
    there = next((one for one in records if same_people(one, entry) and same_place(one, entry)), None)
    if there:
        return {**there, "by": "place", "differs": compare(there, entry)}
    meant = [] if title else [one for one in records if is_meant(one, entry)]
    if len(meant) != 1:
        return None
    one = meant[0]
    page = {"page": one["pages"]} if _has_another_page(one, entry) else {}
    return {**one, "by": "place", "differs": {**compare(one, entry), **page}}


def _has_another_page(work: Record, entry: str) -> bool:
    """Whether the page that a reference gives is not one of the work; some give the number of the paper, and some its
    page."""
    (first, last), said = pages_of(work["pages"]), page_behind(entry, work["volume"])
    return first > 1 and said > 1 and not first <= said <= last and (first < NUMBERED) == (said < NUMBERED)


def page_behind(entry: str, volume: str) -> int:
    """The number that a reference without a title has behind the volume, which is its page; 0 if there is none."""
    behind = re.split(rf"\b{re.escape(volume)}\b", entry[people_end(entry, 0) :], maxsplit=1)[1:]
    said = re.sub(r"\([^()]*\)|\b(?:doi|https?|arXiv)\b.*", " ", behind[0]) if behind else ""
    return next((int(one) for one in re.findall(r"\d+", said) if int(one) not in years_in(entry)), 0)


def another(records: list[Record], entry: str, is_another: Callable[[Record, str], bool]) -> dict:
    """What is told of the first of the works that stand in the place of a reference, and are other ones, as
    `is_another` says; and if the reference gives no title, fewer than half of the people whom it names have signed
    that work, however they are spelt."""
    named = [] if title_in(entry) else people_in(entry[: people_end(entry, 0)])[0] or signers(entry, "")
    for one in records:
        # signed by nobody are "Contents", "Issue information"
        if one["people"] and is_another(one, entry) and not _have_signed(named, one):
            return {"volume": one["volume"], "page": pages_of(one["pages"])[0], **_named(one)}
    return {}


def _have_signed(named: list[Person], work: Record) -> bool:
    """Whether half of these people have signed a work."""
    return 2 * sum(any(fits(who, author) for author in people_of(work)) for who in named) >= max(1, len(named))


def is_unlike(work: Record, entry: str) -> bool:
    """Whether a work that stands in the place of a reference which nobody has is another one: another title, though of
    the same thing, and another first author."""
    if is_other(work, entry):
        return True
    if same_people(work, entry) is not False or whole(work["title"], entry):
        return False
    return closest(work["title"], entry)[0] < Title.NEAR


def on_that_page(work: dict, entry: str) -> bool:
    """Whether a work begins on the page that a reference gives: two papers of one name in one volume are told apart by
    it."""
    page = place_in(entry)[1]
    return page > 0 and pages_of(work.get("pages") or "")[0] == page


def is_meant(work: dict, entry: str) -> bool:
    """Whether a reference that gives no title is that of a work though its page is another one, or missing: all those
    whom it names have signed the work, two at least, and the year, the journal and the volume are the same."""
    named, people = people_in(entry[: people_end(entry, 0)])[0], people_of(work)
    return (
        len(named) > 1
        and all(any(fits(one, other) in KNOWN for other in people) for one in named)
        and bool(same_people(work, entry))
        and has_number(entry, work["volume"])
        and names_journal(entry, work["journal"])
    )


def is_in_another_journal(work: dict, entry: str) -> bool:
    """Whether a work has the first author, the year, the volume and the first page of a reference, and stands in a
    journal that it does not name. There may be another such work, so it is offered, and not taken for that of the
    reference."""
    return (
        bool(same_people(work, entry))
        and has_number(entry, work["volume"])
        and len(work["page"]) > 1
        and has_number(entry, work["page"])
        and not names_journal(entry, work["journal"])
    )
