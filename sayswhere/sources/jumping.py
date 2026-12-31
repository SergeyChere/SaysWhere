# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The words by which a browser finds a sentence on its page."""

from __future__ import annotations

import re
from collections.abc import Iterator
from urllib.parse import quote

from ..text import GAP, key_of

FEWEST, ENOUGH, USUAL, MOST = 3, 5, 7, 8  # words in a row
MARKS = "\"'\u201c\u201d\u2018\u2019(),;:."
# a word that is on the page as it is here
PLAIN = re.compile(r"[(\"'\u201c\u2018]*[^\W\d_](?:[\w'\u2019-]*[^\W\d_])?[,;:.)\"'\u201d\u2019]*")


def jump(sentences: list[dict], i: int, want: set[str]) -> str:
    """Written as the end of an address (":~:text=..."): 5 to 8 words in a row from a piece of the sentence where
    nothing was left out, that stand once in the source, with the fewest quotes and hyphens, which pages write in
    several ways, and the most of the phrase's words (`want`); "" if it has no such piece."""
    whole = "\n".join(one["text"].lower() for one in sentences)
    best: tuple = ()
    for words in _pieces(sentences[i]["text"]):
        said = " ".join(words).strip(MARKS)
        rank = (
            min(len(words), ENOUGH),
            whole.count(said.lower()) == 1,
            -len(re.findall(r"[^\w\s,]", said)),
            sum(key_of(re.sub(r"\W", "", word)) in want for word in words),
            -abs(len(words) - USUAL),
        )
        if not best or rank > best[0]:
            best = rank, said
    return ":~:text=" + quote(best[1], safe="").replace("-", "%2D") if best else ""


def _pieces(text: str) -> Iterator[list[str]]:
    """The words in a row of which one is chosen, the longest first."""
    for run in _runs(text):
        for size in range(min(MOST, len(run)), FEWEST - 1, -1):
            for at in range(len(run) - size + 1):
                yield run[at : at + size]


def _runs(text: str) -> Iterator[list[str]]:
    """The words in a row that are on the page as they are here."""
    pieces = text.split(GAP)
    for n, piece in enumerate(pieces):
        words = piece.split()
        # what was left out may touch the word: "years" and the "1" of a source
        if words and n and piece[0].isalnum():
            words = words[1:]
        if words and n < len(pieces) - 1 and piece[-1].isalnum():
            words = words[:-1]
        run: list[str] = []
        for word in words:
            if PLAIN.fullmatch(word):
                run.append(word)
            else:
                yield run
                run = []
        yield run
