# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""What was found out about a reference, in words. `item` is all that is known of it."""

from __future__ import annotations


def signed(people: list[str], more: int = 0) -> str:
    """The first authors of a work, as one says it: "Ann Smith, Bo Lee, Cy Roe and 4 others"."""
    said = [" ".join(reversed([part.strip() for part in one.split(",", 1)])).strip() for one in people]
    if len(said) > 4:
        said, more = said[:3], more + len(said) - 3
    if more:
        return f"{', '.join(said)} and {more} other{'s' * (more > 1)}"
    return " and ".join(filter(None, (", ".join(said[:-1]), said[-1] if said else "")))


def listed(names: list[str], most: int = 4) -> str:
    return ", ".join(names[:most]) + (f" and {len(names) - most} more" if len(names) > most else "")


def strangers(told: dict) -> list[str]:
    """The people of a reference who are none of the authors, or have another first name."""
    return [*told.get("others", ()), *told.get("names", ())]


def called(told: dict) -> dict[str, str]:
    """How the authors are called in the record whom a reference names with another first name."""
    return {ours: signed([theirs]) for ours, theirs in zip(told.get("names", ()), told.get("called", ())) if theirs}


def those_named(told: dict) -> str:
    """The people of a reference who are none of the authors, each with the author in whose place he stands."""
    there = called(told)
    return listed([f"{one} ({there[one]} there)" if one in there else one for one in strangers(told)])


def by_whom(one: dict) -> str:
    people, year = signed(one["people"], one["more"]) or "nobody named", one["year"] or "without a year"
    return f"\u201c{one['title']}\u201d by {people}, {year}"


def near(item: dict) -> str:
    """The work that comes closest to a reference that was not found, and what the reference has otherwise."""
    one = item.get("near")
    if not one:
        return ""
    told, what, at = one["differs"], by_whom(one), one["at"]
    if one.get("signed"):
        return f"{at} has another title of the same people, {what}"
    if told.get("place") and not told["place"][1]:
        journal = told["place"][0]
        return (
            f"{at} has a work of this author with the same year, volume and page in another journal, {journal}: {what}"
        )
    if told.get("title") and not one.get("misspelt"):
        return f"The closest that {at} has is {what}"
    unlike = _unlike(told)
    if one.get("misspelt"):
        return f"{at} has {what}; the reference gives this title with mistakes" + (f", {unlike}" if unlike else "")
    behind = what.rpartition("\u201d")[2].strip()
    return f"{at} has a work with this title {behind}; the reference gives {unlike or 'it otherwise'}"


def _unlike(told: dict) -> str:
    return " and ".join(["other authors"] * bool(strangers(told)) + ["another year"] * bool(told.get("year")))


def offered(item: dict) -> list[dict]:
    """The works that may be meant by a reference that was not found: what is told of each, and the number by which the
    person may take it."""
    if not item.get("near"):
        return []
    also = [{"says": f"{one['at']} has {by_whom(one)} as well", "take": one["take"]} for one in item.get("also") or []]
    return [{"says": near(item), "take": item["near"]["take"]}, *also]


def who_cites(item: dict) -> str:
    """Who else cites what nobody has: a clue where to look for it."""
    one = item.get("cited")
    if not one:
        return ""
    year, oldest = (
        one["since"][:4],
        f"\u201c{one['title']}\u201d by {signed(one['people'], one['more']) or 'nobody named'}",
    )
    if one["papers"] > 1:
        return f"{one['papers']} papers at {one['at']} cite it, the oldest of {year}: {oldest}"
    return f"{one['papers']} paper at {one['at']} cites it, of {year}: {oldest}"


def beside(item: dict) -> str:
    """Which other sources of the text cite it, and how."""
    one = item.get("beside")
    if not one:
        return ""
    return f"{listed(one['by'])} {'cite' if len(one['by']) > 1 else 'cites'} it as well: \u201c{one['said']}\u201d"


def clue(item: dict) -> str:
    """What may help to find by hand what nobody has: who else cites it, or that none of them has heard of the
    journal."""
    unheard = item.get("unheard")
    cited = ". ".join(filter(None, (beside(item), who_cites(item))))
    return cited or (f"None of them knows a journal called \u201c{unheard}\u201d" if unheard else "")


def in_its_place(item: dict) -> str:
    """What the journal of a paper that nobody has printed in that year, and what stands on that page."""
    if not item.get("journal"):
        return f". {taken}" if (taken := taken_by_another(item)) else ""
    one = {**(item.get("there") or {}), **item["journal"]}
    said = f", though {one['at']} has {one['papers']} papers that {one['name']} printed in {one['year']}"
    if one.get("volumes"):
        return f"{said}, in volume {' and '.join(one['volumes'])}, not {one['volume']}"
    if not one.get("title"):
        return said
    page = f"page {one['page']} of its volume {one['volume']}"
    return f"{said}; {page} is in {_title_and_people(one)}"


def taken_by_another(item: dict) -> str:
    """Whose place it is that a reference gives, if it is that of another work."""
    one = item.get("there")
    return f"Its journal, volume and page are those of {_title_and_people(one)}" if one else ""


def _title_and_people(one: dict) -> str:
    by = signed(one.get("people") or [], one.get("more") or 0)
    return f"\u201c{one['title']}\u201d" + (f" by {by}" if by else "")
