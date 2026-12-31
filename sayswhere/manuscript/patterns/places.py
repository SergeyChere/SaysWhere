# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""How a text says where something stands: in a source, and in a journal."""

from __future__ import annotations

import re

DASH = r"\s*(?:[\u2013\u2014\u2212-]|--)\s*"
_PART = r"(?:[A-Z]?\.?\d+(?:\w|\.\d)*(?:\(\w\))?|\(\d+\)|[A-Z]\b(?!\.)|[IVX]+\b)"  # 2, 2.1, 3b, 3(b), (4), A, A.2, IV
# the place in the source that the author names: p. 45, pp. 45-47, with the Russian letters as well, : 45, Fig. 2, ch. 3
PLACE = (
    rf"(?:(?:pp?|pgs?|pages?|S|c|с|стр)\.?\s*|:\s*)(?P<page>[A-Za-z]?\d+(?:{DASH}[A-Za-z]?\d+)?)(?!\w)"
    r"|(?:figs|figures|tables|secs|sections|chapters|\u00a7\u00a7|eqs|equations|theorems|thms|lemmas|props"
    r"|propositions|definitions|remarks|examples)\.?\s*"
    rf"{_PART}(?:(?:\s*,\s*(?:and\s+)?|\s+(?:and|&)\s+|{DASH}){_PART})+"
    r"|(?:figs?|figures?|tables?|tab|secs?|sections?|ch|chap|chapters?|\u00a7+|eqs?|equations?|app|appendix"
    r"|theorems?|thms?|lemmas?|props?|propositions?|cor|corollary|defs?|definitions?|remarks?|examples?"
    r"|algorithms?|"
    rf"рис|табл|гл|теорема|лемма|т|vol)\.?\s*{_PART}"
)
# a year with a place of the source and no name before it: "(2017, Section 5.2)"; a figure or a table is the paper's own
PART = re.compile(r"\s*,?\s*(?:pp?\.|pages?|sections?|sec\.|\u00a7+|chapters?|ch\.|theorem|lemma)\s*[A-Z]?\d", re.I)
_NO_YEAR = r"\b(?!(?:1[6-9]|20)\d\d\b)"
# a volume and pages, however a journal is cited: 2020;395:497, 395(2):497, vol. 5, pp. 1-9, 5, 1 (2018)
VOLUME = re.compile(
    r"(?:1[6-9]|20)\d\d\s*;\s*\d|\d\s*\(\s*\w+\s*\)\s*:\s*\w?\d|"
    rf"{_NO_YEAR}\d{{1,4}}\s*:\s*[eE]?\d+|\bvol\.?\s*\d|\bpp?\.\s*\d+{DASH}\d|"
    rf"{_NO_YEAR}\d{{1,4}}\s*,\s*{_NO_YEAR}[eE]?\d+(?:{DASH}\d+)?\s*[(,.]"
)
# where an entry says that it stands: also 36(5), what books give, and in Russian
PLACED = re.compile(
    VOLUME.pattern
    + rf"|\d\s?\(\d{{1,3}}(?:{DASH}\d{{1,3}})?\)\s*[,:;.]|\u2116\s?\d|\b[ТС]\.\s?\d|\b(?:\d(?:st|nd|rd|th)|rev(?:ised)?)"
    r" ed(?:ition\b|\.)|\b(?:press|university|publish(?:ers?|ing)|verlag|изд)\b",
    re.I,
)
