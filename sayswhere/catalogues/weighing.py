# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The records that the services have for a reference: the best of those that are its work, and those that come near."""

from __future__ import annotations

from typing import NamedTuple

from ..references import differs, elsewhere, heavy, is_misspelt, is_nearly_title, is_same_title, same_hands
from ..text import plainly
from .judging import is_it, is_its_title, nearness, on_that_page
from .questions import WORD, Question
from .services import Record, first_authors

MOST = 3  # near ones that are told


class Near(NamedTuple):
    """A record that is not the work of the reference: how near it comes, and minus how many came before it."""

    share: float
    order: int
    record: Record


class Weighing:
    """`best`: the work of the reference; `near`: what comes near to it. Each record knows in "differs" what the
    reference has otherwise, and in "at" which service has it."""

    def __init__(self, question: Question):
        self.question = question
        self.best: Record | None = None
        self.near: list[Near] = []

    @property
    def nearest(self) -> Record | None:
        first = max(self.near, key=lambda one: one[:2], default=None)
        return first.record if first and first.share else None

    @property
    def is_found(self) -> bool:
        return self.best is not None and not heavy(self.best["differs"])

    @property
    def has_twin(self) -> bool:
        """Whether nothing is the work, but one has its very title."""
        return not self.best and self.nearest is not None and not self.nearest["differs"].get("title")

    def add(self, record: Record, of_many: bool = False) -> None:
        """`of_many`: one of a great number, so that one with a common name and with words that stand somewhere in the
        reference may be there by chance."""
        entry, titled = self.question.entry, self.question.titled
        if is_it(record, entry, titled) and (not of_many or is_its_title(record["title"], entry)):
            self.best = min(filter(None, (self.best, {**record, "by": "title"})), key=self._rank)
        elif not titled:
            self.near.append(Near(nearness(record, entry), -len(self.near), record))
        elif is_nearly_title(record["title"], entry):
            self.offer({**record, "differs": {"title": [[record["title"], entry]]}})

    def offer(self, record: Record) -> None:
        """One that the person may mean, whatever its title."""
        self.near.append(Near(1.0, 0, record))

    def _rank(self, record: Record) -> tuple:
        """The one that stands where the reference says goes before one that was printed elsewhere, for of a preprint
        nothing is known. If there is a title and no more, the one with this very title goes before all others."""
        there = elsewhere(record, self.question.entry)
        return (
            self.question.titled and not is_same_title(record["title"], self.question.entry),
            heavy(record["differs"]),
            2 if there is None else bool(there),
            not on_that_page(record, self.question.entry),
            differs(record["differs"]),
        )

    def settle(self) -> None:
        """All have been asked. The best is another paper, of other people, if one with a title like it has these; that
        one is meant then, and has mistakes in it."""
        if self.best and heavy(self.best["differs"]) and any(map(self._is_meant, self.near)):
            self.best = None

    def _is_meant(self, one: Near) -> bool:
        told = one.record["differs"]
        if not one.share or not told.get("title") or heavy(told):
            return False
        return is_misspelt(one.record["title"], self.question.entry)

    def printed_elsewhere(self) -> list[str] | None:
        """Where the best was printed, which is known as a preprint alone, though not in the year that is given."""
        for one in self.near:
            told = one.record["differs"]
            if "place" in told and "title" not in told and len(told.get("spelt", ())) < 2 and same_hands(told):
                return told["place"]
        return None

    def told(self) -> list[dict]:
        """What is told of the nearest, each work once."""
        out: dict[str, dict] = {}
        for one in sorted(self.near, key=_likelihood, reverse=True):
            # by their letters: a preprint and its print are one; a book and what is written of it are two
            letters = "".join(WORD.findall(plainly(one.record["title"] + one.record["author"])))
            if one.share and len(out) < MOST and letters not in out:
                out[letters] = self._told_of(one.record)
        return [*out.values()]

    def _told_of(self, record: Record) -> dict:
        told = {
            **{key: record[key] for key in ("at", "title", "year", "differs")},
            "kind": record.get("kind", ""),
            "take": _number_of(record["ids"]),
            **first_authors(record),
        }
        if record.get("signed"):
            told["signed"] = record["signed"]
        if record["differs"].get("title") and is_misspelt(record["title"], self.question.entry):
            told["misspelt"] = True
        return told


def _likelihood(one: Near) -> tuple:
    """Of two that are as near, the one with as many authors as the reference names."""
    unlike = abs(len(one.record["people"]) - one.record["differs"].get("of", 0))
    return one.share, -unlike, one.order


def _number_of(ids: dict[str, str]) -> str:
    """By which the person may take the work."""
    if ids.get("doi"):
        return ids["doi"]
    if ids.get("arxiv"):
        return f"arXiv:{ids['arxiv']}"
    return f"PMID: {ids['pmid']}" if ids.get("pmid") else ""
