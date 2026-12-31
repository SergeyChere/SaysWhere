# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""How a text names people and organisations."""

from __future__ import annotations

import re

from ...text import ET_AL as LATIN
from ...text import PARTICLES as OF_NAMES
from ...text import STARTERS
from .dates import MONTHS

UP = "A-ZÀ-ÖØ-ÞĀ-ſА-ЯЁЄІЇҐ"  # the capitals names begin with
ET_AL = (
    rf"(?:{LATIN}|(?:and|&)\s+(?:colleagues|others|co-?workers|co-?authors)|и\s+(?:др|соавт)\b\.?"
    r"|та\s+(?:ін|співавт)\b\.?)"
)
AND = {"and", "&", "и", "та", "et", "und", "y", "with"}
PARTICLES = OF_NAMES | {"du", "zum", "'t", "\u2019t", "vande", "vander", "фон", "ван", "де"}
SMALL = {"of", "for", "the", "on", "in", "für", "des"} | PARTICLES  # inside the name of an organisation
AMONG_NAMES = PARTICLES | AND | {"et", "al", "others", "ed", "eds"}  # small words where an entry names people
NOT_NAMES = STARTERS | MONTHS
NOT_NAMES |= set(
    """
see cf eg ie also reviewed figure figures fig figs table tables tab section sections sec chapter appendix equation eq
step phase stage grade type version part volume spring summer autumn winter monday sunday friday early late since until
recently however moreover furthermore similarly conversely finally first second third thus hence therefore here following
according from earlier later year years between covid total whereas although compared unlike like contrary studies study
data results results. notably importantly specifically indeed overall additionally interestingly consistent
в на по из с у к о об см рис табл глава рисунок таблица так однако согласно для при а но января февраля марта апреля мая
июня июля августа сентября октября ноября декабря
""".split()
)
_NAME = rf"[{UP}][\w'\u2019-]+"
_INITIALS = rf"(?:[{UP}]\.\s?){{1,3}}"
INITIALS = re.compile(rf"\b{_NAME},?\s+{_INITIALS}|\b{_INITIALS}{_NAME}|\b{_NAME}\s+[A-Z]{{1,3}}\b")
BESIDE = re.compile(rf"\b({_NAME}),?\s+(?:[{UP}]\.|[A-Z]{{1,3}}\b)|\b[{UP}]\.[ -]?({_NAME})")  # a name beside initials
# "World Health Organization (WHO)"
SHORT = re.compile(rf"\s*(?:\([{UP}][\w.&/-]*[{UP}][\w.-]*\)|\[[{UP}][\w.&/-]*[{UP}][\w.-]*\])$")
