# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""What a reference and a work have in common: people, year, journal, volume and page."""

from __future__ import annotations

import re

from ...references import JOINING, heavy, in_full, same_hands, same_year
from ...text import plainly
from ..questions import WORD
from ..services import Record

MARK = re.compile(r"\b[A-Z][\w&.]*[A-Z]\b")  # "MNRAS", "ARA&A"


def names(entry: str, author: str) -> bool:
    return bool(re.search(r"(?<!\w)" + re.escape(plainly(author)) + r"(?!\w)", plainly(entry)))


def same_people(work: Record, entry: str) -> bool | None:
    """Whether a reference names the first author of a work, or of a book any of them, and its year; None if no author
    is known."""
    if not work["author"]:
        return None
    people = [work["author"]]
    if work.get("kind") == "book":
        people += [
            one.split(",")[0] if "," in one else one.split()[-1] for one in work.get("people") or () if one.split()
        ]
    return of_that_year(work, entry) and any(names(entry, one) for one in people if one)


def of_that_year(work: dict, entry: str) -> bool:
    """Whether a reference may give the year of a work; or it is a book, or a chapter, of which the record may know a
    later print alone, and the reference names those who wrote it, and nobody else."""
    told = work.get("differs") or {}
    return same_year(work, entry) or bool(work.get("anew")) and same_hands(told) and not heavy(told)


def same_place(work: Record, entry: str, known: bool = False) -> bool:
    """Whether a reference gives a work's volume and first page and names its journal. In a journal whose every paper
    begins at page 1 the page says little, and the second author has to stand there too, unless the work is `known` by
    its DOI."""
    page = work["page"]
    if not has_number(entry, work["volume"]):
        return False
    if not any(has_number(entry, one) for one in {page, page.lstrip("e"), page.rstrip("abcdefgh")}):
        return False
    told_apart = page != "1" or known or bool(work["second"]) and names(entry, work["second"])
    return told_apart and names_journal(entry, work["journal"])


def has_number(entry: str, number: str) -> bool:
    return bool(number) and number.lower() in re.findall(r"\w*\d\w*", entry.lower())


def names_journal(entry: str, journal: str) -> bool:
    """Whether a reference names a journal, each word of its short name beginning a word of the long one: "N Engl J
    Med", or by its first letters, "MNRAS". `journal`: its names, " | " between them."""
    long = [word for word in WORD.findall(plainly(journal)) if len(word) > 2]
    written = [word for word in WORD.findall(plainly(in_full(entry))) if word.isalpha()]
    if any(word == name or len(word) > 2 and name.startswith(word) for word in written for name in long):
        return True
    called = [name for name in journal.split(" | ") if name]
    marks = {re.sub(r"[^a-z]", "", mark.lower()) for mark in MARK.findall(entry)}
    return any(names(entry, name) or any(_is_mark_of(mark, name) for mark in marks) for name in called)


def _is_mark_of(mark: str, name: str) -> bool:
    """Whether letters stand for the name of a journal; "ApJL" is what is "ApJ" there."""
    return len(mark) > 2 and (mark == first_letters(name) or len(name) > 2 and mark.startswith(plainly(name)))


def first_letters(name: str) -> str:
    """The name of a journal as some sciences shorten it: "mnras" of "Monthly Notices of the Royal Astronomical
    Society"."""
    return "".join(word[0] for word in WORD.findall(plainly(name)) if word not in JOINING)
