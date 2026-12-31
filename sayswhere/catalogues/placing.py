# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""What stands in the place that a reference gives."""

from __future__ import annotations

import re

from ..references import (
    KNOWN,
    NUMBERED,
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
from ..text import whole
from .agreement import has_number, names_journal, same_people, same_place
from .matching import is_other


def in_its_place(papers: list[dict], entry: str) -> dict:
    """What a journal has where a reference says that its paper stands: another one on that page; or no such volume in
    that year."""
    volume, page = place_in(entry)
    volumes = sorted({one["volume"] for one in papers if one["volume"]}, key=lambda said: (len(said), said))
    if not volume or volume not in volumes:
        return {"volume": volume, "volumes": volumes} if volume and 0 < len(volumes) < 4 else {}
    there = [
        one
        for one in papers
        if one["volume"] == volume and 0 < (pages := pages_of(one["pages"]))[0] <= page <= pages[1]
    ]
    one = max(there, key=lambda one: pages_of(one["pages"])[0], default=None)
    return (
        {
            "volume": volume,
            "page": page,
            "title": one["title"].rstrip("."),
            "people": one["people"][:3],
            "more": max(0, len(one["people"]) - 3),
        }
        if one
        else {}
    )


def stands_there(work: dict, entry: str) -> bool:
    """Whether a work stands where a reference says that its own does: in that journal, in that volume and about that
    year, and from that page on. On page 1 there are many; and "L44" and "44" are two papers."""
    (name, _), (volume, page) = journal_in(entry), place_in(entry)
    if not title_in(entry):
        name, _, volume, page = place_alone(entry)

    def letters(said):
        return {one.lower().strip("e") for one in re.findall(rf"\b([A-Za-z]{{0,2}})0*{page}\b", said)}

    return (
        bool(name)
        and page > 1
        and work["volume"] == volume
        and pages_of(work["pages"])[0] == page
        and bool(letters(work["pages"]) & letters(entry))
        and (not work["year"] or any(abs(work["year"] - year) < 3 for year in years_in(entry) or [work["year"]]))
        and any(may_be_one(name, other, sure=True) for other in work["journal"].split(" | ") if other)
    )


def in_that_place(records: list[dict], entry: str, title: str) -> dict | None:
    """The work of a reference among some, by its first author, its year and its place; or if it gives no title, the
    only one of which it has but the page otherwise."""
    there = [one for one in records if same_people(one, entry) and same_place(one, entry)]
    one = (
        there[0]
        if there
        else meant[0]
        if len(meant := [] if title else [one for one in records if is_meant(one, entry)]) == 1
        else None
    )
    first, last = pages_of(one["pages"]) if one else (0, 0)
    given = page_behind(entry, one["volume"]) if one else 0
    # some give the number of the paper, and some its page
    page = (
        {}
        if there or first < 2 or given < 2 or first <= given <= last or (first < NUMBERED) != (given < NUMBERED)
        else {"page": one["pages"]}
    )
    return {**one, "by": "place", "differs": {**compare(one, entry), **page}} if one else None


def page_behind(entry: str, volume: str) -> int:
    """The number that a reference without a title has behind the volume, which is its page; 0 if there is none."""
    behind = re.split(rf"\b{re.escape(volume)}\b", entry[people_end(entry, 0) :], maxsplit=1)[1:]
    said = re.sub(r"\([^()]*\)|\b(?:doi|https?|arXiv)\b.*", " ", behind[0]) if behind else ""
    return next((int(one) for one in re.findall(r"\d+", said) if int(one) not in years_in(entry)), 0)


def another(records: list[dict], entry: str, other) -> dict:
    """What is told of the first of the works that stand in the place of a reference, and are `other` ones (`is_other`,
    `is_unlike`); and if the reference gives no title, fewer than half of the people whom it names have signed that
    work, however they are spelt."""
    named = [] if title_in(entry) else people_in(entry[: people_end(entry, 0)])[0] or signers(entry, "")

    def signed(work):
        return 2 * sum(any(fits(who, author) for author in people_of(work)) for who in named) >= max(1, len(named))

    # signed by nobody are "Contents", "Issue information"
    one = next((one for one in records if one["people"] and other(one, entry) and not signed(one)), None)
    return (
        {
            "volume": one["volume"],
            "page": pages_of(one["pages"])[0],
            "title": one["title"].rstrip("."),
            "people": one["people"][:3],
            "more": max(0, len(one["people"]) - 3),
        }
        if one
        else {}
    )


def is_unlike(work: dict, entry: str) -> bool:
    """Whether a work that stands in the place of a reference which nobody has is another one: another title, though of
    the same thing, and another first author."""
    return (
        is_other(work, entry)
        or same_people(work, entry) is False
        and not whole(work["title"], entry)
        and closest(work["title"], entry)[0] < Title.NEAR
    )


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
