# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Whether a line is a sentence of the text, or begins with names, as an entry of a list of references does."""

from __future__ import annotations

import re

from ..text import LITTLE, PARTICLES
from .sections import AFFILIATION

WORD = re.compile(r"[^\W\d_][\w'’-]*")
JOINING = frozenset(["others"]).union(PARTICLES, *LITTLE.values())  # small words that stand among names as well
# words that make a sentence, and stand in no list of names; "He" and "Han" with a large letter are names
SAYING = re.compile(
    r"\b(?:was|were|is|are|been|has|have|had|we|our|they|their|this|these|wurden?|waren|ist|sind|hat|haben|wir|étaient"
    r"|était|sont|ont|nous|fueron|fue|han|foram|foi|был[аои]?|бул[аои])\b"
    r"|^(?:We|Our|They|Their|This|These|There|Wir|Unsere|Diese|Nous|Nos|Мы|Наш\w*|Эт[ои]|Ми|Ц[еі])\b"
)
INITIALS = re.compile(r"\W*(?:[^\W\d_]\.\s?){1,4}(?:was|were|is|are|has|have|had)\b")  # "M.R. was paid by"
# "The boats team. (2020)", as an entry begins; and "Roe et al. (2020) have", ", Roe (2020), a boat", as no entry does
FORMAL = re.compile(r"\d|[^.()]{3,120}(?<!\bal)\. \((?:(?:19|20)\d\d[a-z]?\b|n\.\s?d\.)")
QUOTING = re.compile(r"[^()]{3,150}\((?:19|20)\d\d[a-z]?\),? [a-z]")
# where the beginning of a line ends: at a stop, a quotation, an address; and where names do
STOP = re.compile(r"[.:;?!](?=\s|$)|[\"“”«]|https?:|www\.|\bdoi\b|//|\b10\.\d", re.I)
NAMES_END = re.compile(r",|\b(?:19|20)\d\d[a-z]?\b(?=[).,:;])")
# "Now, the boats", and no "Roe, A." nor "Roe, van der"
ADVERB = re.compile(r"[^\W\d_a-z]\w+, (?!(?:and|et|de|del|di|van|von|y)\b)[a-z]+ ")
IN_BRACKETS = re.compile(r"\((?:https?:|www\.)[^()\s]*\)")  # an address, as in "Ponds (www....) is a program"


def speaks(line: str) -> bool:
    """Whether a line begins as a sentence of the text does, "The study was approved", and not with names, as an entry:
    it has a word that no name has, or most of its words are small, and two of them are more than those that join the
    others. Names end at a comma or a year; a sentence does not that begins with a small word, "In 2021, we"."""
    if FORMAL.match(line):
        return False
    if INITIALS.match(line) or QUOTING.match(line):
        return True
    said = STOP.split(IN_BRACKETS.sub("", line).lstrip(' “"«([*'), maxsplit=1)[0]
    words = WORD.findall(said)
    if words and words[0].lower() not in JOINING and not ADVERB.match(said):
        words = WORD.findall(NAMES_END.split(said, maxsplit=1)[0])
    if SAYING.search(" ".join(words)):
        return True
    return 2 * sum(word[0].islower() for word in words) >= len(words) and small_words(" ".join(words)) > 1


def stands_alone(line: str) -> bool:
    """Whether a line is a sentence, or where somebody works, or a heading: a few words with no stop and no number but
    its own, "6. Outlook"."""
    said = re.sub(r"^\W*\d{1,2}[.)\]]\s+", "", line)
    if said.lstrip()[:1].islower() or said.lstrip()[:1] in ("(", "["):
        return False
    if speaks(said) or AFFILIATION.match(line):
        return True
    return len(said.split()) < 7 and not re.search(r"[\d.,;:(\[]", said)


def small_words(said: str) -> int:
    """How many words begin with a small letter and do more than join the others."""
    return sum(word[0].islower() and word not in JOINING for word in WORD.findall(said))
