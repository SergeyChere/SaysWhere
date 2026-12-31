# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""What a reference says: its people, its title, where it was printed, what kind of work it is."""

from .authors import authors_of, families, signer, signers
from .beginnings import people_end
from .isbn import isbn_in
from .kinds import NO_DOI, SITES, is_bare, is_paper, is_preprint, is_printed, never_listed, seldom_listed, unfinished
from .numbers import else_meant, identifiers, link_of, mended, of_physics
from .patterns import WORD
from .people import HYPHEN, LOST, PARTICLES, Person, is_group, people_in, person
from .places import in_full, journal_in, place_alone, place_in, year_in, years_in
from .publishers import ABBREVIATED
from .titles import title_at, title_in
from .venues import is_journal

__all__ = [
    "ABBREVIATED",
    "HYPHEN",
    "LOST",
    "NO_DOI",
    "PARTICLES",
    "Person",
    "SITES",
    "WORD",
    "authors_of",
    "else_meant",
    "families",
    "identifiers",
    "in_full",
    "is_bare",
    "is_group",
    "is_journal",
    "is_paper",
    "is_preprint",
    "is_printed",
    "isbn_in",
    "journal_in",
    "link_of",
    "mended",
    "never_listed",
    "of_physics",
    "people_end",
    "people_in",
    "person",
    "place_alone",
    "place_in",
    "seldom_listed",
    "signer",
    "signers",
    "title_at",
    "title_in",
    "unfinished",
    "year_in",
    "years_in",
]
