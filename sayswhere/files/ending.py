# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Where a list of references ends. What stands behind it is the text of the manuscript again, and an entry goes out to
the services: so a line is more of an entry only if something says so."""

from __future__ import annotations

import re
from enum import IntEnum

from .sections import is_outside
from .speaking import JOINING, WORD, small_words, speaks, stands_alone

NAME = 4  # words of a name, or fewer
SAYS_WHEN_OR_WHERE = re.compile(
    r"\b(?:1[6-9]|20)\d\d[a-z]?\b(?!-\d\d-\d\d)|https?:|www\.|\b10\.\d{4}|\barxiv:\s*\d", re.I
)
ENDED = re.compile(r"[^\W\d_A-Z]{2}[.?!)”\"]+(?:\s|$)")  # a sentence, and not an initial: "Oslo Press."
NEXT = re.compile(rf"{ENDED.pattern}\W*[^\W\d_]")  # and another behind it
NAMES_AND_YEAR = re.compile(r"(?:\W*\d{1,3}\W+)?\D+\b(?:19|20)\d\d[a-z]?\W*$")
# what an entry ends with that is not at its end: a comma, half an address
OPEN = re.compile(r"[,:&(\[{“‘«–—-]$|\b(?:doi|url)$", re.I)
TORN = re.compile(r"(?:https?:?/{0,2}|\b10\.|(?:https?://|www\.|doi\.org/|\b10\.\d{4})\S*[/._=?&%#~-])$", re.I)
PIECE = re.compile(  # the other half, and no address of its own, nor a day or a number
    r"(?!https?:|www\.|\d{4}-\d\d-\d\d$|[\d.,]+$)"
    r"(?:(?://|[a-z\d])[\w./~%?=&#:+-]*[\d/.]|[\w-]+\.[\w.-]+/)[\w./~%?=&#:+-]*$"
)
AT_ITS_END = re.compile(r"[.)\]”\"\d/]$|(?:https?:|www\.|\b10\.\d{4})\S*(?:\s\S+)?$|\w/\S+$", re.I)
AT = re.compile(r"https?:|www\.|\b10\.\d{4}", re.I)
ADDRESS = re.compile(
    r"\W*(?:https?:(?!\S*orcid)|www\.|(?:doi|pmc?id|isbn|issn)\b\W*\S*\d|arxiv\b[^.]{0,20}\d|url\b\W*(?:https?:|www\.)|10\.\d{4})",
    re.I,
)
# "In Proceedings of ...", "In 2016 IEEE ...", "In NIPS, 2017"; and no "In 2016 we", "In SM we"
PRINTED = re.compile(
    r"In:?\s+(?:Proc|Advances|(?:The )?(?:International|Annual)|\d{4}\s+(?:\d\S*\s+)?[A-Z]|[A-Z]{2,}\W{1,3}20\d\d)"
)
ACCESS = re.compile(
    r"\W*(?:available|retrieved|accessed|online|cited)\W+(?:at|from|on|online|in|via|https?|\d|[a-z]+ \d)", re.I
)


class End(IntEnum):
    """How much the page says that the last entry has come to its end above a line."""

    OPEN = 0  # more entries come below, and the line above runs to the edge
    MAYBE = 1  # one of both is otherwise
    LIKELY = 2  # both are: the next word would have had room there
    SURE = 3  # and a space parts them, or a paragraph is one line


def belongs(said: str, line: str, end: End) -> bool:
    """Whether a line that begins no entry is more of the last one, which has `said` so much."""
    whole, alone = _is_whole(said), stands_alone(line)
    if is_outside(line) and ("@" in line or not line.lstrip()[0].islower()):
        return end is End.OPEN and not whole
    if end is End.OPEN or goes_on_with(said, line) or end < End.SURE and is_its_address(said, line):
        return True
    if end is End.LIKELY:
        return not whole and (not alone or _is_only_names(said))
    return end is End.MAYBE and not (whole and alone)


def is_its_address(said: str, line: str) -> bool:
    """Whether a line is the address of an entry that has none yet, or the last word of one."""
    if len(line.split()) == 1 and said[-1] in "/-_=" and TORN.search(said):
        return True
    return bool(ADDRESS.match(line)) and not AT.search(said)


def goes_on_with(said: str, line: str) -> bool:
    """Whether the words tell that a line is more of an entry."""
    if is_parted(said, line):
        return True
    first = line.split()[0]
    small = len(first) > 1 and first[0].islower() or bool(re.match(r"[()\[\]{}.,;:”»]", first))
    return small and said[-1] not in ".?!" and not _is_whole(said)


def is_parted(said: str, line: str) -> bool:
    """Whether an entry breaks off before a line, which has the rest: half an address, a whole one, or its year."""
    first, *more = line.split()
    if TORN.search(said) and PIECE.match(first.rstrip(".,;)")) and ("/" in first or not more):
        return True
    if OPEN.search(said) or said.split()[-1] in JOINING and not AT_ITS_END.search(said) or closes(said, line):
        return True
    if ACCESS.match(line) or PRINTED.match(line):
        return True
    return not SAYS_WHEN_OR_WHERE.search(said) and bool(SAYS_WHEN_OR_WHERE.search(line)) and not speaks(line)


def _is_whole(said: str) -> bool:
    """Whether an entry may end here: it says when or where the work appeared, and has a title, or a volume and a
    page."""
    if not SAYS_WHEN_OR_WHERE.search(said) or not AT_ITS_END.search(said):
        return False
    return _has_title(said) or len(re.findall(r"\d+", said)) > 2


def _is_only_names(said: str) -> bool:
    """Whether an entry has come no further than its authors and its year."""
    return bool(NAMES_AND_YEAR.match(said)) and not _has_title(said)


def _has_title(said: str) -> bool:
    """Whether an entry has more than names: a word with a small letter, a second sentence, or many words together."""
    if small_words(said) or len(ENDED.findall(said)) > 1 or NEXT.search(said):
        return True
    return any(len(WORD.findall(part)) > NAME for part in re.split(r"[,;&]|\band\b", said))


def closes(before: str, line: str) -> bool:
    """Whether a line closes a round bracket that the text before it left open: "(Smith, Lee, & Roe," and "2000) say
    so"."""
    return before.rfind("(", -300) > before.rfind(")", -300) and bool(re.match(r"[^()]{0,120}\)", line))
