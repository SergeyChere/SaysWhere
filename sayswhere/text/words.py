# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Words as they are compared."""

from __future__ import annotations

import re
import unicodedata
from functools import lru_cache

from .forms import FORMS, MIDDLE, SIDE_BY_SIDE, UNPARTED
from .marks import GAP

# 0.5, 0,5, 0\u00b75, 1,200; 2\u00b710^6 is more than a number
NUMBER = r"\d{1,3}(?:,\d{3})+(?!\d)|\d+(?:(?:[.,]|[" + MIDDLE + "](?!10" + GAP + r"?\^))\d+)?"
# what stands above or below a letter and is none itself: an accent that a PDF gives apart, a vowel of Hindi
MARKS = "".join(c for c in map(chr, range(0x300, 0x1000)) if unicodedata.category(c) in ("Mn", "Mc"))
# a number, what stands between two spaces or stops in Chinese, or a word
TOKEN = re.compile(rf"{NUMBER}|[{UNPARTED}]+|[^\W{UNPARTED}]+(?:[{MARKS}]+[^\W{UNPARTED}]*)*")
WITHOUT_SPACES = re.compile(f"[{UNPARTED}]")


@lru_cache(1 << 18)  # the same words come again and again
def key_of(word: str) -> str:
    """A word as it is compared, "" for one that says nothing."""
    word = word.lower() if word.isascii() else unicodedata.normalize("NFC", word).lower()
    return next(form for form in FORMS if form.knows(word)).key(word)


def keys(text: str) -> set[str]:
    said = [text[a:b] for a, b in words_in(text)] if WITHOUT_SPACES.search(text) else TOKEN.findall(text)
    return {key for key in map(key_of, said) if key}


def words_in(text: str) -> list[tuple[int, int]]:
    """Where the words of a text stand. In Chinese, Japanese, Korean and Thai, which do not part them, whatever letters
    stand side by side are taken for one, two and two."""
    out: list[tuple[int, int]] = []
    for word in TOKEN.finditer(text):
        start, end = word.span()
        if not WITHOUT_SPACES.match(text, start) or end - start <= SIDE_BY_SIDE:
            out.append((start, end))
        else:
            out += [(at, at + SIDE_BY_SIDE) for at in range(start, end - SIDE_BY_SIDE + 1)]
    return out


def plainly(text: str) -> str:
    """A text in lower case without accents, so that "Müller" is found where "Muller" is written; the letters of
    formulas are letters."""
    return "".join(c for c in unicodedata.normalize("NFKD", text).lower() if not unicodedata.combining(c))


def short(text: str, limit: int = 300) -> str:
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    return (text[:limit].rsplit(" ", 1)[0] or text[:limit]) + "\u2026"
