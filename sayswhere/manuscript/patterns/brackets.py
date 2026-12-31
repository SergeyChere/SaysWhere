# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""What stands in the brackets of a citation."""

from __future__ import annotations

import re

from .people import UP

SQUARE = re.compile(r"\[((?:[^\[\]\n]|\[[^\[\]\n]*\]){1,600})\]")
GROUP = re.compile(SQUARE.pattern + r"|\(((?:[^()\n]|\([^()\n]*\)){1,600})\)")
LEADS = re.compile(
    r"^\s*(?:(?:see|also|e\.?\s?g\.?|i\.?\s?e\.?|cf\.?|refs?\.?|references?|in|as in|for (?:example|instance"
    r"|review|a review),?|reviewed in|"
    r"compare|but|adapted from|data from|from|см\.?|также|напр\.?|например|ср\.?|цит\. по|див\.?|по)[\s,:]+)+",
    re.I,
)
# of a pair of brackets; "2020;395(1):497" and "2018; 2019a" are one
PIECES = re.compile(r"(?:[^;]|(?<=\d);(?=\s*\d+\s*[(:])|(?<=[\da-z]);(?=\s*(?:1[6-9]|20)\d\d[a-z]?\s*(?:[,;]|$)))+")
IBID = re.compile(r"\s*(?:see\s+|см\.\s+)?(?:ibid(?:em)?\b\.?|там же\b|там само\b)\.?", re.I)
LABEL = re.compile(rf"[{UP}][A-Za-z+]{{1,12}}\d{{2,4}}[a-z]?")
