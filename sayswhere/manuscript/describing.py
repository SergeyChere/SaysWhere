# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Whether a piece of text describes a source."""

from __future__ import annotations

import re

from ..references import is_paper, people_in, title_at
from .patterns import (
    AMONG_NAMES,
    DATED,
    ENDED,
    INITIALS,
    NUMBERED,
    PLACED,
    QUOTED,
    SIGNED,
    UNDATED,
    UP,
    URL,
    VOLUME,
    WHEN,
    YEAR,
)

LONGEST, LONGEST_TO_SEND, LONGEST_BY_NAMES = 600, 1200, 600  # characters
SPEAKS = frozenset(
    """we our us was were is are has have had been this these they it which that can may not but such both each
мы наш был была было были это эти что как не но они который которые ми був була було що вони які""".split()
)
# a citation in the midst of a text, "(Roe et al., 2018)", and what goes on behind it
CITES = re.compile(
    r"\((?!" + WHEN + r")(?:see |e\.g\.,? )?[" + UP + r"][^()]{2,60},? (?:19|20)\d\d[a-z]?(?:[;,][^()]*)?\)(?=.{40})"
)
# "Smith, J. Boats 2018", "Nature 5"
NAME_AND_YEAR = re.compile(
    r"[" + UP + r"][\w'\u2019.-]*(?:\s+[" + UP + r"&][\w.]*)*[\s,.;(]*(?:1[6-9]|20)\d\d|[" + UP + r"]\w*\.?\s+\d"
)


def describes(text: str, whole: bool = False) -> bool:
    """Whether a piece of text describes a source well enough to look it up: a year, with a volume and pages, or with an
    author's initials and the words of a title. `whole`: a note, which holds nothing else."""
    if not YEAR.search(text) or len(text) > LONGEST:
        return False
    if VOLUME.search(text) and re.search(r"[^\W\d_]{2,}", text) and NAME_AND_YEAR.search(text):
        return True
    if "." not in text or not (INITIALS.search(text) or QUOTED.search(text)):
        return False
    return len(re.findall(r"[^\W\d_]{3,}", INITIALS.sub(" ", text))) >= (3 if whole else 4)


def is_reference(text: str) -> bool:
    """Whether an entry may be sent out to look it up. A paragraph of the manuscript that was taken for an entry never
    is: it is long, it speaks in sentences (we, was, which), it cites others in its midst, or has neither a year nor a
    place. A title may speak as well, "Absence of evidence is not evidence of absence", and name a conference in
    brackets: more is let pass of an entry that is signed as entries are and says where it stands, or that begins with
    the names of people and a title."""
    if len(text) > LONGEST_TO_SEND:
        return False
    people, title = _beginning(text)
    formed, said = _is_formed(text, people), re.findall(r"\w+", text.lower())
    most = max(4, 0.2 * len(said)) if formed else max(1, 0.05 * len(said))
    if sum(word in SPEAKS for word in said) > most or not formed and CITES.search(text):
        return False
    if any(sign.search(text) for sign in (YEAR, UNDATED, VOLUME, URL, NUMBERED)):
        return True
    speaks = SPEAKS.intersection(re.findall(r"\w+", title.lower()))
    return people > 1 and len(text) <= LONGEST_BY_NAMES and not speaks


def _is_formed(text: str, people: int) -> bool:
    """Whether a text has the form of an entry."""
    signed = SIGNED.match(text)
    if signed and (signed["full"] or PLACED.search(text) or NUMBERED.search(text) or DATED.match(text)):
        return True
    return people > 1 or people == 1 and bool(is_paper(text) or ENDED.search(text))


def _beginning(text: str) -> tuple[int, str]:
    """How many people an entry names at its beginning, each with a first name or initials and with nothing else said
    there, and the title that stands behind them."""
    at = title_at(text)
    if not at:
        return 0, ""
    names, title = text[: at[0]], text[slice(*at)]
    if names.count("(") != names.count(")") or title[:1].islower():
        return 0, title  # "Shiny (Chang et al. 2016) is a package", "Lee et al. (2020) have shown that"
    people, more = people_in(names)
    small = {word for word in re.findall(r"[^\W\d_]+", names) if word[0].islower()}
    if not small <= AMONG_NAMES or not all(one.initials or len(one.words) > 1 for one in people):
        return 0, title
    return len(people) + more, title
