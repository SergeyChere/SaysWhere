# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Where the sentences of a paragraph begin and end."""

from __future__ import annotations

import re
import unicodedata

from .marks import CITED, GAP, REF
from .words import WITHOUT_SPACES

OPENING = "\"'\u00ab\u201c\u201e(["
CLOSING = "\"'\u00bb\u201d)\\]"
BEHIND = rf"(?:[\s{GAP}{REF}]*{CITED}++[.]?)*[\s{GAP}{REF}]"  # the citations behind a sentence, and a space
SENTENCE_END = re.compile(
    rf"[.!?\u2026\u0589\u061f\u06d4\u0964\u0965][{CLOSING}]*{BEHIND}+"
    # no space follows the stops of Chinese and Japanese, and no capital
    rf"|(?P<wide>[\u3002\uff01\uff1f\uff61][{CLOSING}\u2019\u300d\u300f\uff09]*){BEHIND}*"
)
POINT = re.compile(r"(?<=\s)[\u2022\u25e6\u25aa\u2023\u25cf\u25a0](?=\s)")
WORD = re.compile(r"\w+")
# After these a full stop ends no sentence, whatever follows: a name does, a number, or what the word speaks of.
NEVER_ENDS = frozenset(
    """mr mrs ms dr prof st mt ft gen col lt sgt capt sen rep gov rev hon fig figs eq eqs ref refs p pp cf
vs viz approx ca resp e.g i.e op suppl см стр рис табл ср напр цит ук див""".split()
)
# and before a number neither does it after these
COUNTED = frozenset(
    """no nos n\u00b0 wt vol vols ch chap sec art tab jan feb mar apr jun jul aug sep sept oct nov dec
с т гл изд вып том""".split()
)
CYRILLIC = re.compile("[Ѐ-ӿ]")
LETTERS_WITH_DOTS = re.compile(
    r"(?:[^\W\d_\uac00-\ud7af]\.)+|Ph\.D\."
)  # J. or U.S. or a.m.; a Korean letter is a syllable
# The words that often begin an English sentence: after letters with dots, one of them says that the sentence has ended
# ("in the U.S. The Senate"), and a name says that it goes on ("the U.S. Senate").
STARTERS = frozenset(
    """
a an and are as at be been being but by can could did do does for from had has have he her his i if in into is it its
may might no not of on or our she should so than that the their them then there these they this those to was we were
what when where which while who whom why will with would you your also after before about over under between during than
such very more most other some any each both all only own same just how however since because although according many
several another
""".split()
)
QUOTED = (12, 1500)  # the characters of a source's sentence that is worth showing, at least and at most
DENSE = 3  # so many characters of English say as much as one of Chinese
PART = 500  # and of a part of what is longer


def ends_sentence(text: str, stop: int, nxt: int) -> bool:
    """Whether the mark that ends at `stop` ends a sentence, when the word after it begins at `nxt` with a capital or a
    digit."""
    if text[stop - 1] != ".":
        return True
    words = text[max(0, stop - 60) : stop].split()
    word = words[-1].lstrip(OPENING) if words else ""
    before = words[-2].strip(OPENING + ")],;:") if len(words) > 1 else ""
    after = WORD.match(text, nxt)
    follows = after.group().lower() if after else ""
    if _is_shortened(word.rstrip(".").lower(), before.lower(), follows):
        return False
    if not LETTERS_WITH_DOTS.fullmatch(word):
        return True
    if len(word) == 2 and (word[0].isupper() and (CYRILLIC.match(word) or words[-1][0] in OPENING)):
        return False  # an initial of a Russian or a Ukrainian name, or "(T. Schirmer, private communication)"
    return len(word) == 2 and _is_no_initial(word[0], before) or follows in STARTERS


def _is_shortened(word: str, before: str, follows: str) -> bool:
    """ "Dr. Smith", "et al. (2020)", and a word before its number, "vol. 55"."""
    if word in NEVER_ENDS or word in ("al", "др", "ін") and before in ("et", "и", "та"):
        return True
    return word in COUNTED and bool(re.search(r"\d", follows))


def _is_no_initial(letter: str, before: str) -> bool:
    """ "World War I. Germany", "vitamin C. Oranges"."""
    if letter.islower() or before.lower() in ("war", "part", "chapter", "act", "type", "phase"):
        return True
    return before[:1].islower() and before.lower() not in STARTERS


def sentence_spans(text: str) -> list[tuple[int, int]]:
    """Where the sentences of a paragraph begin and end. A point of a list is a sentence of its own, whatever stands
    before its mark."""
    points = [m.start() for m in POINT.finditer(text) if text[: m.start()].strip()]
    if points:
        parts = zip([0, *points], [*points, len(text)])
        return [(a + start, a + end) for a, b in parts for start, end in sentence_spans(text[a:b])]
    return [span for start, end in _cut(text) if (span := _without_spaces(text, start, end))[0] < span[1]]


def _cut(text: str) -> list[tuple[int, int]]:
    """A paragraph cut behind each mark that ends a sentence, and behind the citations that stand right after it."""
    spans, start = [], 0
    for end in SENTENCE_END.finditer(text):
        nxt = end.end()
        while nxt < len(text) and text[nxt] in OPENING:
            nxt += 1
        follows = text[nxt : nxt + 1]
        if (end["wide"] or _begins_sentence(follows)) and ends_sentence(text, end.start() + 1, nxt):
            spans.append((start, end.end()))
            start = end.end()
        elif CITED in end.group() and follows.islower():  # "... state. [1] showed that ..."
            spans.append((start, text.index(CITED, end.start())))
            start = spans[-1][1]
    return [*spans, (start, len(text))]


def is_worth_showing(said: str) -> bool:
    """Whether a sentence of a source is neither a scrap nor a table."""
    dense = len(WITHOUT_SPACES.findall(said))
    return QUOTED[0] <= len(said) + (DENSE - 1) * dense and len(said) <= QUOTED[1]


def _begins_sentence(letter: str) -> bool:
    """Whether a sentence may begin so: with a capital, a number, a citation, or a letter that has no capital."""
    return letter.isupper() or letter.isdecimal() or letter == CITED or unicodedata.category(letter or " ") == "Lo"


def _without_spaces(text: str, start: int, end: int) -> tuple[int, int]:
    said = text[start:end]
    return start + len(said) - len(said.lstrip()), end - len(said) + len(said.rstrip())


def in_parts(text: str, start: int, end: int) -> list[tuple[int, int]]:
    """A sentence as it is; and what is too long for one, a table or a list that a file gives without its stops, in
    parts that end with a piece of it, or at least with a word, so that nothing of a source is left out in silence."""
    out = []
    while end - start > (PART if out else QUOTED[1]):
        near = text[start : start + PART]
        cut = start + (
            max(near.rfind(mark, PART // 2) for mark in ("; ", "\t", "| ")) + 1
            or near.rfind(" ", PART // 2) + 1
            or PART
        )
        out.append((start, cut))
        start = cut
    return [*out, (start, end)]
