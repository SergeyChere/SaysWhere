# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""What the person is told of a reference itself, whatever phrase cites it:

    wrong_with(item, entry)    # what is wrong with it: it was retracted, its number leads to another work, nobody has such a paper
    slips(item, entry)         # what it says a little otherwise than the work: a name, a word of the title, the year, the journal
    mixed_up(item, entry, ..)  # with which other reference of the list it may be mixed up
    unfound(item, entry)       # why it was not found, where that speaks against nothing
    unanswered(item)           # which service did not answer, so that not all of this is known yet

`item` is what reader.Reader knows of the source, `entry` the words of the reference. No sentence here says that a reference is
made up: each says what was asked, of whom, and what the answer was. tests/invented.py measures how often a made-up reference is
told of, and how often a real one."""

from __future__ import annotations

from .compare import HOW, fits, heavy, may_be_one, people_of, same_hands
from .entries import (
    SITES,
    is_bare,
    is_paper,
    is_preprint,
    journal_in,
    never_listed,
    place_in,
    seldom_listed,
    unfinished,
    whole,
)

TALKING = "2022-12"  # since that month everybody can have references made up by a language model
SERIOUS = ("retraction", "withdrawal", "removal", "expression_of_concern")  # notices that say something is wrong
# tests/invented.py measures them
CARE = (
    "So the services say that know papers. Of 100 right references 4 or so stand here all the same: look before you "
    "write it."
)


def signed(people: list[str], more: int = 0) -> str:
    """The first authors of a work, as one says it: "Ann Smith, Bo Lee, Cy Roe and 4 others"."""
    said = [" ".join(reversed([part.strip() for part in one.split(",", 1)])).strip() for one in people]
    more += len(said) - 3 if len(said) > 4 else 0
    said = said[:3] if len(said) > 4 else said
    return (
        ", ".join(said) + f" and {more} other{'s' * (more > 1)}"
        if more
        else " and ".join(filter(None, (", ".join(said[:-1]), said[-1] if said else "")))
    )


def listed(names: list[str], most: int = 4) -> str:
    return ", ".join(names[:most]) + (f" and {len(names) - most} more" if len(names) > most else "")


def strangers(told: dict) -> list[str]:
    return [*told.get("others", ()), *told.get("names", ())]


def called(told: dict) -> dict[str, str]:
    """How the authors are called in the record whom a reference names with another first name."""
    return {ours: signed([theirs]) for ours, theirs in zip(told.get("names", ()), told.get("called", ())) if theirs}


def those_named(told: dict) -> str:
    """The people of a reference who are none of the authors, each with the author in whose place he stands."""
    there = called(told)
    return listed([f"{one} ({there[one]} there)" if one in there else one for one in strangers(told)])


def near(item: dict) -> str:
    """The work that comes closest to a reference that was not found, and what the reference has otherwise."""
    one = item.get("near")
    if not one:
        return ""
    told, what = one["differs"], by_whom(one)
    if one.get("signed"):
        return f"{one['at']} has another title of the same people, {what}"
    if told.get("place") and not told["place"][1]:
        return f"{one['at']} has a work of this author with the same year, volume and page in another journal, {told['place'][0]}: {what}"
    if told.get("title") and not one.get("misspelt"):
        return f"The closest that {one['at']} has is {what}"
    unlike = " and ".join(
        what for what, so in (("other authors", strangers(told)), ("another year", told.get("year"))) if so
    )
    if one.get("misspelt"):
        return f"{one['at']} has {what}; the reference gives this title with mistakes" + (
            f", {unlike}" if unlike else ""
        )
    return f"{one['at']} has a work with this title {what.rpartition(chr(0x201D))[2].strip()}; the reference gives {unlike or 'it otherwise'}"


def by_whom(one: dict) -> str:
    return f"\u201c{one['title']}\u201d by {signed(one['people'], one['more']) or 'nobody named'}, {one['year'] or 'without a year'}"


def offered(item: dict) -> list[dict]:
    """The works that may be meant by a reference that was not found: what is told of each, and the number by which the
    person may take it."""
    return (
        [
            {"says": near(item), "take": item["near"]["take"]},
            *(
                {"says": f"{one['at']} has {by_whom(one)} as well", "take": one["take"]}
                for one in item.get("also") or []
            ),
        ]
        if near(item)
        else []
    )


def twin(item: dict) -> dict:
    """What a reference has otherwise than the work with its very title, or with that title but for mistakes of the pen,
    which is not taken for it: other authors, another year."""
    one = item.get("near")
    return one["differs"] if one and (one.get("misspelt") or not one["differs"].get("title")) else {}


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
    given a new one. A paper that was printed is not, but somebody may have cited it with a word or two told otherwise,
    "yig/pt", if he has all the people, the year and the rest of the title right. If the two titles have nothing in
    common, the reference has to say that it is a preprint, and five people at least have to be the same."""
    one = item.get("near")
    if not (one and (told := one["differs"]).get("title")):
        return False
    if one.get("kind") != "preprint":
        other, all_ = sum(len(theirs.split()) for theirs, _ in told["title"]), len(one["title"].split())
        return (
            told.get("met") == told.get("of", 0) > 2
            and not {"year", "place", "missing"} & {*told}
            and other <= 0.3 * all_
        )
    return same_hands(told) or one.get("signed", 0) >= 5 and is_preprint(entry)


