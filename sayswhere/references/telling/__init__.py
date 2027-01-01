# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 SergeyChere
"""What the person is told of a reference."""

from .doubts import CARE, slips, unanswered, unfound, wrong_with
from .mixing import doubted
from .neighbours import Neighbour, with_neighbours
from .verdicts import nowhere
from .wording import clue, near, offered, signed

__all__ = [
    "CARE",
    "Neighbour",
    "clue",
    "doubted",
    "near",
    "nowhere",
    "offered",
    "signed",
    "slips",
    "unanswered",
    "unfound",
    "with_neighbours",
    "wrong_with",
]
