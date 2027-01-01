# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 SergeyChere
"""Journals, conferences and archives where a title might stand."""

from __future__ import annotations

import re

from .patterns import STOP, WORD, YEAR

# how a long word ends that is no abbreviation: "Clustering", not "Endocrinol"
UNCUT = re.compile(r"(?:[aeiouy]|ing|ion|ment|al|(?<!h)er|or|en|ct|(?<!phy)s)$")
# "J. Appl. Phys. 5, 12", "Nature, vol. 5", "Blood 1997 90: 14": a journal, and its volume; not the year alone, which
# any title may have behind it, nor "Llama 2: Open", nor a book, "Real Boats, vol. 74 of Studies in Ponds"
# "npj 2D Materials", "eLife"
_SAID = (
    r"(?:[A-ZА-Я](?:[\w.&'\u2019/-]*|:(?=\s))|of|and|the|for|in|on|de|des|der|die|du|la|et|und|für|di|journal|letters"
    r"|&|npj|[1-4]D|[a-z][A-Z]\w+)"
)
JOURNAL = re.compile(
    rf"{_SAID}(?:\s+{_SAID}){{0,11}},?\s*(?!\([Vv]ol(?:ume|\.)?\s*\d+\))(?:\(?\b(?:[Vv]ol(?:ume|s)?|[Bb]d|[Tt]|Т)\b\.?\s*(?!{YEAR}\b|\d+\s+of\s+[A-Z])\d|(?!{YEAR}\b)[A-Z]?\d+[A-Z]?\s*(?:\(\s*\w|\s\d+\s?[-\u2013]\s?\d|(?<=\s)[A-Z]?\d{{2,6}}\W*$|[,:;]\s*(?:[a-z]{{1,8}}\b\.?\s*){{0,3}}[A-Za-z]?\d)|{YEAR}\s*[;,:(]?\s*(?:[Vv]ol\.?\s*)?\d+\s*(?:[(,:;.]|$)|{YEAR}\s*;\s*(?:\(\d+\)\s*:\s*)?[A-Z]{{0,3}}\d|\(\s*{YEAR}\s*\)\s*,?\s*(?:pp?\.\s*)?\d)"
)
NO_TITLE = re.compile(
    r"\s*(?:[Ii]n:|in\s+(?=(?:the\s+)?[A-Z\d])|Ph\.?\s?D|(?:Doctoral |Master'?s? )?(?:[Tt]hesis"
    r"|[Dd]issertation)\b|\[?[Aa]r[Xx]iv\b(?!:\s+[a-z]+\s+[a-z])|CoRR|bioRxiv|medRxiv|https?:|doi\b|URL\b"
    r"|Available\b|Accessed\b|Retrieved\b|Proc\.|J\.\s|IEEE Trans|ACM Trans)"
)
PLACE = re.compile(
    NO_TITLE.pattern
    + r"|\s*(?:In:?\s|(?:\w+ ){0,3}(?:Proceedings|Journal|Transactions|Annals|Bulletin|Letters|Archives|Quarterly"
    r"|Magazine|Review|Reviews|Conference|Acta)\b|IEEE\b|ACM\b|Advances in\b)"
)
ALONE = re.compile(r"(?<![\w.-])\d+(?!\w|\.\d|-[^\W\d])")  # a number, and not that of "SARS-CoV-2" or "Version 1.28"
_NAMES = r"(?:[A-Z][\w&.'\u2019-]*|of|the|and|for|in|on|&)"
# a journal by its name alone, "The Open Journal of Ponds, 8", or by a few letters, "A&A, in press"
NAMED = re.compile(
    rf"(?:{_NAMES}\s+)*(?:Journal|Transactions|Annals|Bulletin|Archives|Quarterly|Magazine|Acta)\b(?:\s+{_NAMES})*"
    r"(?:,?\s*\d+)?|[\w&.\s]{2,30},?\s*\(?(?i:in press|submitted|accepted|forthcoming|to appear)\)?"
)
YEARS = re.compile(rf"\b{YEAR}\s?[-\u2013]\s?{YEAR}\b")  # "Boats of the North 1776-1990"
GOES_ON = 3  # words behind the last number of a piece: so many are still its title
PARTED = re.compile(r"\s\d+\s\d+\s?[-\u2013]\s?\d$")  # "J. Ponds 5 12-9": nothing but spaces between the numbers


def is_journal(entry: str, at: int) -> bool:
    """Whether a journal and its volume stand here: "Phys. Rev. B 5, 12"; not a title in capitals and then the
    journal."""
    found = JOURNAL.match(entry, at)
    if not found:
        return False
    # "On Boats and Ponds of the North J. Ponds 5 12-9": no mark tells them apart
    if PARTED.search(found.group()) and len(WORD.findall(found.group())) > 10:
        return False
    pieces = [[word for word in part.split() if word[0].isalpha()] for part in STOP.split(found.group())]
    return not any(_is_sentence(piece) for piece in [piece for piece in pieces if piece][:-1])


def _is_sentence(piece: list[str]) -> bool:
    """Whether the words before a stop are no abbreviations: the title of a paper, not "Phys. Rev."."""
    last = piece[-1].rstrip(".")
    return len(piece) > 2 or len(last) > 6 and bool(UNCUT.search(last))


def is_place(piece: str) -> bool:
    """Whether a piece is a journal: with its numbers, "Agron. 3, 44-50 (1999)", "Biology of ponds 9, e56038", or as a
    paper in press has it. A title goes on behind its numbers, "Two Ponds at Ages 4-5 in the Northern Survey"."""
    if NAMED.fullmatch(piece):
        return True
    said = YEARS.sub("", piece)
    numbers = [*ALONE.finditer(said)]
    return (
        len(numbers) >= 2
        and len(WORD.findall(said[numbers[-1].end() :])) < GOES_ON
        and not any(word.islower() and len(word) > 3 for word in WORD.findall(piece))
        or bool(re.fullmatch(r"[^\d,.:;]{2,70},?\s\d{1,4},\s*[a-z]{0,6}\d+", piece))
    )
