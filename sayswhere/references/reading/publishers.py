# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The names of publishers and archives, and the short words of journals."""

from __future__ import annotations

import re

# words of the names of journals
ABBREVIATED = (
    "J|Ann|Proc|Trans|Rev|Lett|Nat|Sci|Phys|Chem|Biol|Med|Comput|Int|Am|Acad|Soc|Stat|Math|Bull|Arch|Appl|Eng|Environ"
    "|Clin|Comm|Commun|Invent|Adv|Eur"
)
# where papers stand: a journal with its volume and pages, a conference, an archive of preprints
ARCHIVE = r"\barxiv\b|\bcorr\b,?\s*abs|\b(?:bio|med|chem|psy|soc)a?rxiv\b|\bpreprint\b"
PRESS = re.compile(
    r"\b(?:press|publish(?:ers?|ing)|verlag|books|wiley|springer|elsevier|routledge|mcgraw|pearson|prentice"
    r"|addison|o'?reilly|norton|penguin|harper|blackwell|sage|chapman|crc|academic)\b",
    re.I,
)
# which gives out reports, and numbers them
HOUSE = re.compile(r"\b(?:institut\w*|universit\w*|laborator(?:y|ies)|department|ministry|agency)\b", re.I)
