# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""How a text cites by numbers."""

from __future__ import annotations

import re

from .places import DASH, PLACE

NUMBER = r"(?<![\d.])\d{1,3}(?![\d]|\.\d)"
# words that stand beside the numbers of sources: "[1, see also 2]", "[3 and references therein]"
_ASIDE = (
    r"(?:(?:and|with)\s+)?(?:the\s+)?(?:other\s+)?(?:refs?\.?|references?)\s+(?:(?:cited|given)\s+)?(?:therein"
    r"|within)|therein\b|(?:but\s+|and\s+)?(?:see|cf)\b\.?(?:\s+also\b)?|also\b|e\.\s?g\.|"
    r"for\s+(?:an?\s+|more\s+)?(?:example|instance|reviews?|overviews?|surveys?|details?|proofs?)\b|in\s+press\b"
    r"|among\s+others\b|"
    r"см\.(?:\s+также)?|также\b|и\s+(?:ссылки|литература)\s+(?:в\s+н(?:ей|их|ём)|там)\b"
)
IN_NUMBERS = re.compile(
    rf"(?P<place>\(?\s*(?:{PLACE})\s*\)?)|(?P<range>{NUMBER}(?:{DASH}|\s+(?:to|through)\s+){NUMBER})"
    rf"|(?P<number>{NUMBER})|(?P<between>[\s,;\u2013\u2014]+|{_ASIDE}|and\b|&|и\b)|(?P<other>.)",
    re.I | re.S,
)
ROUND = re.compile(rf"\(({NUMBER}(?:(?:{DASH}|\s*[,;]\s*){NUMBER})*)\)")
PROSE = re.compile(
    r"\b(?:refs?\b\.?|references?|citations?|источник(?:и|а|е)?)\s+(?:nos?\.?\s*|\u2116\s*)?"
    rf"({NUMBER}(?:(?:{DASH}|\s*,\s*(?:and\s+)?|\s+(?:and|&|to|и)\s+){NUMBER})*)",
    re.I,
)
# numbers raised above the line that came out of a file glued to the text: "state.3 Next", "state3,5."
GLUED = re.compile(
    r"(?<=[A-Za-z)\]\"\u201d%])(?<!\bFig)(?<!\bNo)(?<!\bEq)(?<!\bTab)(?<!\bp)(?<!\bvol)[.,;:](\d{1,3}(?:[,\u2013-"
    r"]\d{1,3})*)(?=\s|$)|(?<=[a-z]{4})(\d{1,3}(?:[,\u2013-]\d{1,3})*)(?![\w-])"
)
# what stands before "[2, 9]" where it cites nothing
INTERVAL = re.compile(
    r"(?:\d\s?%\s(?:CI|CrI|HDI|(?:confidence|credible) intervals?)|\bIQR|[=\u2208\u2248])\s*[:=,]?\s*$"
)
