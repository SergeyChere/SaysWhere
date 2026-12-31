# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Raised numbers: those of sources, and powers."""

from __future__ import annotations

import re

# what a superscript of sources holds: 3 or 3,5 or 7-9; Unicode has a raised minus and no raised dash
CITED = re.compile(r"[\d,;\u2013\u2014\u2212\s-]+")
POWER = re.compile(r"[+\u2212\u2013-]?\d{1,3}")  # what a power holds: 2, 10, -1
# or n, 2n, n-1, 1/2; a, b and c are marks of notes
LETTERS = re.compile(r"[+\u2212\u2013-]?\d{0,2}[dijklmnpqstwxyzDKLMNT](?:[+\u2212\u2013-]\d{1,2})?|\d{1,2}/\d{1,2}")
# lengths of more than a letter, raised to areas and volumes
UNITS = {"cm", "mm", "km", "nm", "dm", "\u00b5m", "μm"}
# a name with a digit in it, a year, a version
NO_BASE = re.compile(r"[^\W\d_]{2}|(?:^|[^\d.])(?!2048)(?:1[6-9]|20)\d\ds?$|^v?\d+\.\d+\.\d+$|^v\d+\.\d+$")
RAISED = "\u2070\u00b9\u00b2\u00b3\u2074\u2075\u2076\u2077\u2078\u2079\u207a\u207b\u2071\u207f"


def power_follows(before: str) -> bool:
    """Whether a raised number right after this text is a power and not the number of a source: after a number (10 to
    the 9th, x1 squared), though not where its digits are part of a name ("COVID-19", "CP2K"), a year or a version
    ("v2.0"); after a letter that stands alone or is set as mathematics (n, x, R), after a unit of length (cm), and
    after a bracket that closes a formula rather than words: (n - 1) squared, but not (2019), (see below) or (AI)."""
    if not before or before[-1].isspace():
        return False
    # a letter with a hat is a letter
    last = before.rstrip("\u0300\u0301\u0302\u0303\u0304\u0307\u0308\u20d7")[-1:] or " "
    if "\U0001d400" <= last <= "\U0001d7ff":
        return True
    word = re.search(r"[^\s()\[\]/=+*,;\u00d7\u00b7]*$", before).group()
    if last.isdecimal() or re.search(r"\d[^\W\d_]$", word):
        return not NO_BASE.search(word)
    if last.isalpha():
        letters = re.search(r"[^\W\d_]+$", before).group()
        # but not "binary_c", nor "Eaton's"
        return letters in UNITS or len(letters) == 1 and not re.search(r"[^\W\d_]{2}\w*_|['\u2019]", word)
    if last in ")|":
        opening = before.rfind("(|"[")|".index(last)], 0, len(before) - 1)
        inside = before[opening + 1 : -1] if opening >= 0 else ""
        return bool(re.search(r"[^\W\d_]|[+\u2212\u00b7\u00d7/=<>-]", inside)) and not re.search(
            r"[^\W\d_]{3,}|^\w*[A-Z]\w*[A-Z]\w*$", inside
        )
    return False


def raised(before: str, text: str, after: str = "") -> str:
    """A run of raised characters as text, after what stands before it: a power becomes "^2" or "^(n-1)" (a number with
    a sign is one wherever it stands, and so is one before a sign), the numbers of sources become "[12]", anything else
    stays as it is."""
    # ten to the 4th or 5th
    tens = re.search(r"(?<![\w.])10$", before) and re.fullmatch(r"\d{1,2}\s?[\u2212\u2013-]\s?\d{1,2}", text)
    if (
        tens
        or POWER.fullmatch(text)
        and (
            not text[0].isdecimal()
            or after[:1] in tuple("=+\u2212\u00d7\u00b1<>\u2264\u2265/\u221d\u223c\u2248")
            or power_follows(before)
        )
        or LETTERS.fullmatch(text)
        and power_follows(before)
    ):
        text = text.replace("\u2212", "-").replace("\u2013", "-")
        return f"^{text}" if re.fullmatch(r"-?\w+", text) else f"^({text})"
    return f"[{text}]" if any(ch.isdecimal() for ch in text) and CITED.fullmatch(text) else text
