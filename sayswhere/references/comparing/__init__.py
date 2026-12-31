# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""How a reference differs from the record of a work."""

from .alignment import JOINING, closest
from .comparison import compare, same_year
from .differences import differs, heavy, same_hands
from .journals import NUMBERED, elsewhere, may_be_one, pages_of
from .limits import Title
from .names import fits, people_of
from .signatures import KNOWN, same_signers
from .spelling import is_misspelt, is_nearly_title, is_same_title

__all__ = [
    "JOINING",
    "KNOWN",
    "NUMBERED",
    "Title",
    "closest",
    "compare",
    "differs",
    "elsewhere",
    "fits",
    "heavy",
    "is_misspelt",
    "is_nearly_title",
    "is_same_title",
    "may_be_one",
    "pages_of",
    "people_of",
    "same_hands",
    "same_signers",
    "same_year",
]
