# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Words and sentences."""

from .citing import MONTH, marks, relays
from .distance import apart, is_turned, likeness
from .forms import on_the_line
from .languages import LITTLE, language
from .letters import spelt_out, spread, unspoilt, whole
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
    "apart",
    "in_parts",
    "is_turned",
    "key_of",
    "keys",
    "language",
    "likeness",
    "marks",
    "nearness",
    "on_the_line",
    "plainly",
    "relays",
    "scores",
    "sentence_spans",
    "shares",
    "short",
    "spelt_out",
    "spread",
    "unspoilt",
    "whole",
]
