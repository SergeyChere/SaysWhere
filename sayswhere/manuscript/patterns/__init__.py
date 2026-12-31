# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""How citations and lists of references are written."""

from .brackets import GROUP, IBID, LABEL, LEADS, PIECES, SQUARE
from .dates import FIRST_PRINT, MONTHS, PERIOD, UNDATED, WHEN, YEAR
from .entries import A_WORK, DATED, ENDED, NO_SOURCE, NOTES, NUMBERED, OWN, PIECE_OF_ADDRESS, QUOTED, SIGNED, URL
from .numbers import GLUED, IN_NUMBERS, INTERVAL, NUMBER, PROSE, ROUND
from .people import AMONG_NAMES, AND, BESIDE, ET_AL, INITIALS, NOT_NAMES, PARTICLES, SHORT, SMALL, UP
from .places import DASH, PART, PLACE, PLACED, VOLUME

__all__ = [
    "AMONG_NAMES",
    "AND",
    "A_WORK",
    "BESIDE",
    "DASH",
    "DATED",
    "ENDED",
    "ET_AL",
    "FIRST_PRINT",
    "GLUED",
    "GROUP",
    "IBID",
    "INITIALS",
    "INTERVAL",
    "IN_NUMBERS",
    "LABEL",
    "LEADS",
    "MONTHS",
    "NOTES",
    "NOT_NAMES",
    "NO_SOURCE",
    "NUMBER",
    "NUMBERED",
    "OWN",
    "PART",
    "PARTICLES",
    "PERIOD",
    "PIECES",
    "PIECE_OF_ADDRESS",
    "PLACE",
    "PLACED",
    "PROSE",
    "QUOTED",
    "ROUND",
    "SHORT",
    "SIGNED",
    "SMALL",
    "SQUARE",
    "UNDATED",
    "UP",
    "URL",
    "VOLUME",
    "WHEN",
    "YEAR",
]
