# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Where the sentences of a paragraph begin and end."""

from __future__ import annotations

import re

from .marks import CITED, GAP, REF

OPENING = "\"'\u00ab\u201c\u201e(["
SENTENCE_END = re.compile(
    r"[.!?\u2026][\"'\u00bb\u201d)\]]*(?:[\s" + GAP + REF + "]*" + CITED + r"++[.]?)*[\s" + GAP + REF + r"]+"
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
LETTERS_WITH_DOTS = re.compile(r"(?:[^\W\d_]\.)+|Ph\.D\.")  # J. or U.S. or a.m.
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
PART = 500  # and of a part of what is longer


def ends_sentence(text: str, stop: int, nxt: int) -> bool:
    """Whether the mark that ends at `stop` ends a sentence, when the word after it begins at `nxt` with a capital or a
    digit. A full stop does not end one after an initial ("George W. Bush"), after letters with dots ("the U.S. Senate",
    "5 a.m. Monday"), unless a word that often begins a sentence follows, after a shortened word ("Dr. Smith", "Fig. 2",
    "et al. (2020)"), and between a shortened word and its number ("vol. 55", "Dec. 5")."""
    if text[stop - 1] != ".":
        return True
    words = text[max(0, stop - 60) : stop].split()
    word = words[-1].lstrip(OPENING) if words else ""
    bare, before = word.rstrip(".").lower(), words[-2].strip(OPENING + ")],;:") if len(words) > 1 else ""
    after = WORD.match(text, nxt)
    follows = after.group().lower() if after else ""
    if bare in NEVER_ENDS or (bare in ("al", "др", "ін") and before.lower() in ("et", "и", "та")):
        return False
    if bare in COUNTED and re.search(r"\d", follows):
        return False
    if not LETTERS_WITH_DOTS.fullmatch(word):
        return True
    if len(word) == 2 and word[0].isupper() and "Ѐ" <= word[0] <= "ӿ":
        return False  # an initial of a Russian or a Ukrainian name
    if words[-1][0] in OPENING and len(word) == 2 and word[0].isupper():
        return False  # "(T. Schirmer, private communication)"
    if len(word) == 2 and (
        not word[0].isupper()
        or before.lower() in ("war", "part", "chapter", "act", "type", "phase")
        or (before[:1].islower() and before.lower() not in STARTERS)
    ):
        return True  # "World War I. Germany", "vitamin C. Oranges": a letter that is no initial
    return follows in STARTERS


def sentence_spans(text: str) -> list[tuple[int, int]]:
    """Where the sentences of a paragraph begin and end: a full stop, a question or an exclamation mark, with the
    citations that stand right after it, then a capital letter or a digit, in any alphabet. A point of a list is a
    sentence of its own, whatever stands before its mark."""
    points = [m.start() for m in POINT.finditer(text) if text[: m.start()].strip()]
    if points:
        return [
            (a + s, a + e) for a, b in zip([0, *points], [*points, len(text)]) for s, e in sentence_spans(text[a:b])
        ]
    spans, start = [], 0
    for end in SENTENCE_END.finditer(text):
        nxt = end.end()
        while nxt < len(text) and text[nxt] in OPENING:
            nxt += 1
        if (
            nxt < len(text)
            and (text[nxt].isupper() or text[nxt].isdecimal() or text[nxt] == CITED)
            and ends_sentence(text, end.start() + 1, nxt)
        ):
            spans.append((start, end.end()))
            start = end.end()
        elif CITED in end.group() and nxt < len(text) and text[nxt].islower():  # "... state. [1] showed that ..."
            spans.append((start, text.index(CITED, end.start())))
            start = spans[-1][1]
    spans.append((start, len(text)))
    out = []
    for s, e in spans:
        while s < e and text[s].isspace():
            s += 1
        while e > s and text[e - 1].isspace():
            e -= 1
        if e > s:
            out.append((s, e))
    return out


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
