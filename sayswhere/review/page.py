# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""A manuscript as the page shows it."""

from __future__ import annotations

import bisect
from collections import Counter
from typing import TYPE_CHECKING

from ..references import CARE, clue, near, unanswered, unfound
from .paper import Paper
from .reach import reach

if TYPE_CHECKING:
    from .document import Document

NO_PHRASE = (-1, 0)


def shown(document: Document) -> dict:
    """Its pages, or its text cut at its phrases, and where the citing ones stand."""
    paper, checks = document.paper, (document.checks.of(i) for i in range(len(document.paper.phrases)))
    cited = {
        i: {"checks": found, **({"mute": True} if paper.mute[i] else {})} for i, found in enumerate(checks) if found
    }
    unresolved = {one["cite"] for phrase in cited.values() for one in phrase["checks"] if not one["source"]}
    out = {
        "id": document.id,
        "name": document.meta["name"],
        "layout": document.layout,
        "language": document.paper.language,
        "list": paper.parsed["list"],
        "pages": paper.reading.pages,
        "sources": {key: _source(paper, one) for key, one in document.library.sources.items()},
        "care": CARE,
        "phrases": cited,
        "citations": [len(paper.cites) - len(unresolved), len(unresolved)],
    }
    if not paper.reading.pages:
        return {**out, "text": _blocks(paper, unresolved)}
    for i, phrase in cited.items():
        phrase["at"] = paper.reading.rectangles(*paper.phrases[i]["at"])
        marks = [paper.cites[one["cite"]]["at"] for one in phrase["checks"] if not one["source"]]
        phrase["open"] = [place for at in marks for place in paper.reading.rectangles(*at)]
    return out


def _source(paper: Paper, one: dict) -> dict:
    """`named`: where the text names the author of an entry that it does not cite."""
    out = {"text": one["text"], "label": one.get("label") or "", "listed": bool(one.get("listed"))}
    if "named" in one and paper.phrases:
        at = one["named"]
        out["named"] = {"phrase": max(0, paper.phrase_before(at)), "page": paper.reading.page_of(at)}
    return out


def _blocks(paper: Paper, unresolved: set[int]) -> list[list]:
    """The text of a file without pages: paragraphs of pieces, [words, the number of the phrase or -1, 1 for a citation
    that is not resolved]."""
    marks = _marks(paper, unresolved)
    blocks, at, state, cuts = [], 0, NO_PHRASE, sorted(marks)
    notes = {start: label for start, _, label, _ in paper.reading.notes}
    for line in paper.reading.text.split("\n"):
        block, end = [[f"{notes[at]}. ", -1, 0]] if at in notes else [], at + len(line)
        for cut in [*cuts[bisect.bisect_left(cuts, at) : bisect.bisect_left(cuts, end)], end]:
            if cut > at:
                block.append([paper.reading.text[at:cut], *state])
            state, at = marks.get(cut, state), cut
        blocks.append(block)
        at = end + 1
    return [block for block in blocks if block]


def _marks(paper: Paper, unresolved: set[int]) -> dict[int, tuple[int, int]]:
    """Where a phrase or such a citation begins or ends, and what stands from there on."""
    marks = {}
    for i, phrase in enumerate(paper.phrases):
        marks[phrase["at"][0]] = (i, 0)
        for n in phrase["cites"]:
            if n in unresolved:
                a, b = paper.cites[n]["at"]
                marks[a], marks[b] = (i, 1), (i, 0)
        marks.setdefault(phrase["at"][1], NO_PHRASE)
    return marks


def state(document: Document) -> dict:
    """What changes while the person works."""
    sources = of_sources(document)
    entries = [sources[key] for key in dict.fromkeys(document.paper.entries)]
    read, run = [one for one in entries if one["state"] == "done"], document.measurement.result()
    answers = {"-".join(pair): line["answer"] for pair, line in document.answers_that_stand().items()}
    return {
        "layout": document.layout,
        "asks": bool(document.shelf.reader),  # whether anybody is asked for anything: not without an e-mail
        "read": len(read),
        "of": len(entries),
        "texts": Counter(one["part"] or "no text" for one in read),
        "sources": sources,
        "reach": reach(document, sources),
        "answers": {check: one for check, one in answers.items() if not run or check not in run["hidden"]},
        "later": document.choices.later,
        "pace": document.answers.pace(),
        "measure": run,
    }


def of_sources(document: Document) -> dict[str, dict]:
    """What is told of each source."""
    return {key: _state_of(document, key) for key in document.library.sources}


def _state_of(document: Document, key: str) -> dict:
    library = document.library
    item, (wrong, small) = library.item(key), library.doubts(key)
    by_hand = unfound(item, library.entry(key))
    return {
        "state": item["state"],
        **{name: item.get(name, "") for name in ("outcome", "part", "query")},
        "called": library.called(key),
        "wrong": wrong,
        "slips": small,
        "unfound": by_hand,
        "clue": clue(item) if by_hand else "",
        "near": near(item),
        "unreached": unanswered(item),
    }
