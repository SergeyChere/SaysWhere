# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 SergeyChere
"""Words and sentences."""

from .citing import MONTH, marks, relays
from .distance import apart, is_turned, likeness
from .forms import on_the_line
from .languages import LITTLE, language
from .letters import digest, spelt_out, spread, unspoilt, whole
from .marks import CITED, GAP, REF
from .naming import AND_OTHERS, ET_AL, PARTICLES, spellings
from .ranking import earlier, nearness, scores, shares
from .sentences import STARTERS, in_parts, is_worth_showing, sentence_spans
from .trimming import STOPS, trimmed
from .worded import Worded, in_pieces, joined, put_together
from .words import key_of, keys, plainly, short, words_in

__all__ = [
    "AND_OTHERS",
    "CITED",
    "ET_AL",
    "GAP",
    "LITTLE",
    "MONTH",
    "PARTICLES",
    "REF",
    "STARTERS",
    "STOPS",
    "Worded",
    "apart",
    "digest",
    "earlier",
    "in_parts",
    "in_pieces",
    "is_turned",
    "is_worth_showing",
    "joined",
    "key_of",
    "keys",
    "language",
    "likeness",
    "marks",
    "nearness",
    "on_the_line",
    "plainly",
    "put_together",
    "relays",
    "scores",
    "sentence_spans",
    "shares",
    "short",
    "spellings",
    "spelt_out",
    "spread",
    "trimmed",
    "unspoilt",
    "whole",
    "words_in",
]
