# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""A reference beside the record of a work."""

from __future__ import annotations

import re

from ..text import plainly
from .authors import authors_of
from .beginnings import WORD
from .journals import elsewhere, misplaced
from .kinds import NUMBERS, PRINTED, SHORT, is_paper
from .letters import spelt_out, spread, whole
from .names import HOW, called_there, fits, forms, in_one_alphabet, is_crowd, people_of
from .people import LOST, is_group
from .places import place_in, years_in
from .spelling import NEAR, closest, is_misspelt, is_trifle, words_apart
from .titles import title_at

WITHIN = re.compile(r"[,.;]\s*[Ii]n:?\s")


def restored(title: str, given: str) -> str:
    """The title of a record; as the reference gives it, if nothing differs but letters that the record has lost:
    "M\ufffdwen"."""
    letters = [re.escape(spread(part)[0]) for part in re.split(f"{LOST}+", title)]
    return given if len(letters) > 1 and re.fullmatch(".".join(letters), spread(given)[0]) else title


def compare(work: dict, entry: str) -> dict:
    """What a reference says otherwise than the record of a work: "title", the words that differ; "others", the people
    who are none of its authors, and "names", those with another first name, with what the record "called" them, if they
    are the same people; "spelt", the names that are spelt otherwise, and how they are "written" in the record; "met",
    how many of those named are its authors, and "of" how many; "missing", how many authors are not named, with nothing
    to say so, and "unsigned", that none is; "year", the work's; "place", where it was printed, and where the reference
    says so, or "volume" and "page", those of the same journal in which it stands. `work`: "title", "people" (its
    authors, "Family, First" or "First Family") and "year"; "journal", "volume" and "pages" if they are known."""
    out: dict = {}
    at = title_at(entry)
    title = restored(work["title"], entry[slice(*at)] if at else "")
    place, differ, renamed = whole(title, entry), [], False
    if not place:
        share, *place, differ = closest(title, entry)
        renamed = share < NEAR
        if renamed and not (place := at):
            return {}
        want, have = ({spelt_out(word) for word in WORD.findall(one) if len(word) > 2} for one in (title, entry))
        if at and len(want & have) < 0.85 * len(want) and is_misspelt(title, entry):
            # known by its letters alone: that is always told
            renamed, place, differ = False, at, words_apart(title, entry[slice(*at)])
        said = {plainly(word) for word in WORD.findall(entry[slice(*place)])}
        # a journal stands where others give the title
        if renamed and (len(said) < 3 or said <= {plainly(word) for word in WORD.findall(work.get("journal") or "")}):
            renamed = False
        elif renamed:
            differ = [[title, entry[slice(*place)]]]
    if differ := [pair for pair in differ if not is_trifle(*pair, title, entry, place, work.get("journal") or "")]:
        out["title"] = differ
    if not same_year(work, entry) and not work.get("anew"):
        out["year"] = work["year"]
    if other := elsewhere(work, entry):
        out["place"] = other
    elif at:
        out.update(misplaced(work, entry))
    if WITHIN.search(entry, 0, place[0]):  # "B. Roe, in: A. Lee (Ed.), The book of boats": the book that holds the work
        return out
    people = people_of(work)
    # a team, and those in it
    people = (
        [one for one in people if not is_group(one)]
        if not all(map(is_group, people[1:]))
        else []
        if any(map(is_group, people[:1]))
        else people
    )
    # a name may stand before the title with nothing between them, and one behind that of the record, "Memoir on boats,
    # by M. Roe"
    if "title" in out:
        known = {plainly(word) for one in people for word in one.words}
        by = known.union(map(plainly, WORD.findall(entry[: place[0]])), ("by", "par", "von", "m", "mr", "dr"))
        out["title"] = [
            [theirs, ours]
            for theirs, ours in out["title"]
            if theirs and ours or not (by if theirs else known).issuperset(map(plainly, WORD.findall(theirs or ours)))
        ]
        out = {key: value for key, value in out.items() if value}
    start = place[0]
    if (
        at
        and at[0] < start
        and not {form for word in WORD.findall(entry[at[0] : start]) for form in forms(word)}
        & {form for one in people for name in one.words for form in forms(name)}
    ):
        start = at[0]  # what stands between is no person, but a conference, say
    named, more = authors_of(entry, start, place[1])
    if people and not named and not more and not re.search(r"[^\W\d_]", entry[:start]):
        behind = {form for word in {*WORD.findall(entry[place[0] :])} - {*WORD.findall(title)} for form in forms(word)}
        met = [any(forms(name) & behind for name in one.family or one.words[-1:]) for one in people]
        if met[0]:  # "Boats of paper Ann Roe and Bo Lee J. Ponds 5, 1 (2010)"
            out["met"] = out["of"] = sum(met)
        elif is_paper(entry):  # a page of the web is often signed by nobody
            out["unsigned"] = True
    named = [one for one in named if not is_group(one, alone=not more)]  # "Smith et al." is a person
    if named and people and in_one_alphabet(named, people):
        more = more or any(is_crowd(one, people) for one in named)
        fit = [[fits(one, other) for other in people] for one in named]
        found = ["same" if is_crowd(one, people) else max(how, key=HOW.index) for one, how in zip(named, fit)]
        others, names, spelt = ([one.said for one, how in zip(named, found) if how == what] for what in HOW[:3])
        if any(found) and (work.get("kind") == "book" or len(people) == 1 and (work.get("year") or 0) < 2010):
            # of a book the services seldom name all the authors, and of some old papers the first alone
            others, names, spelt, people = [], [], [], named
        if others and len(people) < 100:  # OpenAlex tells no more than a hundred
            out["others"] = others
        if names:
            out["names"] = names
            called = {
                one.said: called_there(n, fit, people, work["people"])
                for n, (one, how) in enumerate(zip(named, found))
                if how == HOW[1]
            }
            out["called"] = [called[name] for name in names]
        if spelt:
            out["spelt"], theirs = (
                spelt,
                [people[how.index(HOW[2])].said for one, how in zip(named, fit) if one.said in spelt and HOW[2] in how],
            )
            out["written"] = [
                next((name for name in work["people"] if name.replace(",", " ").split() == said.split()), said)
                for said in theirs
            ]
        out["met"], out["of"] = len(named) - len(others) - len(names), len(named)
        if not more and len(people) > len(named) + 1 and len(people) <= 30:
            out["missing"] = len(people) - len(named)
    # of another title the people have to be the same
    return {} if renamed and not (same_hands(out) and out["met"] > 1) else out


