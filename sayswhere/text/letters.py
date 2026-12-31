# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Texts compared letter by letter."""

from __future__ import annotations

import hashlib
import re
import unicodedata

from .words import plainly

GREEK = re.compile(r"(?<![Ͱ-Ͽ])[α-ω](?![Ͱ-Ͽ])")
# the bytes of UTF-8 as Windows shows them
SPOILT = re.compile(
    "[Â-ô][\u0080-\u00bfŒœŠšŸŽžƒ\u02c6\u02dc\u2013\u2014\u2018-\u201e\u2020-\u2022\u2026\u2030\u2039\u203a\u20ac"
    "\u2122]+"
)
SHORTEST = 6  # letters of a title that can be known by them


def unspoilt(text: str) -> str:
    """A text with the letters that were read in the wrong way on their path into the list: "CarrÃ\u00a9" for
    "Carré"."""
    return SPOILT.sub(_reread, text)


def _reread(found: re.Match) -> str:
    try:
        return b"".join(bytes([ord(c)]) if ord(c) < 256 else c.encode("cp1252") for c in found.group()).decode("utf-8")
    except UnicodeError:
        return found.group()


def spelt_out(text: str) -> str:
    """A text plainly, and a Greek letter in it that is a sign by its name: "TNF-α" is "TNF-alpha" elsewhere."""
    return GREEK.sub(_name_of, plainly(text))


def _name_of(letter: re.Match) -> str:
    return unicodedata.name(letter.group()).split()[-1].lower().replace("lamda", "lambda")


def spread(text: str) -> tuple[str, list[int]]:
    """The letters and digits of a text, plainly and in a row, and where each of them stands in it."""
    out, places = [], []
    for i, character in enumerate(text):
        for c in unicodedata.normalize("NFKD", character).lower():
            if c.isalnum():
                out.append(c)
                places.append(i)
    return "".join(out), places


def whole(title: str, entry: str) -> tuple[int, int] | None:
    """Where a title stands in a reference letter for letter, however it is hyphenated or cut into lines; not as a part
    of a longer one, unless a colon stands between them."""
    want, (have, places) = spread(title)[0], spread(entry)
    at = have.find(want) if len(want) >= SHORTEST else -1
    while at >= 0:
        start, end = places[at], places[at + len(want) - 1] + 1
        if _stands_apart(entry[:start].rstrip(" ({[\u2018'"), entry[end:].lstrip(" )}]\u2019'*")):
            return start, end
        at = have.find(want, at + 1)
    return None


def _stands_apart(before: str, after: str) -> bool:
    if before and before[-1].isalnum():
        return False
    return not after or not after[0].isalnum() or after[:2] in ("In", "in", "//") or after[0].isdecimal()


def digest(text: str) -> str:
    """The fingerprint of a text, by which it is seen whether it has changed."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()
