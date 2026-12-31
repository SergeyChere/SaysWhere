# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""What a reference and a work have in common: people, year, journal, volume and page."""

from __future__ import annotations

import re

from ..references import JOINING, heavy, in_full, same_hands, same_year
from ..text import plainly
from .questions import WORD


def names(entry: str, author: str) -> bool:
    return bool(re.search(r"(?<!\w)" + re.escape(plainly(author)) + r"(?!\w)", plainly(entry)))


def same_people(work: dict, entry: str) -> bool | None:
    """Whether a reference names the first author of a work, or of a book any of them, and its year; None if no author
    is known."""
    people = [
        work["author"],
        *(
            (one.split(",")[0] if "," in one else one.split()[-1])
            for one in work.get("people") or ()
            if work.get("kind") == "book" and one.split()
        ),
    ]
    return of_that_year(work, entry) and any(names(entry, one) for one in people if one) if work["author"] else None


def of_that_year(work: dict, entry: str) -> bool:
    """Whether a reference may give the year of a work; or it is a book, or a chapter, of which the record may know a
    later print alone, and the reference names those who wrote it, and nobody else."""
    told = work.get("differs") or {}
    return same_year(work, entry) or bool(work.get("anew")) and same_hands(told) and not heavy(told)


def same_place(work: dict, entry: str, known: bool = False) -> bool:
    """Whether a reference gives a work's volume and first page and names its journal. In a journal whose every paper
    begins at page 1 the page says little, and the second author has to stand there too, unless the work is `known` by
    its DOI."""
    if not (
        has_number(entry, work["volume"])
        and any(
            has_number(entry, page)
            for page in {work["page"], work["page"].lstrip("e"), work["page"].rstrip("abcdefgh")}
        )
    ):
        return False
    return (work["page"] != "1" or known or bool(work["second"] and names(entry, work["second"]))) and names_journal(
        entry, work["journal"]
    )


def has_number(entry: str, number: str) -> bool:
    return bool(number) and number.lower() in re.findall(r"\w*\d\w*", entry.lower())


def names_journal(entry: str, journal: str) -> bool:
    """Whether a reference names a journal, each word of its short name beginning a word of the long one: "N Engl J
    Med", or by its first letters, "MNRAS". `journal`: its names, " | " between them."""
    whole = [w for w in WORD.findall(plainly(journal)) if len(w) > 2]
    written = [w for w in WORD.findall(plainly(in_full(entry))) if w.isalpha()]
    called = [name for name in journal.split(" | ") if name]
    # "MNRAS", "ARA&A", and "ApJL" for what is "ApJ" there
    marks = {re.sub(r"[^a-z]", "", mark.lower()) for mark in re.findall(r"\b[A-Z][\w&.]*[A-Z]\b", entry)}
    return (
        any(w == name or (len(w) > 2 and name.startswith(w)) for w in written for name in whole)
        or any(names(entry, name) for name in called)
        or any(
            len(mark) > 2 and (mark == first_letters(name) or len(name) > 2 and mark.startswith(plainly(name)))
            for mark in marks
            for name in called
        )
    )


def first_letters(name: str) -> str:
    """The name of a journal as some sciences shorten it: "mnras" of "Monthly Notices of the Royal Astronomical
    Society"."""
    return "".join(word[0] for word in WORD.findall(plainly(name)) if word not in JOINING)
