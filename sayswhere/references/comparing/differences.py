# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""What a reference says otherwise than the record of its work, and how much that is."""

from __future__ import annotations

from typing import TypedDict

from ..reading import WORD


class Differences(TypedDict, total=False):
    """Only what differs is there, but `met` and `of`, which tell how many of the people named are authors."""

    title: list[list[str]]  # pairs: the words of the record, those of the reference
    others: list[str]  # people who are none of the authors
    names: list[str]  # people with the family name of an author and another first name
    called: list[str]  # how the record calls each of `names`, "" where nobody can be meant for sure
    spelt: list[str]  # names that are spelt otherwise
    written: list[str]  # how the record writes each of `spelt`
    met: int  # how many of those named are authors
    of: int  # how many are named
    missing: int  # how many authors are not named, with nothing to say so
    unsigned: bool  # nobody is named
    year: int  # the year of the work
    place: list[str]  # where it was printed, and where the reference says so
    volume: str  # the volume of the same journal
    page: str  # the pages there
    printed: str  # the title with which a paper of arXiv was printed


TOLD = ("title", "others", "names", "unsigned", "spelt", "missing", "year", "place", "volume", "page")


def differs(told: Differences) -> bool:
    return any(told.get(what) for what in TOLD)


def same_hands(told: Differences) -> bool:
    """Whether at least half of the people whom a reference names are authors of the work."""
    return told.get("met", 0) > 0 and 2 * told["met"] >= told["of"]


def heavy(told: Differences) -> bool:
    """Whether so much differs that a slip of the pen is no longer likely: more than a third of the people named are
    none of the authors, or two of up to sixteen, for what a conference prints may have an author more, or less, than
    the preprint had. One of several who has the family name of an author, and another initial, is half a one: "A. Roe"
    may be called Fred. So is one whose first name is written out as another, if he has the place of that author in the
    list, and nobody else is a stranger there."""
    others, names = told.get("others", ()), told.get("names", ())
    slip = len(names) == 1 and not others and any(told.get("called", ()))
    half = [told["of"] > 1 and (slip or _has_initials(name)) for name in names]
    strange = len(others) + sum(0.5 if one else 1 for one in half)
    return strange >= 2 and 8 * strange >= told["of"] or strange >= 1 and 3 * strange > told["of"]


def _has_initials(name: str) -> bool:
    return sum(len(word) > 1 for word in WORD.findall(name)) < 2
