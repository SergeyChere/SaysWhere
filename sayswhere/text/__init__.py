# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Words and sentences."""

from .citing import MONTH, marks, relays
from .forms import on_the_line
from .languages import LITTLE, language
from .marks import CITED, GAP, REF
from .ranking import nearness, scores, shares
from .sentences import QUOTED, STARTERS, in_parts, sentence_spans
from .words import TOKEN, key_of, keys, plainly, short

__all__ = [
    "CITED",
    "GAP",
    "LITTLE",
    "MONTH",
    "QUOTED",
    "REF",
    "STARTERS",
    "TOKEN",
    "in_parts",
    "key_of",
    "keys",
    "language",
    "marks",
    "nearness",
    "on_the_line",
    "plainly",
    "relays",
    "scores",
    "sentence_spans",
    "shares",
    "short",
]
