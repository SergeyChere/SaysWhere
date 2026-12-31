# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""What the person is told of a reference."""

from .doubts import CARE, slips, unanswered, unfound, wrong_with
from .mixing import mixed_up
from .wording import clue, near, offered

__all__ = [
    "CARE",
    "clue",
    "mixed_up",
    "near",
    "offered",
    "slips",
    "unanswered",
    "unfound",
    "wrong_with",
]
