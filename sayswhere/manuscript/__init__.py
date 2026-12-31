# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The citations of a manuscript."""

from .describing import is_reference
from .parser import parse
from .phrases import claim_of, says_nothing, state_of

__all__ = [
    "claim_of",
    "is_reference",
    "parse",
    "says_nothing",
    "state_of",
]
