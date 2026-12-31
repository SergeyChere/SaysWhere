# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""What was said of a manuscript when an older SaysWhere read it otherwise."""

from __future__ import annotations

import re
from collections.abc import Iterable

from ..files import CELLS
from ..text import keys, likeness
from .choices import Choices
from .paper import Paper

SAME = 0.75  # how alike two readings of one phrase are at least, or of one entry: less may be another phrase
LONG, WORDS = 25, 5  # letters and words of a text that is known by a part of it
COMPARED, CANDIDATES = 2000, 5  # characters that are compared, and how many texts
# of an entry, "[Roe 2001] ", which an older SaysWhere left in the entry's text
LABEL = re.compile(r"^\[[^\]\n]{2,80}\]\s+(?=\S)")


def moved(paper: Paper, choices: Choices, entries: dict[str, str], lines: Iterable[dict]) -> dict[str, str]:
    """The phrases and the entries by which something is kept, and which are not here under that name: the fingerprint
    that each had -> the one that the same phrase or entry has now. `entries`: the words of the sources; `lines`: the
    answers, which stay as they were written, and are read by this."""
    # an older SaysWhere knew no rows of tables, and one that knew them kept a row with its head
    phrases, rows = {}, {}
    for key, claim, phrase in zip(paper.ids, paper.claims, paper.phrases):
        head = phrase.get("head", "")
        phrases[key] = _without_cells(claim, head)
        if head:
            rows[key] = claim
    of_phrases, of_entries = dict(choices.texts), dict(choices.texts)
    for line in lines:
        of_phrases[line["phrase_id"]], of_entries[line["source_id"]] = line["phrase"], line["source"]
    known, out = {*phrases, *entries}, {}
    for texts, find in (
        (of_entries, lambda text: _begins_with(text, entries)),
        (of_phrases, lambda text: CELLS in text and closest(text, rows) or closest(text, phrases)),
        (of_entries, lambda text: closest(text, entries)),
    ):
        for key, text in texts.items():
            if key not in known and key not in out and (found := find(text)):
                out[key] = found
    return out


def _without_cells(claim: str, head: str) -> str:
    return claim.removeprefix(f"{head}{CELLS}").replace(CELLS, " ")


def _begins_with(text: str, entries: dict[str, str]) -> str:
    """The entry with which a text begins that an older SaysWhere took for one: the rest, which stood behind the list,
    may be a phrase now, and most of it."""
    said = LABEL.sub("", text)
    held = [key for key, entry in entries.items() if len(entry) > LONG and said.startswith(entry)]
    return held[0] if len(held) == 1 else ""


def closest(text: str, texts: dict[str, str]) -> str:
    """The key of the text that is most like this one; "" if none is like enough. What was torn apart before, or was two
    in one, goes to the only text in which it stands whole, or with which it begins, or which has all its words in their
    order, with others between them."""
    text = LABEL.sub("", text)
    for way in (_holding, _with_the_words):
        held = way(text, texts)
        if len(held) == 1:
            return held[0]
    want, best = keys(text), (SAME, "")
    for key in sorted(texts, key=lambda key: -len(want & keys(texts[key])))[:CANDIDATES]:
        best = max(best, (likeness(text[:COMPARED], texts[key][:COMPARED]), key))
    return best[1]


def _holding(text: str, texts: dict[str, str]) -> list[str]:
    """The texts in which this one stands, or with which it begins."""
    said = text.rstrip("-\u2010\u00ad ")
    long = {key: other for key, other in texts.items() if min(len(said), len(other)) > LONG}
    return [key for key, other in long.items() if said in other or said.startswith(other)]


def _with_the_words(text: str, texts: dict[str, str]) -> list[str]:
    """The texts that have all the words of this one, in their order."""
    said, out = re.findall(r"\w+", text), []
    for key, other in texts.items() if len(said) > WORDS else ():
        rest = iter(re.findall(r"\w+", other))
        if all(word in rest for word in said):
            out.append(key)
    return out
