# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The places of a source that are closest to a phrase."""

from __future__ import annotations

import re
from urllib.parse import quote

from ..text import GAP, TOKEN, key_of, keys, nearness, on_the_line, plainly

PLACES, MOST = 10, 50  # shown for a phrase at first, and at most
# of 100 phrases, so many have the right sentence among the first ten and the first twenty; and of those that have the
# source wrong, among the first ten (corpus.py)
LIKELY = {10: 77, 20: 85, "wrong": 63}
WORDS = (5, 8)  # the words by which the browser finds a place on a page
MARKS = "\"'\u201c\u201d\u2018\u2019(),;:."
# a word that is on the page as it is here
PLAIN = re.compile(r"[(\"'\u201c\u2018]*[^\W\d_](?:[\w'\u2019-]*[^\W\d_])?[,;:.)\"'\u201d\u2019]*")


def places(
    phrase: str,
    sentences: list[dict],
    count: int = PLACES,
    on: set[int] | frozenset = frozenset(),
    common: dict[str, float] | None = None,
) -> list[dict]:
    """The sentences of a source closest to a phrase, the closest first, those on the pages `on`, which the author
    names, before the others: "n" the number of the sentence, "text" as it is read, "words" where its words are the
    phrase's, "page" from 0, and "named" on the author's page. `common`: which share of the other sources has each word
    (`sentences.scores`)."""
    want, sets = keys(phrase), [keys(one["text"]) for one in sentences]
    score = [found and found * (not drawn(one["text"])) for found, one in zip(nearness(want, sets, common), sentences)]

    def named(i):
        return sentences[i].get("page", -1) in on

    few = len(sentences) <= 2 * count  # of an abstract every sentence is worth a look
    order = [
        i for i in sorted(range(len(sentences)), key=lambda i: (not named(i), -score[i], i)) if score[i] > 0 or few
    ]
    return [
        {**shown(sentences, i, want), "named": True} if named(i) else shown(sentences, i, want) for i in order[:count]
    ]


def drawn(text: str) -> bool:
    """Whether this is no sentence, but what a picture made of letters leaves in the text of a PDF: a chess board, "8
    0Z0Z0Z0Z 7 Z0Z0Z0Z0 ...". The numbers of its rows are found in many a phrase."""
    words = re.findall(r"\w+", text)
    squares = [
        word
        for word in words
        if len(runs := re.findall(r"\d+|\D+", word)) > 4 and len({run for run in runs if run.isdecimal()}) == 1
    ]
    return len(squares) > max(2, sum(word.isalpha() and len(word) > 2 for word in words))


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
    want, out = [plainly(word) for word in re.findall(r"[\w.]*\w", on_the_line(said))], []
    for i in range(len(sentences)) if want else ():
        one = shown(sentences, i, set())
        text = on_the_line(one["text"])
        spans = [
            [m.start(), m.end()]
            for m in re.finditer(r"\w+(?:\.\w+)*", text)
            if plainly(m.group()).startswith(tuple(want))
        ]
        if all(any(plainly(text[a:b]).startswith(word) for a, b in spans) for word in want):
            out.append({**one, "words": spans})
    return out[:count]


def jump(sentences: list[dict], i: int, want: set[str]) -> str:
    """The words by which the browser finds a sentence on its page, written as the end of an address (":~:text=..."): 5
    to 8 in a row from a piece of it where nothing was left out, that stand once in the source, with the fewest quotes
    and hyphens, which pages write in several ways, and the most of the phrase's words; "" if it has no such piece."""
    whole = "\n".join(one["text"].lower() for one in sentences)
    best: tuple = ()
    pieces = sentences[i]["text"].split(GAP)
    for n, piece in enumerate(pieces):
        words = piece.split()
        if words and n and piece[0].isalnum():  # what was left out may touch the word: "years" and the "1" of a source
            words = words[1:]
        if words and n < len(pieces) - 1 and piece[-1].isalnum():
            words = words[:-1]
        runs, run = [], []
        for word in words + [""]:
            if PLAIN.fullmatch(word):
                run.append(word)
            else:
                runs.append(run)
                run = []
        for run in runs:
            for size in range(min(WORDS[1], len(run)), 2, -1):
                for at in range(len(run) - size + 1):
                    said = " ".join(run[at : at + size]).strip(MARKS)
                    rank = (
                        min(size, WORDS[0]),
                        whole.count(said.lower()) == 1,
                        -len(re.findall(r"[^\w\s,]", said)),
                        sum(key_of(re.sub(r"\W", "", word)) in want for word in run[at : at + size]),
                        -abs(size - 7),
                    )
                    if not best or rank > best[0]:
                        best = (rank, said)
    if not best:
        return ""
    return ":~:text=" + quote(best[1], safe="").replace("-", "%2D")


def pages_named(numbers: list[str], said: str) -> set[int]:
    """The pages, from 0, whose printed numbers are those that the author names, "45" or "45-47"; none if the source has
    no such pages."""
    found = [int(n) for n in re.findall(r"\d+", said or "")]
    if not found:
        return set()
    first, last = found[0], found[-1]
    if last < first:  # 1045-7
        last = int(str(first)[: -len(str(last))] + str(last))
    return (
        {i for i, n in enumerate(numbers) if n.isdecimal() and first <= int(n) <= last} if last - first < 100 else set()
    )
