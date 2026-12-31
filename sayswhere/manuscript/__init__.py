# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The citations of a manuscript."""

from .parser import claim_of, parse, state_of
from .source import is_reference

__all__ = [
    "claim_of",
    "is_reference",
    "parse",
    "state_of",
]
