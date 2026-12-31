# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The sentences of a manuscript, and what each of them cites."""

from __future__ import annotations

import re

from ..files import CELLS
from ..text import CITED, sentence_spans
from .citing import Mark
from .patterns import NUMBERED, PIECE_OF_ADDRESS, URL
from .text import Manuscript

PART_OF_SENTENCE = ("named", "address", "title")  # ways of citing whose words belong to the sentence
SECOND_LOOK = "second look"
MIN_WORDS = 3  # of a sentence that cites nothing


class Phrases:
    """`all`: the sentences, "at" where each stands, and "cites", the numbers of its citations in `cites`, which are in
    the order of the text."""

    def __init__(self, manuscript: Manuscript, cites: list[dict]):
        self.reading, self.text = manuscript.reading, manuscript.text
        self.all: list[dict] = []
        self.cites = cites

    def add(self, start: int, line: str, marks: list[Mark]) -> None:
        """A paragraph; a row of a table is one sentence."""
        first, row = len(self.all), self.reading.rows.get(start)
        spans = [(0, len(line))] if row and line.strip() else sentence_spans(_masked(line, start, marks))
        for a, b in spans:
            cited = any(start + a <= one.span[0] < start + b for one in marks)
            if cited or len(re.findall(r"[^\W\d_]+", line[a:b])) >= MIN_WORDS:
                head = {"head": row[1]} if row else {}
                self.all.append({"at": [start + a, start + b], "cites": [], **head})
        for one in marks:
            within = (n for n in range(first, len(self.all)) if self._holds(n, one.span[0]))
            n = next(within, len(self.all) - 1)
            if n >= 0:
                self._cite(n, one)

    def _holds(self, n: int, at: int) -> bool:
        a, b = self.all[n]["at"]
        return a <= at < b

    def phrase_at(self, at: int) -> int | None:
        return next((n for n in range(len(self.all)) if self._holds(n, at)), None)

    def _cite(self, n: int, one: Mark) -> None:
        """The same source, named twice in one sentence, is cited once."""
        for item in one.items:
            known = (self.cites[c]["found"] for c in self.all[n]["cites"])
            if len(item["found"]) != 1 or item["found"] not in known:
                self._add_cite(n, one.span, one.how, {**item, "at": [*(item.get("at") or one.span)]})

    def _add_cite(self, n: int, span: tuple[int, int], how: str, item: dict) -> None:
        self.all[n]["cites"].append(len(self.cites))
        written = " ".join(self.text[slice(*span)].split())
        self.cites.append({"span": [*span], "written": written, "how": how, "phrase": n, "page": "", **item})

    def ask(self, source: int, a: int, b: int, number: int = 0) -> None:
        """A question whether a piece of the text cites an entry, unless a citation there has its source, or, of a
        raised number, where it stands: the word before it may be a link to an address."""
        there = [one for one in self.cites if one["at"][0] < b and max(a, number) < one["at"][1]]
        for one in there:
            if not one["found"]:
                one.update(found=[source], unsure=True)
        n = None if there else self.phrase_at(a)
        if n is not None:
            self._add_cite(n, (a, b), SECOND_LOOK, {"found": [source], "unsure": True, "at": [a, b]})


def _masked(line: str, start: int, marks: list[Mark]) -> str:
    """A paragraph without the stops of its citations, which end no sentence."""
    out = [*line]
    for one in marks:
        a, b = one.span[0] - start, one.span[1] - start
        out[a:b] = ("N" if one.how in PART_OF_SENTENCE and not one.closed else CITED) * (b - a)
    return "".join(out)


def state_of(cite: dict) -> str:
    """ "found" for a citation with one source, "unsure" for one that may mean several, "unknown" for one that fits
    none."""
    if not cite["found"]:
        return "unknown"
    return "found" if len(cite["found"]) == 1 and not cite.get("unsure") else "unsure"


def is_worded(cite: dict) -> bool:
    """Whether a citation is made of words of the sentence: a name with an address behind it, "pondmq", and not the
    address itself or the piece of it that a line has cut."""
    said = cite["written"]
    is_address = URL.match(said) or NUMBERED.match(said) or PIECE_OF_ADDRESS.fullmatch(said)
    return cite["how"] == "address" and not is_address


def claim_of(text: str, parsed: dict, phrase: dict) -> str:
    """A phrase without its citations: the words that are looked for in the source."""
    return _without(text, phrase, [one for one in _sure(parsed, phrase) if not is_worded(one)])


def says_nothing(text: str, parsed: dict, phrase: dict) -> bool:
    """Whether a phrase has no words beside what it cites, so that there is nothing to check: numbers alone, as in a
    table without a head, or "Repository" with an address behind it."""
    return not re.search(r"[^\W\d_]{2}", _without(text, phrase, _sure(parsed, phrase)))


def _sure(parsed: dict, phrase: dict) -> list[dict]:
    """Its citations. What the second look found is no more than a question, and may hold words of the phrase."""
    return [one for one in (parsed["cites"][c] for c in phrase["cites"]) if one["how"] != SECOND_LOOK]


def _without(text: str, phrase: dict, cites: list[dict]) -> str:
    (a, b), out = phrase["at"], []
    at = a
    for start, end in sorted({tuple(one["span"]) for one in cites}):
        out.append(text[at : max(at, start)])
        at = max(at, min(end, b))
    said = re.sub(r"\s+([.,;:!?])", r"\1", " ".join("".join([*out, text[at:b]]).split()))
    return _with_head(phrase["head"], said) if "head" in phrase else said


def _with_head(head: str, row: str) -> str:
    """Of a row the cells that hold words or numbers, after what the head says of them."""
    cells = [cell.strip() for cell in row.split(CELLS.strip()) if re.search(r"\w", cell)]
    return CELLS.join(filter(None, [head, *cells]))
