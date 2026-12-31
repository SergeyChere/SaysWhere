# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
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
    kind: str  # "article", "book", "preprint" or "" for what the service does not say
    anew: bool  # it may have been printed again: its year may be that of a later print
    journal: str  # its names, " | " between them
    volume: str
    page: str  # the first
    pages: str
    ids: dict[str, str]  # "doi", "arxiv", "pmid", "pmcid"
    abstract: str
    link: str
    openalex: str  # its number there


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
