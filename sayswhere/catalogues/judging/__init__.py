# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 SergeyChere
"""Whether a record of a service is the work of a reference."""

from .agreement import same_place
from .matching import (
    NAMES_ONLY,
    TRANSLATED,
    beside_number,
    has_nothing_of,
    in_latin,
    is_it,
    is_its_title,
    is_other,
    is_stray,
    nearness,
    same_hand,
)
from .placing import another, in_its_place, in_that_place, is_in_another_journal, is_unlike, on_that_page, stands_there

__all__ = [
    "NAMES_ONLY",
    "TRANSLATED",
    "another",
    "beside_number",
    "has_nothing_of",
    "in_its_place",
    "in_latin",
    "in_that_place",
    "is_in_another_journal",
    "is_it",
    "is_its_title",
    "is_other",
    "is_stray",
    "is_unlike",
    "nearness",
    "on_that_page",
    "same_hand",
    "same_place",
    "stands_there",
]
