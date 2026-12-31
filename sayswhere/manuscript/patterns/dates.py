# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""How a text says when something appeared."""

from __future__ import annotations

import re

from ...text import MONTH
from .places import DASH

_YEAR = r"(?:1[6-9]|20)\d\d"
YEAR = re.compile(r"(?<![\w.:/-])((?:1[6-9]|20)\d\d)([a-z](?![a-z]))?(?![\d/])")
MONTHS = frozenset(
    "january february march april may june july august september october november december jan feb mar apr jun "
    "jul aug sep sept oct nov dec".split()
)
WHEN = rf"(?:{MONTH}|Forthcoming|In press|Accepted|Submitted)\.?,? (?:19|20)"  # "(Feb. 2020)" names nobody
UNDATED = re.compile(
    r"\b(?:in press|in prep(?:aration)?\b|in revi(?:ew|sion)\b(?!\s+[a-z])|forthcoming|n\.\s?d\.(?:-[a-h]\b)?"
    r"|submitted|accepted|в печати|б\. г\.)",
    re.I,
)
# "(Freud, 1900/1955)", "Freud ([1900] 1955)"
FIRST_PRINT = re.compile(rf"(?:1[4-9]|20)\d\d/(?={_YEAR}(?!\d))|\[(?:1[4-9]|20)\d\d\]\s*(?={_YEAR}(?!\d))")
# "(2010-2014)", behind its first year
PERIOD = re.compile(rf"(?:{DASH}|\s+to\s+)(?:(?:1[6-9]|20)?\d\d(?!\d)|present|now|today|ongoing|н\. ?в|наст)", re.I)
