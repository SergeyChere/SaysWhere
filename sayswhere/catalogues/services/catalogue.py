# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 SergeyChere
"""What all the services that know papers have in common."""

from __future__ import annotations

from typing import Protocol, TypedDict

from ..questions import Question


class Record(TypedDict, total=False):
    """What a service says of a work, in one form for all of them."""

    title: str
    people: list[str]  # the authors, "Family, First" or "First Family"
    author: str  # the family name of the first
    second: str  # and of the second
    year: int | None
    kind: str  # "article", "book", "preprint", "data" for what is no text, or "" for what the service does not say
    anew: bool  # it may have been printed again: its year may be that of a later print
    journal: str  # its names, " | " between them
    volume: str
    page: str  # the first
    pages: str
    ids: dict[str, str]  # "doi", "arxiv", "pmid", "pmcid"
    abstract: str
    link: str
    openalex: str  # its number there
    citations: int  # how many works cite it, where the service counts them


IDENTITY = ("title", "author", "people", "year")  # by which a person knows a work
FIRST_AUTHORS = 3


def first_authors(record: Record) -> dict:
    """What is told of those who have signed a work: the first three, and how many more there are."""
    people = record["people"]
    return {"people": people[:FIRST_AUTHORS], "more": max(0, len(people) - FIRST_AUTHORS)}


class Catalogue(Protocol):
    """A service that is asked which works may be that of a reference. To ask one more of them, write such a class and
    add it to `Services.catalogues`."""

    name: str

    @property
    def trouble(self) -> str:
        """Why it has not answered this thread's last question; "" if it has."""

    def can_be_asked(self, question: Question) -> bool:
        """Whether the reference says enough for it."""

    def candidates(self, question: Question) -> list[Record]:
        """What it has for a reference, the likeliest first."""
