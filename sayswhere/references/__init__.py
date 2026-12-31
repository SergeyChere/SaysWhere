# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""What a reference says, and how it differs from its work."""

from .authors import families, signer, signers
from .beginnings import people_end
from .comparison import compare, differs, heavy, same_hands, same_year
from .doubts import CARE, clue, mixed_up, near, offered, slips, unanswered, unfound, wrong_with
from .journals import NUMBERED, elsewhere, may_be_one, pages_of
from .kinds import NO_DOI, is_bare, is_paper, never_listed
from .letters import spelt_out, unspoilt, whole
from .names import HOW, fits, people_of, same_signers
from .numbers import else_meant, identifiers, link_of, mended, of_physics
from .people import LOST, PARTICLES, people_in
from .places import in_full, journal_in, place_alone, place_in, year_in, years_in
from .publishers import ABBREVIATED
from .spelling import JOINING, NEAR, SAME, closest, is_misspelt
from .titles import title_at, title_in

__all__ = [
    "ABBREVIATED",
    "CARE",
    "HOW",
    "JOINING",
    "LOST",
    "NEAR",
    "NO_DOI",
    "NUMBERED",
    "PARTICLES",
    "SAME",
    "closest",
    "clue",
    "compare",
    "differs",
    "else_meant",
    "elsewhere",
    "families",
    "fits",
    "heavy",
    "identifiers",
    "in_full",
    "is_bare",
    "is_misspelt",
    "is_paper",
    "journal_in",
    "link_of",
    "may_be_one",
    "mended",
    "mixed_up",
    "near",
    "never_listed",
    "of_physics",
    "offered",
    "pages_of",
    "people_end",
    "people_in",
    "people_of",
    "place_alone",
    "place_in",
    "same_hands",
    "same_signers",
    "same_year",
    "signer",
    "signers",
    "slips",
    "spelt_out",
    "title_at",
    "title_in",
    "unanswered",
    "unfound",
    "unspoilt",
    "whole",
    "wrong_with",
    "year_in",
    "years_in",
]
