# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The places of a source that are closest to a phrase."""

from __future__ import annotations

import re

from ..text import GAP, TOKEN, key_of, keys, nearness, on_the_line, plainly

PLACES, MOST = 10, 50  # shown for a phrase at first, and at most
# of 100 phrases, so many have the right sentence among the first ten and the first twenty; and of those that have the
# source wrong, among the first ten (commands/corpus.py)
LIKELY = {10: 77, 20: 85, "wrong": 63}


def places(
    phrase: str,
    sentences: list[dict],
    count: int = PLACES,
    on: set[int] | frozenset = frozenset(),
    common: dict[str, float] | None = None,
) -> list[dict]:
    """The sentences of a source closest to a phrase, the closest first, those on the pages `on`, which the author
    names, before the others: "n" the number of the sentence, "text" as it is read, "words" where its words are the
    phrase's, "page" from 0, and "named" on the author's page. `common`: which share of the other sources has each
    word."""
    want, sets = keys(phrase), [keys(one["text"]) for one in sentences]
    found = nearness(want, sets, common)
    score = [near and near * (not drawn(one["text"])) for near, one in zip(found, sentences)]
    named = [one.get("page", -1) in on for one in sentences]
    order = sorted(range(len(sentences)), key=lambda i: (not named[i], -score[i], i))
    if len(sentences) > 2 * count:  # of an abstract every sentence is worth a look
        order = [i for i in order if score[i] > 0]
    return [{**shown(sentences, i, want), **({"named": True} if named[i] else {})} for i in order[:count]]


def drawn(text: str) -> bool:
    """Whether this is no sentence, but what a picture made of letters leaves in the text of a PDF: a chess board, "8
    0Z0Z0Z0Z 7 Z0Z0Z0Z0 ...". The numbers of its rows are found in many a phrase."""
    words = re.findall(r"\w+", text)
    return sum(map(_is_row, words)) > max(2, sum(word.isalpha() and len(word) > 2 for word in words))


def _is_row(word: str) -> bool:
    """Whether one number and letters take turns in a word."""
    runs = re.findall(r"\d+|\D+", word)
    return len(runs) > 4 and len({run for run in runs if run.isdecimal()}) == 1


def shown(sentences: list[dict], i: int, want: set[str]) -> dict:
    text = sentences[i]["text"].replace(GAP, "")
    return {
        "n": i,
        "text": text,
        "words": [[m.start(), m.end()] for m in TOKEN.finditer(text) if key_of(m.group()) in want],
        **{key: value for key, value in sentences[i].items() if key != "text"},
    }


def find(said: str, sentences: list[dict], count: int = MOST) -> list[dict]:
    """The sentences of a source that hold every one of the words that the person typed, each the beginning of a word
    there, in the order of the source, as `places` gives them."""
    want, out = tuple(plainly(word) for word in re.findall(r"[\w.]*\w", on_the_line(said))), []
    for i in range(len(sentences)) if want else ():
        one = shown(sentences, i, set())
        words = [(m, plainly(m.group())) for m in re.finditer(r"\w+(?:\.\w+)*", on_the_line(one["text"]))]
        if all(any(word.startswith(beginning) for _, word in words) for beginning in want):
            out.append({**one, "words": [[m.start(), m.end()] for m, word in words if word.startswith(want)]})
    return out[:count]


def pages_named(numbers: list[str], said: str) -> set[int]:
    """The pages, from 0, whose printed numbers are those that the author names, "45" or "45-47"; none if the source has
    no such pages."""
    found = [int(n) for n in re.findall(r"\d+", said or "")]
    if not found:
        return set()
    first, last = found[0], found[-1]
    if last < first:  # 1045-7
        last = int(str(first)[: -len(str(last))] + str(last))
    if last - first >= 100:
        return set()
    return {i for i, n in enumerate(numbers) if n.isdecimal() and first <= int(n) <= last}
