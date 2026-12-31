# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""What several modules look for in a reference: a word, a year, a stop."""

from __future__ import annotations

import re

WORD = re.compile(r"\w+(?:['\u2019\u02bc]\w+)*")
YEAR = r"(?:1[5-9]|20)\d\d[a-z]?"
STOP = re.compile(
    r"(?<=[^\W\d_][^\W\d_])(?<!\b[Vv]s)(?<!\bNo)(?<!\bSt)(?<!\bDr)(?<!\b[Vv]ol)(?<!\bJr)\.+\s+(?=\W*\w)"
    r"|(?<=\bJr)\.\s+(?=[A-Z]\w*\s+[a-z])|[?!]\.?\s+|(?:(?<=[\d)\]\u2019'\u201d+])|(?<=[\d\u00b0][^\W\d_]))\.\s+"
    r"|(?:(?<=\bin R)|(?<=\bfor R)|(?<=\bwith R)|(?<=\busing R))\.\s+(?=\W*\w)"  # the language of the statisticians
    r"|\s*//\s*|\s+/\s+"
)
