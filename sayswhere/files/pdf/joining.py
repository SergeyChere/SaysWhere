# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Lines put together into paragraphs."""

from __future__ import annotations

import re
from collections import Counter

from ..reading import NOWHERE

HYPHENS = "-\u2010\u00ad\x02"  # how a word broken at a line's end is marked; PDFium writes the last
# an address or a DOI at a line's end, and what goes on with it on the next line
CUT_ADDRESS = re.compile(r"(?:https?://|www\.|\b10\.\d{4,9}/)[^\s<>\"\u201c\u201d]*$", re.I)
# a DOI of the largest publisher, "10.1016/j.cp|c.2021.108171", cut anywhere
HALF, OTHER_HALF = re.compile(r"\b10\.1016/j\.[a-z]*$"), re.compile(r"[a-z]*\.(?:19|20)\d\d\.\d")
GOES_ON = re.compile(r"[a-z\d][^\s/._=%&?-]*[/._=%&?-]?[^\s]*\d|[a-z\d]+[/._=%&?-]\S")
MAYBE = "\ue004"  # a hyphen at a line's end inside a word, until the whole document tells whether it is the word's own


def joined(first: tuple[str, list], line: tuple[str, list]) -> tuple[str, list]:
    """A line added to its paragraph; a word broken at a line's end is whole again, but for its hyphen (settled)."""
    text, at = first
    if not text:
        return line
    if (
        (text[-1] in HYPHENS or text[-1] in "/_=&?%" and GOES_ON.match(line[0]))
        and CUT_ADDRESS.search(text[-300:])
        or HALF.search(text[-40:])
        and OTHER_HALF.match(line[0])
    ):
        # a hyphen of an address is its own
        return (text[:-1] + "-" if text[-1] in HYPHENS else text) + line[0], at + line[1]
    if text[-1:] in HYPHENS and len(text) > 1 and text[-2].isalpha() and line[0][:1].isalnum():
        if line[0][0].islower():
            text = text[:-1] + (MAYBE if not text[-2].isupper() else "-")  # NP-complete
        elif text[-1] != "-":  # a name of two parts, or a letter and a number: Addison-Wesley, COVID-19
            text = text[:-1] + "-"
    # a range of pages, 11-19, goes on
    elif not (text[-1:] in "-\u2013" and text[-2:-1].isdecimal() and line[0][:1].isdecimal()):
        text, at = text + " ", at + [NOWHERE]
    return text + line[0], at + line[1]


def settled(text: str, at: list, parted: Counter, whole: Counter) -> tuple[str, list]:
    """The hyphens at the ends of lines: one belongs to its word if the document writes the word with it more often than
    without it, inside its lines; or if the word has another hyphen beside it, "individual-|participant-data", and the
    document never writes the two parts as one. Any other has only broken the word."""
    if MAYBE not in text:
        return text, at
    gone = set()
    for i in (m.start() for m in re.finditer(MAYBE, text)):
        one, two = (
            re.search(r"[^\W\d_]*$", text[:i]).group().lower(),
            re.match(r"[^\W\d_]*", text[i + 1 :]).group().lower(),
        )
        longer = re.search(rf"[{HYPHENS}][^\W\d_]*$", text[:i]) or re.match(rf"[^\W\d_]*[{HYPHENS}]", text[i + 1 :])
        if parted[f"{one}-{two}"] <= whole[one + two] and (whole[one + two] or not longer):
            gone.add(i)
    return "".join("-" if letter == MAYBE else letter for i, letter in enumerate(text) if i not in gone), [
        place for i, place in enumerate(at) if i not in gone
    ]