def same_year(work: dict, entry: str) -> bool:
    """Whether a reference may give the year of a work, give or take one: a preprint is printed up to five years later,
    and a book anew at any time; some journals print a paper two years after they have shown it, and the year is right
    where its page is; a year before that of arXiv, which knows the day, is that of the conference or the journal which
    the reference names, or the paper has one of the first numbers of January. True where either has none."""
    years = years_in(entry)
    if not work.get("year") or not years:
        return True
    printed = str(place_in(entry)[1]) == next(iter(re.findall(r"[1-9]\d*", work.get("pages") or "")), "1") != "1"
    last = {"preprint": work["year"] + 5, "book": 2100}.get(work.get("kind", ""), work["year"] + 1 + printed)
    number = (work.get("ids") or {}).get("arxiv") or ""
    first = work["year"] - (
        not number
        or bool(re.match(r"\d\d01\.0[01]", number))
        or any(one.search(entry) for one in (PRINTED, SHORT, NUMBERS))
    )
    return any(first <= year <= last for year in years)


def heavy(told: dict) -> bool:
    """Whether so much differs that a slip of the pen is no longer likely: more than a third of the people named are
    none of the authors, or two of up to sixteen, for what a conference prints may have an author more, or less, than
    the preprint had. One of several who has the family name of an author, and another initial, is half a one: "A. Roe"
    may be called Fred. So is one whose first name is written out as another, if he has the place of that author in the
    list, and nobody else is a stranger there."""
    names, short = told.get("names", ()), lambda name: sum(len(word) > 1 for word in WORD.findall(name)) < 2
    slip = len(names) == 1 and not told.get("others") and any(told.get("called", ()))
    others = len(told.get("others", ())) + sum(0.5 if told["of"] > 1 and (short(name) or slip) else 1 for name in names)
    return others >= 2 and 8 * others >= told["of"] or others >= 1 and 3 * others > told["of"]


def same_hands(told: dict) -> bool:
    """Whether at least half of the people whom a reference names are authors of the work."""
    return told.get("met", 0) > 0 and 2 * told["met"] >= told["of"]


def differs(told: dict) -> bool:
    return any(
        told.get(what)
        for what in ("title", "others", "names", "unsigned", "spelt", "missing", "year", "place", "volume", "page")
    )
