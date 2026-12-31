# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Names of people, as texts and lists of references write them."""

from __future__ import annotations

import re

from .words import plainly

# small words that are a part of a family name, wherever it stands
PARTICLES = frozenset("af al av bin da das de del della den der di dos el ibn la le ten ter van von zu zur".split())
# what says that there are others: "et al.", and the same in Russian and Ukrainian
ET_AL = r"et\.?\s+al(?:ii|ia)?\b\.?"
AND_OTHERS = rf"{ET_AL}|и\s+др(?:угие)?\b\.?|та\s+ін\b\.?"

UMLAUTS = str.maketrans(
    {"ä": "ae", "ö": "oe", "ü": "ue", "ø": "oe", "å": "aa", "ß": "ss", "æ": "ae", "ł": "l", "ð": "d", "ı": "i"}
)
CARONS = str.maketrans({"č": "ch", "š": "sh", "ž": "zh", "ş": "sh"})  # what English makes of Russian letters
STROKES = str.maketrans({"ł": "l", "ø": "o", "ı": "i", "ß": "ss"})


def spellings(word: str) -> set[str]:
    """A name as it may be written elsewhere, without its accents: Muller and Mueller, Novič and Novich."""
    small = word.lower()
    return {
        re.sub(r"\W", "", plainly(one).translate(STROKES))
        for one in (word, small.translate(UMLAUTS), small.translate(CARONS))
    }
