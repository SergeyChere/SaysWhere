# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Titles with mistakes of the pen in them."""

from __future__ import annotations

import difflib
import re

from ...text import apart, is_turned, plainly, spelt_out, spread
from ..reading import WORD, title_at, title_in
from .alignment import JOINING
from .limits import Spelling

ROMAN_NUMBERS = {roman: str(n) for n, roman in enumerate("I II III IV V VI VII VIII IX X XI XII".split(), 1)}
# how words are spelt in England, and in America
SPELLINGS = (
    ("ll", "l"),
    ("our", "or"),
    ("is", "iz"),
    ("ys", "yz"),
    ("ae", "e"),
    ("oe", "e"),
    ("tre", "ter"),
    ("ogue", "og"),
    ("dgement", "dgment"),
    ("ence", "ense"),
    ("amme", "am"),
)
PART = re.compile(r"[IVXLC]+|\d{1,3}")  # the number of a part before its title
OF_PRINCETON = re.compile(r"AM \d+(?: Volume \d+)?")  # what a record has behind the title of a book of Princeton


def is_same_title(one: str, other: str) -> bool:
    """Whether two titles have the same letters, whatever the capitals and the marks."""
    return _letters(one) == _letters(other)


def is_nearly_title(title: str, said: str) -> bool:
    """Whether somebody who has written a title, and no more, may mean this one: there are mistakes of the pen in it, or
    what stands behind the colon was left out."""
    ours, theirs = ([plainly(word) for word in WORD.findall(one)] for one in (title, said))
    return is_same_text(ours, theirs) or is_same_title(title.split(": ")[0], said)


def _letters(title: str) -> str:
    return "".join(WORD.findall(plainly(title)))


def is_misspelt(title: str, entry: str) -> bool:
    """Whether the title that a reference gives is this one with mistakes of the pen: a few letters are otherwise,
    however either is cut into words, "purific ation"; or a letter or two of any of its words, "thye". Another word is
    no mistake of the pen, unless it is a little one, or says once more what stands before it, "Structural intervention
    distance (SID)"."""
    at, said = title_at(entry), title_in(entry)
    if not at or not said:
        return False
    ours, theirs = ([plainly(word) for word in WORD.findall(one)] for one in (title, said))
    if len(theirs) < len(ours) <= 2 * len(theirs):  # a stop in the midst of the title: "HYSYS.Plant"
        longer = [plainly(word) for word in WORD.findall(entry[at[0] :])[: len(ours)]]
        if is_same_text(ours, longer):
            return True
    return is_same_text(ours, theirs)


def is_same_text(ours: list[str], theirs: list[str]) -> bool:
    want, said = "".join(ours), "".join(theirs)
    most = max(len(want), len(said))
    unlike = apart(want, said) if min(len(want), len(said)) > (1 - Spelling.TOO_MANY) * most else most
    if most > Spelling.SHORT and unlike <= Spelling.SLIPS * most or unlike > Spelling.TOO_MANY * most:
        return unlike <= Spelling.SLIPS * most
    return _has_the_same_words(ours, theirs)


def _has_the_same_words(ours: list[str], theirs: list[str]) -> bool:
    """Whether every word of the one stands in the other, with a letter or two otherwise, in the same order."""
    at, initials = 0, "".join(word[0] for word in ours)
    for word in theirs:
        while at < len(ours) and ours[at] in JOINING and not _is_slip(ours[at], word):
            at += 1
        if at < len(ours) and _is_slip(ours[at], word):
            at += 1
        elif word not in JOINING and not (len(word) > 1 and word in initials):
            return False
    return len(ours) > 2 and JOINING.issuperset(ours[at:])


def _is_slip(one: str, other: str) -> bool:
    return apart(one, other) <= (len(one) > 2) + (len(one) > 4) or is_turned(one, other)


def words_apart(title: str, given: str) -> list[list[str]]:
    """The words of a misspelt title that differ from those of the work; the whole of both where many do, or where they
    are cut otherwise."""
    ours, theirs, out = WORD.findall(title), WORD.findall(given), []
    plain, said = [*map(spelt_out, ours)], [*map(spelt_out, theirs)]
    for kind, i, j, k, m in difflib.SequenceMatcher(None, plain, said, autojunk=False).get_opcodes():
        if kind == "equal" or JOINING.issuperset([*plain[i:j], *said[k:m]]):
            continue
        if j - i == m - k:
            out += [[one, other] for one, other in zip(ours[i:j], theirs[k:m])]
        else:
            out.append([" ".join(ours[i:j]), " ".join(theirs[k:m])])
    few = len(out) < 4 and all(len(one.split()) < 4 for pair in out for one in pair)
    return out if few else [[title, given]]


def is_trifle(theirs: str, ours: str, title: str, entry: str, place: tuple[int, int], journal: str) -> bool:
    """Whether words that differ say nothing. `theirs` stand in the title of the record, `ours` at the `place` of the
    reference where its title is."""
    if _are_written_otherwise(theirs, ours):
        return True
    if theirs and ours:
        return False
    if ours:
        return _belongs_to_journal(ours, journal)
    if PART.fullmatch(theirs) and title.startswith(theirs) or OF_PRINCETON.fullmatch(theirs):
        return True
    behind = entry[place[1] : place[1] + 3 * len(theirs)]
    return _is_doubled(theirs, entry[slice(*place)]) or spread(behind)[0].startswith(spread(theirs)[0])


def _are_written_otherwise(theirs: str, ours: str) -> bool:
    """Whether words are the same ones cut otherwise, "γ γ", or spelt as in England; or one is a Roman number."""
    one, other = ("".join(spelt_out(word) for word in WORD.findall(text)) for text in (theirs, ours))
    if one == other or in_america(one) == in_america(other):
        return True
    if ROMAN_NUMBERS.get(theirs) == ours or ROMAN_NUMBERS.get(ours) == theirs:
        return True
    return spread(theirs)[0] == spread(ours)[0] != ""


def _belongs_to_journal(ours: str, journal: str) -> bool:
    """Whether words that only the reference has are those of the journal behind the title, or numbers."""
    names = [plainly(word) for word in WORD.findall(journal)]
    return all(len(word) < 2 or word.isdecimal() or plainly(word) in names for word in WORD.findall(ours))


def _is_doubled(theirs: str, given: str) -> bool:
    """Whether the record has the letters of a formula twice."""
    return all(len(word) < 3 and word in WORD.findall(given) for word in WORD.findall(theirs))


def in_america(word: str) -> str:
    """A word as it is spelt there: "modelling" is "modeling", and "behaviour" "behavior"."""
    for britain, america in SPELLINGS:
        word = word.replace(britain, america)
    return word
