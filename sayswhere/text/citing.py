# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Whether a sentence of a source carries a reference of its own."""

from __future__ import annotations

import re

from .marks import GAP, REF

# A sentence of a source that itself carries a reference, in the forms that journals print one.
MONTH = (
    r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?|Sept?(?:ember)?|Oct(?:ober)?"
    r"|Nov(?:ember)?|Dec(?:ember)?)"
)
_YEAR, _NAME = r"(?:19|20)\d{2}[a-z]?", r"[A-ZÀ-ÞА-ЯЄІЇҐ][\w'\u2019-]+"
_NUMBERS = r"\d{1,3}(?:\s*[,;\u2013\u2014-]\s*\d{1,3})*"
CARRIES = re.compile(
    "|".join(
        (
            r"(?<!\b[A-Z])\[" + _NUMBERS + r"\]",  # [12], [3, 5-7]; not F[1, 97]
            # (Seo et al., 1998); not (May 2015 to June 2019)
            r"\((?=[^()]*\b(?!" + MONTH + r"\b)[A-Z][\w'\u2019-])[^()]*\b" + _YEAR + r"\)",
            r"\(refs?\.?\s*\d",  # (refs 1, 6)
            r"\b" + _NAME + r"(?:\s+et\s+al\.?|\s+(?:and|&)\s+" + _NAME + r")?,?\s*\(" + _YEAR + r"\)",
        )
    )
)  # Seo et al. (1998)
NUMBERS = re.compile(
    "|".join(
        (  # what may be a reference, and as well a range of ages or the number of a formula
            r"(?<!\b[A-Za-z])\(\d{1,3}(?:\s*[,;\u2013\u2014-]\s*\d{1,3})+\)",  # (2, 3), (12-14); not F(1, 97) = 1.8
            r"\(\d{1,3}\)(?=\s*(?:[.,;:]|$))",  # (9) before a stop or a comma; not "(1) the first, (2) the second"
            # a number printed above the line comes out of a file glued to what it follows: "each day.12,13",
            # "tissue18."
            r"(?<=[A-Za-z)\]\"\u201d])(?<!\bFig)(?<!\bFigs)(?<!\bNo)(?<!\bEq)(?<!\bTab)[.,;]" + _NUMBERS + r"(?=\s|$)",
            r"\b[a-z]{5,}" + _NUMBERS + r"(?![\w-])",
        )
    )
)


def relays(sentence: str, marked: bool = False) -> bool:
    """Whether a sentence itself carries a reference, and so may pass on what another work found. In a source that marks
    its references otherwise (`marked`), a number in round brackets or at the end of a word is none."""
    said = sentence.replace(GAP, "")
    return REF in sentence or bool(CARRIES.search(said)) or not marked and bool(NUMBERS.search(said))


def marks(text: str) -> bool:
    """Whether a source marks its references by more than bare numbers, as most of what looks like one there tells."""
    said = text.replace(GAP, "")
    return text.count(REF) + len(CARRIES.findall(said)) > len(NUMBERS.findall(said))
