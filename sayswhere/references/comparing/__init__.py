# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 SergeyChere
"""How a reference differs from the record of a work."""

from .alignment import JOINING, closest
from .comparison import compare, compare_numbered, same_year
from .differences import Differences, differs, heavy, same_hands
from .journals import NUMBERED, elsewhere, may_be_one, pages_of
from .limits import Title
from .names import fits, people_of
from .signatures import KNOWN, same_signers
from .spelling import is_misspelt, is_nearly_title, is_same_title

__all__ = [
    "Differences",
    "JOINING",
    "KNOWN",
    "NUMBERED",
    "Title",
    "closest",
    "compare",
    "compare_numbered",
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
