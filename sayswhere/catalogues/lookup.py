# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 SergeyChere
"""The work of a reference that gives no number, looked for at one service after another."""

from __future__ import annotations

from ..references import (
    NO_DOI,
    compare,
    elsewhere,
    journal_in,
    link_of,
    never_listed,
    of_physics,
    place_alone,
)
from .clues import who_cites
from .journals import papers_of
from .judging import another, in_that_place, is_in_another_journal, is_other, is_unlike, stands_there
from .loose_search import LooseSearch
from .questions import Question
from .services import Record, Services
from .weighing import Weighing

ALL = 1000  # papers of a volume, at most
OF_BEST = ("title", "author", "people", "year", "by", "differs", "abstract", "openalex")


class Lookup:
    """One service is asked after another until one has the work, signed as the reference has it: with nearly all the
    words of its title in the reference, and its first author and year; or, at Crossref, with the same author, journal,
    year, volume and first page. If none has it, there may be mistakes in it, and each is asked once more, in another
    way. What comes near and is not it is told: one that is known by its letters alone, with mistakes of the pen in its
    title, is not taken for it before the person says so."""

    def __init__(self, services: Services, work: dict, question: Question):
        self.services, self.work, self.question = services, work, question
        self.weighing = Weighing(question)
        self.asked: list[str] = []
        self.like: list[Record] = []  # all that Crossref has given

    def run(self) -> None:
        if not self._ask_all():
            return
        if not self.question.titled:
            self._ask_for_people()
            if self._is_open() and not self.work.get("there"):
                self._ask_for_place()
            if self._is_open() and self.question.title and not never_listed(self.question.entry):
                self._ask_loosely()
        self.weighing.settle()
        if self.weighing.best:
            self._take(self.weighing.best)
        else:
            self._tell_what_is_near()

    def _is_open(self) -> bool:
        """Whether nothing is known of the work yet, though all have answered."""
        return not (self.weighing.best or self.weighing.has_twin or self.work.get("missed"))

    def _weigh(self, records: list[Record], at: str, of_many: bool = False) -> None:
        for one in records:
            told = {} if self.question.titled else compare(one, self.question.entry)
            self.weighing.add({**one, "at": at, "differs": told}, of_many)

    def _ask_all(self) -> bool:
        """Each service in its turn, until one has the work; False if Crossref did not answer."""
        crossref = self.services.crossref
        for service in self.services.catalogues:
            if not service.can_be_asked(self.question):
                self.asked += [service.name] if service is crossref else []
                continue
            records = service.candidates(self.question)
            if service.trouble and service is crossref:
                self.work["unreached"] = service.trouble
                return False
            if service.trouble:
                self.work["missed"] = [*self.work.get("missed", ()), service.name]
                continue
            self.asked.append(service.name)
            self._weigh(records, service.name)
            if service is crossref and not self.question.titled:
                self._look_at_place(records)
            # another service may have another work with the title, where a reference is a title and no more
            if self.weighing.is_found and not self.question.titled:
                break
        return True

    def _look_at_place(self, records: list[Record]) -> None:
        """What stands where the reference says that its work does: that work, or another one."""
        entry = self.question.entry
        if there := another([one for one in records if stands_there(one, entry)], entry, is_other):
            self.work["there"] = there
        if not self.weighing.best:
            self.weighing.best, self.like = in_that_place(records, entry, self.question.title), records

    def _ask_for_people(self) -> None:
        """Another title of the same people, or this one, which the search has cut in another way: "133-Billion"."""
        if self.weighing.best or self.weighing.nearest or "arXiv" not in self.asked or not self.question.people:
            return
        self._weigh(self.services.arxiv.of_people(self.question), "arXiv")

    def _ask_for_place(self) -> None:
        """What stands there, whatever its title, is asked for by the place alone."""
        entry, title, crossref = self.question.entry, self.question.title, self.services.crossref
        crossref.forget_trouble()
        records = self._records_of_place()
        self.like = [*self.like, *records]
        self.weighing.best = in_that_place(records, entry, title)
        there = {}
        if not self.weighing.best:
            there = another([one for one in records if title or stands_there(one, entry)], entry, is_unlike)
        silent = [crossref.name] if crossref.is_silent else []
        if not (title or self.weighing.best or there or silent):
            there, silent = self._ask_for_volume()
        if silent:
            self.work["missed"] = silent
        elif there:
            self.work["there"] = there

    def _records_of_place(self) -> list[Record]:
        entry, crossref = self.question.entry, self.services.crossref
        if doi := of_physics(entry):  # the journal makes a DOI of the place
            found = crossref.record(doi)
            return [found] if found else []
        records = crossref.of_its_place(self.question)
        return [one for one in records if stands_there(one, entry)] if self.question.title else records

    def _ask_for_volume(self) -> tuple[dict, list[str]]:
        """Of the papers of that journal and year those of the volume: Crossref finds no page by where it begins,
        "1073-89"."""
        entry = self.question.entry
        name, year, volume, page = place_alone(entry)
        if not name or page < 2:
            return {}, []
        found = papers_of(self.services, name, year, f"{volume} {page}", most=ALL)
        self.weighing.best = in_that_place(found.papers, entry, self.question.title)
        if self.weighing.best:
            return {}, found.silent
        return another([one for one in found.papers if stands_there(one, entry)], entry, is_unlike), found.silent

    def _ask_loosely(self) -> None:
        for one in LooseSearch(self.services, self.work, self.question).records():
            self.weighing.add(one, of_many=True)

    def _take(self, best: Record) -> None:
        """The work is found."""
        entry, printed = self.question.entry, elsewhere(best, self.question.entry)
        if printed is None and not NO_DOI.search(journal_in(entry)[0]):
            if place := self.weighing.printed_elsewhere():
                best["differs"]["place"] = place
        self.work.pop("journal", None)
        if printed == []:
            self.work.pop("there", None)  # two notes stand on that page
        self.work["ids"].update({kind: number for kind, number in best["ids"].items() if number})
        self.work.update({key: best[key] for key in OF_BEST if key in best})
        self.work["link"] = link_of(self.work["ids"]) or best.get("link", "")

    def _tell_what_is_near(self) -> None:
        self._offer_other_journal()
        self.work.update(found=False, why=f"not at {_any_of(self.asked)}")
        near = self.weighing.told()
        if near:
            self.work["near"] = near[0]
        if near[1:]:
            self.work["also"] = near[1:]
        unlike = not near or near[0]["differs"].get("title") and not near[0].get("misspelt")
        if unlike and not self.question.titled and self.services.europepmc.name in self.asked:
            if cited := who_cites(self.services, self.question):
                self.work["cited"] = cited

    def _offer_other_journal(self) -> None:
        """Of a reference without a title: a work of the same author, year, volume and page in another journal."""
        if self.question.title:
            return
        one = next((one for one in self.like if is_in_another_journal(one, self.question.entry)), None)
        if one:
            place = f"{one['journal'].split(' | ')[0]} {one['volume']}:{one['pages']}"
            self.weighing.offer({**one, "at": self.services.crossref.name, "differs": {"place": [place, ""]}})


def _any_of(names: list[str]) -> str:
    return " or ".join(filter(None, (", ".join(names[:-1]), names[-1])))
