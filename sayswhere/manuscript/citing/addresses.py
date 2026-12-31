# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Addresses and numbers of works in the text."""

from __future__ import annotations

import re

from ...files import Reading
from ...references import identifiers
from ..patterns import NO_SOURCE, OWN

FEW = 8  # words of a line that says no more than where a paper is


def trimmed(address: str) -> str:
    """An address without the punctuation of the sentence around it."""
    before = ""
    while address != before:
        before = address
        address = address.rstrip(".,;:!?'\"*_\\")
        for opening, closing in ("()", "[]"):
            if address.endswith(closing) and address.count(closing) > address.count(opening):
                address = address[:-1]
    return address


def is_no_source(reading: Reading, address: str, at: int) -> bool:
    """Whether an address is that of a person, of a licence or of nothing yet, or that of the manuscript itself:
    journals print it on the first page, behind the title, on a line of its own, beside the copyright, or after how
    the paper is to be cited."""
    if NO_SOURCE.search(address):
        return True
    text = reading.text
    if not reading.pages or reading.page_of(at):
        return False
    begin = text.rfind("\n", 0, at) + 1
    if not text[:begin].strip():
        return True
    if not identifiers(address) or text[at - 1 : at] in ("(", "["):
        return False
    line = text[begin : (text.find("\n", at) + 1 or len(text) + 1) - 1]
    said = re.findall(r"[^\W\d_]{2,}", line.replace(address, " "))
    title = set(re.findall(r"[^\W\d_]{4,}", text.lstrip().split("\n", 1)[0].lower()))
    return len(said) < FEW or bool(OWN.search(line)) or len(title) > 2 and title <= {word.lower() for word in said}
