# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The second look for the work of a reference, in loose words."""

from __future__ import annotations

import re

from ..references import (
    ABBREVIATED,
    compare,
    is_misspelt,
    journal_in,
    place_in,
    same_year,
    signer,
    signers,
)
from .journals import papers_of
from .judging import in_its_place, same_hand
from .questions import Question, words
from .services import Record, Services

OF_ARXIV = 1990  # there is nothing older
ALL = 1000  # papers of a journal and a year: of so many it is told what stands on a page
AS_LIKELY = 0.7  # of the likeliest of the works of the same people, the others are told as well
SHORT_NAME = re.compile(rf"\.|\b(?:{ABBREVIATED})\b")


class LooseSearch:
    """What may be the work of a reference that nobody has as it is written, for there are mistakes in its title or in
    its names. Each service is asked in loose words, and for many works: Crossref for those of that year that are most
    like it, and for those of the same people, arXiv for any words of the title, Open Library for a title without its
    author; and the journal for all of that year. Which of them may be meant is seen by their letters."""

    def __init__(self, services: Services, work: dict, question: Question):
        self.services, self.work, self.question = services, work, question

    def records(self) -> list[Record]:
        """What the journal has in the place of the work is told of the work itself."""
        papers, silent = self._ask()
        if not silent:
            printed, silent = self._ask_journal()
            papers += printed
        if silent:
            self.work["missed"] = silent
        return self._alike(papers) + self._of_same_people(papers)

    def _ask(self) -> tuple[list[Record], list[str]]:
        papers, silent = [], []
        for service, ask in self._ways():
            service.forget_trouble()
            papers += [{**one, "at": service.name} for one in ask(self.question)]
            if service.trouble and service.name not in silent:
                silent.append(service.name)
        return papers, silent

    def _ways(self) -> list[tuple]:
        """Whom to ask, and how."""
        question, ways = self.question, []
        crossref, arxiv, openlibrary = self.services.crossref, self.services.arxiv, self.services.openlibrary
        if question.year and question.people:  # a page of the web, or what an office has given out, is not there
            ways += [(crossref, crossref.of_its_year), (crossref, crossref.of_these_people)]
        if question.is_of_paper and question.year > OF_ARXIV:
            ways.append((arxiv, arxiv.with_words))
        if not question.is_of_paper and signer(question.entry, question.title):
            ways.append((openlibrary, openlibrary.by_anybody))
        return ways

    def _ask_journal(self) -> tuple[list[Record], list[str]]:
        entry = self.question.entry
        name, year = journal_in(entry)
        like = " ".join([self.question.title, *self.question.people])
        journal, printed, silent = papers_of(self.services, name, year, like)
        if journal:
            there = in_its_place(printed, entry) if journal["papers"] <= ALL else {}
            self.work["journal"] = {**journal, **there}
        elif name and not silent and not SHORT_NAME.search(name) and place_in(entry)[0]:
            self.work["unheard"] = name  # a short one may be that of a journal which has a long one there
        return [{**one, "at": journal["at"]} for one in printed], silent

    def _alike(self, papers: list[Record]) -> list[Record]:
        """Those that have half the words of their titles in the reference, or two of its people."""
        entry, have = self.question.entry, words(self.question.entry)
        return [
            {**one, "differs": compare(one, entry)}
            for one in papers
            if 2 * len(have & words(one["title"])) >= len(words(one["title"]))
            or self._met(one) > 1
            or is_misspelt(one["title"], entry)
        ]

    def _of_same_people(self, papers: list[Record]) -> list[Record]:
        """Those that the same people have signed, whatever their titles, the likeliest."""
        entry, title = self.question.entry, self.question.title
        named, out = signers(entry, title), []
        for one in papers:
            if one["title"] and self._met(one) and same_year(one, entry):
                if share := same_hand(one, entry, title, named):
                    out.append({**one, "differs": {"title": [[one["title"], title]]}, "signed": share})
        most = max((one["signed"] for one in out), default=0)
        return [one for one in out if one["signed"] >= AS_LIKELY * most]

    def _met(self, work: Record) -> int:
        """How many of its authors stand in the reference."""
        have = words(self.question.entry)
        families = (name.split(",")[0] if "," in name else name.split()[-1] for name in work["people"] if name.split())
        return sum(bool(words(family) & have) for family in families)
