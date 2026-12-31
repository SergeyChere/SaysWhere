# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The number of a book, by which shops and libraries know it."""

from __future__ import annotations

import re

from .numbers import DASHES

TEN = r"\d(?:[- ]?\d){8}[- ]?[\dX]"
# one of ten digits looks like any other number, unless something says what it is
NUMBER = re.compile(rf"\bISBN(?:[- ]?1[03])?\b\W{{0,4}}({TEN})(?![- ]?\d)|(?<!\d)(97[89][- ]?{TEN})(?![- ]?\d)", re.I)


def isbn_in(text: str) -> str:
    """The first ISBN in a text, in its thirteen digits; "" where there is none. The last digit is made of the others,
    and tells that one was mistyped."""
    for found in NUMBER.finditer(text.translate(DASHES)):
        digits = re.sub(r"[- ]", "", found[1] or found[2]).upper()
        if len(digits) == 10 and digits[-1] == _last_of_ten(digits):
            digits = f"978{digits}"
        elif len(digits) == 10 or digits[-1] != _last(digits):
            continue
        return digits[:12] + _last(digits)
    return ""


def _last(digits: str) -> str:
    return str(-sum(int(digit) * (3 if n % 2 else 1) for n, digit in enumerate(digits[:12])) % 10)


def _last_of_ten(digits: str) -> str:
    rest = -sum(int(digit) * (10 - n) for n, digit in enumerate(digits[:9])) % 11
    return "X" if rest == 10 else str(rest)
