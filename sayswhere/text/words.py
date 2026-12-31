# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Words as they are compared."""

from __future__ import annotations

import re
import unicodedata
from functools import lru_cache

from .forms import FORMS, MIDDLE
from .marks import GAP

# a number is one word: 0.5, 0,5, 0\u00b75, 1,200; 2\u00b710^6 is more
TOKEN = re.compile(r"\d{1,3}(?:,\d{3})+(?!\d)|\d+(?:(?:[.,]|[" + MIDDLE + "](?!10" + GAP + r"?\^))\d+)?|\w+")


@lru_cache(1 << 18)  # the same words come again and again
def key_of(word: str) -> str:
    """A word as it is compared, "" for one that says nothing."""
    word = word.lower()
    return next(form for form in FORMS if form.knows(word)).key(word)


def keys(text: str) -> set[str]:
    return {key for key in map(key_of, TOKEN.findall(text)) if key}


def plainly(text: str) -> str:
    """A text in lower case without accents, so that "Müller" is found where "Muller" is written; the letters of
    formulas are letters."""
    return "".join(c for c in unicodedata.normalize("NFKD", text).lower() if not unicodedata.combining(c))


def short(text: str, limit: int = 300) -> str:
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    return (text[:limit].rsplit(" ", 1)[0] or text[:limit]) + "\u2026"