def nowhere(item: dict, entry: str) -> bool:
    """Whether none of the services has what a reference says that it is, a paper, nor one like it by the same people.
    All the services have to have answered. What stands at an address of its own, not at a publisher's, is to be looked
    at there, and what others cited before a language model could invent it was not invented by one. If one of the
    services knows the journal, it tells something if it has the others of that year, however old they are, and nothing
    if it has not; nor if none has ever heard of the journal."""
    apart = item.get("outcome") == "address" and not SITES.search(item.get("link") or "")
    if (
        not (item.get("why") or "").startswith("not at ")
        or item.get("missed")
        or twin(item)
        or renamed(item, entry)
        or apart
        or never_listed(entry)
        or cited_before(item)
        or item.get("unheard")
    ):
        return False
    # which has what the others seldom do: what everybody cites without saying where it is
    asked = "OpenAlex" in item["why"]
    return (
        item["journal"]["all"]
        if item.get("journal")
        else not seldom_listed(entry) and (is_paper(entry) or asked and is_bare(entry))
    )


def cited_before(item: dict) -> bool:
    """Whether a paper from the time before language models cites what nobody has, and gives it the same authors."""
    one = item.get("cited") or {}
    return "" < one.get("since", "") < TALKING and not one.get("differs")


def who_cites(item: dict) -> str:
    """Who else cites what nobody has: a clue where to look for it."""
    one = item.get("cited")
    if not one:
        return ""
    several = one["papers"] > 1
    return (
        f"{one['papers']} paper{'s' * several} at {one['at']} cite{'s' * (not several)} it, "
        + (f"the oldest of {one['since'][:4]}: " if several else f"of {one['since'][:4]}: ")
        + f"\u201c{one['title']}\u201d by {signed(one['people'], one['more']) or 'nobody named'}"
    )


def clue(item: dict) -> str:
    """What may help to find by hand what nobody has: who else cites it, or that none of them has heard of the journal."""
    return who_cites(item) or (
        f"None of them knows a journal called \u201c{item['unheard']}\u201d" if item.get("unheard") else ""
    )


def in_its_place(item: dict) -> str:
    """What the journal of a paper that nobody has printed in that year, and what stands on that page."""
    one = {**(item.get("there") or {}), **(item.get("journal") or {})}
    if not item.get("journal"):
        return f". {taken}" if (taken := taken_by_another(item)) else ""
    said = f", though {one['at']} has {one['papers']} papers that {one['name']} printed in {one['year']}"
    if one.get("volumes"):
        return f"{said}, in volume {' and '.join(one['volumes'])}, not {one['volume']}"
    by = signed(one.get("people") or [], one.get("more") or 0)
    return said + (
        f"; page {one['page']} of its volume {one['volume']} is in \u201c{one['title']}\u201d"
        + (f" by {by}" if by else "")
        if one.get("title")
        else ""
    )


def taken_by_another(item: dict) -> str:
    """Whose place it is that a reference gives, if it is that of another work."""
    one = item.get("there")
    return (
        f"Its journal, volume and page are those of \u201c{one['title']}\u201d"
        + (f" by {by}" if (by := signed(one["people"], one["more"])) else "")
        if one
        else ""
    )


def wrong_with(item: dict, entry: str) -> list[str]:
    """What is wrong with a reference itself, as the services tell it."""
    # a notice may be registered twice
    out = [
        *dict.fromkeys(
            f"{n['label']}, {n['date']}".rstrip(", ") for n in item.get("notices") or [] if n["type"] in SERIOUS
        )
    ]
    if item.get("other"):
        leads = "Its journal, volume and page lead" if item.get("by") == "place" else "Its number leads"
        what = "a work of the same people with another title" if item["other"] == "title" else "another work"
        out.append(f"{leads} to {what}: \u201c{item.get('title', '')}\u201d")
    if (why := item.get("why")) and not why.startswith("not at "):
        out.append(f"It does not exist: {why}")
    if heavy(told := item.get("differs") or {}):
        out.append(
            f"The work with this title is by {signed(item.get('people') or [])}. The reference names others: {those_named(told)}"
        )
    if signed_by_others(item, entry) and not is_gathered(item):
        out.append(near(item))
    if nowhere(item, entry):
        out.append(
            f"No work with this title was found {item['why'].removeprefix('not ')}{in_its_place(item)}"
            + f". {who_cites(item)}" * bool(item.get("cited"))
        )
    elif item.get("there") and not item.get("found"):
        out.append(taken_by_another(item))
    if told := (item.get("cited") or {}).get("differs"):
        out.append(
            f"Other papers cite a work with this title by {signed(item['cited']['signed'])}. The reference names others: {those_named(told)}"
        )
    if blank := unfinished(entry):
        out.append(f"It is not finished: \u201c{blank}\u201d stands in it")
    return out


