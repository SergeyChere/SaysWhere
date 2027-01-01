# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 SergeyChere
"""What was found out about a reference, in words. `item` is all that is known of it."""

from __future__ import annotations

from ...text import Worded, joined


def all_of(names: list[str]) -> str:
    return Worded("{0} and {1}", ", ".join(names[:-1]), names[-1]) if names[1:] else "".join(names)


def signed(people: list[str], more: int = 0) -> str:
    """The first authors of a work, as one says it: "Ann Smith, Bo Lee, Cy Roe and 4 others"."""
    said = [" ".join(reversed([part.strip() for part in one.split(",", 1)])).strip() for one in people]
    if len(said) > 4:
        said, more = said[:3], more + len(said) - 3
    if more == 1:
        return Worded("{0} and 1 other", ", ".join(said))
    if more:
        return Worded("{0} and {1} others", ", ".join(said), more)
    return all_of(said)


def listed(names: list[str], most: int = 4) -> str:
    first = joined(names[:most])
    return Worded("{0} and {1} more", first, len(names) - most) if len(names) > most else first


def strangers(told: dict) -> list[str]:
    """The people of a reference who are none of the authors, or have another first name."""
    return [*told.get("others", ()), *told.get("names", ())]


def called(told: dict) -> dict[str, str]:
    """How the authors are called in the record whom a reference names with another first name."""
    return {ours: signed([theirs]) for ours, theirs in zip(told.get("names", ()), told.get("called", ())) if theirs}


def those_named(told: dict) -> str:
    """The people of a reference who are none of the authors, each with the author in whose place he stands."""
    there = called(told)
    return listed([Worded("{0} ({1} there)", one, there[one]) if one in there else one for one in strangers(told)])


def _by_whom(one: dict) -> tuple[str, str]:
    people = signed(one["people"], one["more"]) or Worded("nobody named")
    return people, one["year"] or Worded("without a year")


def _work(one: dict) -> str:
    return Worded("\u201c{0}\u201d by {1}, {2}", one["title"], *_by_whom(one))


def near(item: dict) -> str:
    """The work that comes closest to a reference that was not found, and what the reference has otherwise."""
    one = item.get("near")
    if not one:
        return ""
    told, at = one["differs"], one["at"]
    if one.get("signed"):
        return Worded("{0} has another title of the same people, {1}", at, _work(one))
    if told.get("place") and not told["place"][1]:
        return Worded(
            "{0} has a work of this author with the same year, volume and page in another journal, {1}: {2}",
            at,
            told["place"][0],
            _work(one),
        )
    if told.get("title") and not one.get("misspelt"):
        return Worded("The closest that {0} has is {1}", at, _work(one))
    if not told:  # there was a title and no more
        return Worded("{0} has a work with this title by {1}, {2}", at, *_by_whom(one))
    return _under_its_title(one, _unlike(told))


def _under_its_title(one: dict, unlike: str) -> str:
    """`unlike`: what else the reference has otherwise."""
    at, people, year = one["at"], *_by_whom(one)
    if one.get("misspelt"):
        said = Worded("{0} has {1}; the reference gives this title with mistakes", at, _work(one))
        return joined([said, unlike]) if unlike else said
    if unlike:
        return Worded("{0} has a work with this title by {1}, {2}; the reference gives {3}", at, people, year, unlike)
    return Worded("{0} has a work with this title by {1}, {2}; the reference gives it otherwise", at, people, year)


def _unlike(told: dict) -> str:
    if not strangers(told):
        return Worded("another year") if told.get("year") else ""
    return Worded("other authors and another year") if told.get("year") else Worded("other authors")


def offered(item: dict) -> list[dict]:
    """The works that may be meant by a reference that was not found: what is told of each, and the number by which the
    person may take it."""
    if not item.get("near"):
        return []
    also = [
        {"says": Worded("{0} has {1} as well", one["at"], _work(one)), "take": one["take"]}
        for one in item.get("also") or []
    ]
    return [{"says": near(item), "take": item["near"]["take"]}, *also]


def who_cites(item: dict) -> str:
    """Who else cites what nobody has: a clue where to look for it."""
    one = item.get("cited")
    if not one:
        return ""
    people = signed(one["people"], one["more"]) or Worded("nobody named")
    papers, at, year, oldest = one["papers"], one["at"], one["since"][:4], _signed_work(one["title"], people)
    if papers > 1:
        return Worded("{0} papers at {1} cite it, the oldest of {2}: {3}", papers, at, year, oldest)
    return Worded("1 paper at {0} cites it, of {1}: {2}", at, year, oldest)


def beside(item: dict) -> str:
    """Which other sources of the text cite it, and how."""
    one = item.get("beside")
    if not one:
        return ""
    if len(one["by"]) > 1:
        return Worded("{0} cite it as well: \u201c{1}\u201d", listed(one["by"]), one["said"])
    return Worded("{0} cites it as well: \u201c{1}\u201d", *one["by"], one["said"])


def clue(item: dict) -> str:
    """What may help to find by hand what nobody has: who else cites it, or that none of them has heard of the
    journal."""
    unheard, cited = item.get("unheard"), [one for one in (beside(item), who_cites(item)) if one]
    if cited:
        return joined(cited, ". ")
    return Worded("None of them knows a journal called \u201c{0}\u201d", unheard) if unheard else ""


def asked(why: str) -> str:
    """The services that do not have it, out of "not at Crossref, DataCite or arXiv"."""
    first, either, last = why.removeprefix("not at ").rpartition(" or ")
    return Worded("{0} or {1}", first, last) if either else last


def in_its_place(item: dict) -> str:
    """What the journal of a paper that nobody has printed in that year, and what stands on that page."""
    if not item.get("journal"):
        return Worded(". {0}", taken) if (taken := taken_by_another(item)) else ""
    one = {**(item.get("there") or {}), **item["journal"]}
    said = Worded(
        ", though {0} has {1} papers that {2} printed in {3}", one["at"], one["papers"], one["name"], one["year"]
    )
    if one.get("volumes"):
        return Worded("{0}, in volume {1}, not {2}", said, all_of(one["volumes"]), one["volume"])
    if not one.get("title"):
        return said
    work = _title_and_people(one)
    return Worded("{0}; page {1} of its volume {2} is in {3}", said, one["page"], one["volume"], work)


def taken_by_another(item: dict) -> str:
    """Whose place it is that a reference gives, if it is that of another work."""
    one = item.get("there")
    return Worded("Its journal, volume and page are those of {0}", _title_and_people(one)) if one else ""


def _title_and_people(one: dict) -> str:
    by = signed(one.get("people") or [], one.get("more") or 0)
    return _signed_work(one["title"], by) if by else Worded("\u201c{0}\u201d", one["title"])


def _signed_work(title: str, people: str) -> str:
    return Worded("\u201c{0}\u201d by {1}", title, people)
