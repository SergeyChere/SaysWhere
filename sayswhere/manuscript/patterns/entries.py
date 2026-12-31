# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""How the entries of a list of references are written, and the addresses in them."""

from __future__ import annotations

import re

from .people import UP

PIECE_OF_ADDRESS = re.compile(r"\S*/\S*|https?:|www\.\S+|10\.\S*", re.I)
URL = re.compile(r"https?://[^\s<>\"\u201c\u201d\u00ab\u00bb]+", re.I)
# arXiv:, bioRxiv: and what is called like them
NUMBERED = re.compile(
    r"\b(?:doi:?\s*)?10\.\d{4,9}/[^\s\"<>\u201d\u00bb;]+|\bPMID:?\s*\d{4,9}|\bPMC\s?\d{4,9}"
    r"|\b[a-z]{0,8}xiv:\s*(?=[\w./-]*\d)[\w.-]+(?:/\d+)?",
    re.I,
)
# "https://doi.org/XXXXXXX.XXXXXXX", as a form of ACM has it
NO_SOURCE = re.compile(
    r"\borcid\.org/|\bror\.org/|\bcreativecommons\.org/|\bdoi\.org/(?:10\.)?(?:X{3,}|n{4,})|^mailto:", re.I
)
OWN = re.compile(
    r"\u00a9|\bpublished in\b|\bcopyright\b|\bISBN\b|\bISSN\b|\breference format\b|\bpermission to make\b|\b(?:to"
    r"|please|how to) cite\b",
    re.I,
)
QUOTED = re.compile(r"[\u201c\"\u00ab]([^\u201c\u201d\"\u00ab\u00bb\n]{15,250})[\u201d\"\u00bb]")
A_WORK = re.compile(
    r"\b(?:paper|article|study|review|report|preprint|book|chapter|thesis|dissertation|titled|entitled|стать\w+"
    r"|работ\w+|книг\w+)\W+(?:\w+\W+){0,2}$",
    re.I,
)
NOTES = re.compile(
    r"^\s*(?:(?:\d{1,2}|[IVX]+)[.)]?\s+)?(?:end\s?notes?|foot\s?notes?|notes|примечания|сноски|примітки)\s*:?\s*$", re.I
)
# an entry that no number begins: "Smith, J. (2020)."
DATED = re.compile(r"[^\W\d_][^()\n]{3,250}\((?:19|20)\d\d[a-z]?\)[.,:]")
# by its year, or by where it is to be had
ENDED = re.compile(
    r"\b(?:19|20)\d\d[a-z]?\W*(?:(?:URL|Online|Available(?: at| from| online)?|Retrieved from|Accessed)\W*)?$"
)
_NAME = rf"[{UP}][\w'\u2019-]+"
_INITIALS = rf"(?:[{UP}]\.[\s-]?){{1,3}}"
# how an entry begins that is signed: "Smith, J.", "J. Smith", "Smith JA,", "Smith, John, and Ann Lee. 2009."
SIGNED = re.compile(
    rf"\s*(?:\[?\d{{1,3}}[\].)]?|[-\u2022])?\s*(?:{_NAME},?\s+{_INITIALS}|{_INITIALS}{_NAME}"
    rf"|{_NAME}\s+[A-Z]{{1,3}}(?=\s*(?:[,.;:&]|and\b|et\b))|(?P<full>{_NAME}, {_NAME}[^\d()\n]{{0,300}}\. (?:19"
    r"|20)\d\d[a-z]?\. ))"
)