def slips(item: dict, entry: str) -> list[str]:
    """What a reference has a little otherwise than its work."""
    told, out = item.get("differs") or {}, []
    if (
        twin(item)
        and not heavy(twin(item))
        or renamed(item, entry)
        or signed_by_others(item, entry)
        and is_gathered(item)
    ):
        return [near(item)]
    if not heavy(told):
        there = called(told)
        if others := [one for one in strangers(told) if one not in there]:
            out.append(
                f"{listed(others)} {'are' if len(others) > 1 else 'is'} none of its authors, who are {signed(item.get('people') or [])}"
            )
        out += [f"{ours} is called {theirs} there" for ours, theirs in there.items()]
    if len(told.get("spelt", ())) > 2:
        out.append(f"{listed(told['spelt'])} are spelt otherwise there")
    else:
        out += [
            f"{ours} is spelt {signed([theirs])} there"
            for ours, theirs in zip(told.get("spelt", ()), told.get("written", ()))
        ]
    for theirs, ours in told.get("title", ())[:2]:
        out.append(
            f"its title does not have \u201c{ours}\u201d"
            if not theirs
            else f"its title has \u201c{theirs}\u201d" + (f", not \u201c{ours}\u201d" if ours else " as well")
        )
    if told.get("printed"):
        out.append(
            f"it was printed with another title than that of arXiv, which the reference gives: \u201c{told['printed']}\u201d"
        )
    if told.get("unsigned"):
        out.append("none of its authors is named")
    if told.get("missing"):
        out.append(f"{told['missing']} of its authors are not named")
    if told.get("year"):
        out.append(f"it is of {told['year']}")
    if told.get("place"):
        # a paper may have been printed twice
        out.append("the services have it in {}, not in {}".format(*told["place"]))
    if there := [
        f"{said} {told[key]}" for key, said in (("volume", "in volume"), ("page", "on page")) if told.get(key)
    ]:
        out.append(f"the services have it {' and '.join(there)}")
    if item.get("there") and item.get("found"):
        out.append(f"i{taken_by_another(item)[1:]}")
    return out


def mixed_up(item: dict, entry: str, others: list[tuple[str, dict, str]]) -> str:
    """Whether what a reference has otherwise than its work is that of another one in the same list: the people, two of
    them at least, the journal, the volume and the page, or the work to which its number leads. `others`: what each is
    called, what is known of it, its words."""
    told = item.get("differs") or twin(item)
    strange = people_of({"people": strangers(told)})
    for called, its, words in others:
        # of a work that is only near no more than three are known
        people = people_of(its if its.get("people") else its.get("near") or {})
        if sum(any(fits(one, other) in HOW[2:] for other in people) for one in strange) >= max(
            2, min(len(strange), len(people))
        ):
            return f"it may be mixed up with {called}: the people whom it names are the authors of that one"
        if (
            told.get("place")
            and place_in(words) == place_in(entry)
            and may_be_one(journal_in(words)[0], told["place"][1])
        ):
            return f"it may be mixed up with {called}, which says the same of where it was printed"
        if item.get("other") and item.get("title") and whole(item["title"], words):
            return f"it may be mixed up with {called}, which has the title of that work"
    return ""


def unfound(item: dict, entry: str) -> str:
    """What is to be looked up by hand: a book or a report that no service has, and that gives no address, or a paper
    that is not printed yet, is in another language than English, or stands in a journal that none of them knows;
    whether it gives an address or not, for a page says nothing of a journal. That speaks against nothing."""
    why, sought = (
        item.get("why") or "",
        item.get("outcome") == "not-found" or item.get("outcome") == "address" and is_paper(entry),
    )
    return (
        f"Not found {why.removeprefix('not ')}: check it by hand. {clue(item) or 'Many books, reports, web sites and papers in other languages are not there'}"
        if sought and why.startswith("not at ") and not wrong_with(item, entry) and not slips(item, entry)
        else ""
    )


def unanswered(item: dict) -> str:
    """What is not known of a reference yet, for a service did not answer; it is asked again."""
    missed = item.get("missed") or []
    return item.get("unreached") or (f"{' and '.join(missed)} did not answer" if missed else "")
