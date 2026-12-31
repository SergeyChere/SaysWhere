# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The people whom a reference names beside the authors of a work."""

from __future__ import annotations

from ...text import spellings
from ..reading import Person, is_group
from .limits import People
from .names import ALIKE, ANOTHER, HOW, OTHER_FIRST_NAME, THE_SAME, fits, is_one, people_of

KNOWN = (ALIKE, THE_SAME)  # how somebody fits who is the author


class Signatures:
    """The people of a reference, each beside the author whom he fits best. `more`: the reference says that there are
    others, "et al."."""

    def __init__(self, work: dict, named: list[Person], people: list[Person], more: bool):
        self.work, self.named, self.people = work, named, people
        self.fit = [[fits(one, other) for other in people] for one in named]
        crowds = [is_crowd(one, people) for one in named]
        self.found = [THE_SAME if crowd else max(how, key=HOW.index) for crowd, how in zip(crowds, self.fit)]
        self.more = more or any(crowds)
        if self._are_not_all_known():
            self.found, self.people = [], named

    def _are_not_all_known(self) -> bool:
        """Of a book the services seldom name all the authors, and of some old papers the first alone."""
        alone = len(self.people) == 1 and (self.work.get("year") or 0) < People.ONE_ALONE_BEFORE
        return any(self.found) and (self.work.get("kind") == "book" or alone)

    def differences(self) -> dict:
        """What there is to tell: see `Differences`."""
        others, names, spelt = (self._found(how) for how in (ANOTHER, OTHER_FIRST_NAME, ALIKE))
        told: dict = {}
        if others and len(self.people) < People.KNOWN_UP_TO:
            told["others"] = others
        if names:
            told |= {"names": names, "called": self._called(names)}
        if spelt:
            told |= {"spelt": spelt, "written": self._written(spelt)}
        told |= {"met": len(self.named) - len(others) - len(names), "of": len(self.named)}
        if not self.more and len(self.named) + 1 < len(self.people) <= People.MISSING_UP_TO:
            told["missing"] = len(self.people) - len(self.named)
        return told

    def _found(self, how: str) -> list[str]:
        return [one.said for one, found in zip(self.named, self.found) if found == how]

    def _called(self, names: list[str]) -> list[str]:
        """How the record calls those whom the reference gives another first name."""
        called = {
            one.said: called_there(n, self.fit, self.people, self.work["people"])
            for n, (one, how) in enumerate(zip(self.named, self.found))
            if how == OTHER_FIRST_NAME
        }
        return [called[name] for name in names]

    def _written(self, spelt: list[str]) -> list[str]:
        """How the record writes the names that the reference spells otherwise."""
        theirs = [
            self.people[how.index(ALIKE)].said
            for one, how in zip(self.named, self.fit)
            if one.said in spelt and ALIKE in how
        ]
        return [_as_recorded(said, self.work["people"]) or said for said in theirs]


def _as_recorded(said: str, names: list[str]) -> str:
    return next((name for name in names if name.replace(",", " ").split() == said.split()), "")


def called_there(n: int, fit: list[list[str]], people: list[Person], names: list[str]) -> str:
    """How a record calls the author whom a reference names with another first name: the one with his family name who
    has his place in the list, counted from its beginning or its end, or beside one whom both know; "" if that is
    somebody else, whose family name is as common. `names`: the authors as the record has them, "Family, First"."""

    def knows(i: int, k: int) -> bool:
        return 0 <= i < len(fit) and 0 <= k < len(people) and fit[i][k] in KNOWN

    def has_the_place(k: int) -> bool:
        return k == n or len(people) - k == len(fit) - n or knows(n - 1, k - 1) or knows(n + 1, k + 1)

    there = [people[k] for k, how in enumerate(fit[n]) if how == OTHER_FIRST_NAME and has_the_place(k)]
    return _as_recorded(there[0].said, names) if there else ""


def same_signers(work: dict, named: list[Person]) -> float:
    """How much says that the people whom a reference names have signed a work, whatever its title: 1 for each whose
    first name is written out, a half for one with an initial, and 1 more if nobody else has signed it; 0 if one of them
    has not, or of many a quarter."""
    people = people_of(work)
    met = [
        min(2, len(one.words), len(other.words)) / 2
        for one in named
        if (other := next((other for other in people if fits(one, other) in KNOWN), None))
    ]
    enough = len(met) == len(named) or len(met) > 2 and 4 * len(met) >= 3 * len(named)
    return sum(met) + (len(people) == len(named)) if met and enough else 0.0


def is_crowd(one: Person, people: list[Person]) -> bool:
    """Whether what was read as one person is several of the authors, with no comma between them: "Roe R. Lee S. Fox
    G"."""
    if len(one.words) < 3:
        return False
    return sum(any(is_one(word, name) for word in one.words for name in _family(other)) for other in people) > 1


def _family(one: Person) -> list[str]:
    return one.family or one.words[-1:]


def authors(work: dict) -> list[Person]:
    """The authors of a work without a team, and those in it: none if nobody but teams and their members signed it."""
    people = people_of(work)
    if not all(map(is_group, people[1:])):
        return [one for one in people if not is_group(one)]
    return [] if any(map(is_group, people[:1])) else people


def signed_behind(people: list[Person], words: set[str]) -> int:
    """How many of the authors stand among the words behind a title, if the first one does: "Boats of paper Ann Roe and
    Bo Lee J. Ponds 5, 1 (2010)"."""
    behind = {one for word in words for one in spellings(word)}
    met = [any(spellings(name) & behind for name in _family(one)) for one in people]
    return sum(met) if met[0] else 0
