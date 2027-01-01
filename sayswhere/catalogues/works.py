# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 SergeyChere
"""Cited works, looked for in all catalogues."""

from __future__ import annotations

from ..references import else_meant, link_of, mended
from ..text import Worded, unspoilt
from .judging import has_nothing_of, is_stray
from .lookup import Lookup
from .missing import Missing
from .questions import Question
from .registered import look_up_doi
from .services import IDENTITY, Addresses, Copies, Manners, Record, Services
from .texts import at_pmc, identify, open_copies


class Works:
    """Cited works, by their numbers or their references: what they are, their notices, and their text when it is
    open."""

    def __init__(
        self,
        contact: str,
        openalex_key: str = "",
        addresses: Addresses | None = None,
        pause: float = Manners.pause,
        proxies: dict | None = None,
    ):
        self.services = Services(Manners(contact, pause, proxies), openalex_key, addresses)
        self.missing = Missing(self.services)

    def wake(self, spent: bool = True) -> None:
        """Another try: a service that failed is asked again at once; and with `spent`, when the person wants it, also
        the one whose free allowance is used up."""
        self.services.wake()
        if spent:
            self.services.openalex.spent = 0.0

    def known(self, ids: dict, entry: str = "", titled: bool = False) -> dict:
        """A work as `resolve` gives it, and what PubMed and arXiv say of their numbers: all that is told of a reference
        without its text. "stray" is a number of arXiv that leads elsewhere than the DOI beside it."""
        entry = unspoilt(entry)
        work = self.resolve(ids, entry, titled)
        said, ids = "" if work.get("by") else entry, work["ids"]
        if not work["title"] and (ids.get("pmid") or ids.get("pmcid")):
            self.at_pmc(work, said)
        if ids.get("arxiv") and not work["abstract"]:
            self.at_arxiv(work, said)
        elif ids.get("arxiv") and said:  # DataCite is asked for that alone, as it answers sooner
            self._leads_elsewhere(work, self.services.datacite.numbered(ids["arxiv"]), said)
        return work

    def book(self, isbn: str) -> dict:
        """The book with an ISBN, as `known` gives a work. Crossref has those of the publishers of science."""
        crossref, library = self.services.crossref, self.services.openlibrary
        if record := crossref.book(isbn):
            return self.known(record["ids"])
        work, silent = _nothing_yet({}), crossref.trouble
        if record := library.book(isbn):
            work.update({key: record[key] for key in IDENTITY}, link=record["link"])
        else:
            work.update(
                found=False, why=f"not at {crossref.name} or {library.name}", unreached=silent or library.trouble
            )
        return work

    def resolve(self, ids: dict, entry: str = "", titled: bool = False) -> dict:
        """A work: its identifiers, its title, its notices and whether it was retracted. "found" is False for a
        reference that matched nothing, and for a DOI that does not exist ("why"); "other" says that the reference
        describes another work than its DOI; "unreached" which service did not answer. `titled`: the reference is a
        title and no more."""
        work = _nothing_yet(ids)
        if not ids:
            Lookup(self.services, work, Question(entry, titled)).run()
        if work["ids"].get("doi"):
            if look_up_doi(self.services, work, entry, titled) == 404:
                self._ask_others(work, entry)
            if meant := self._meant(work, entry):
                return meant
        work["link"] = work.get("link") or link_of(work["ids"])
        return work

    def _ask_others(self, work: dict, entry: str) -> None:
        """A DOI that is not at Crossref is at another agency, or nowhere. DataCite, which has most of these, says what
        it is; its year is that in which somebody has put the work there, and no other is said to be wrong."""
        doi, handles = work["ids"]["doi"], self.services.handles
        unknown = handles.is_unknown(doi)
        work["unreached"] = handles.trouble
        if unknown:
            work["found"], work["why"] = False, Worded("no such DOI")
        elif not work["unreached"] and (record := self.services.datacite.registered(doi)):
            identify(work, record, entry)
            work["abstract"] = record["abstract"]
            if record["kind"] == "data":
                work.update(other=work["other"] and has_nothing_of(record, entry), differs={})
            work["differs"].pop("year", None)

    def _meant(self, work: dict, entry: str) -> dict | None:
        """The work that is meant by a DOI with a mistake in it, before anything is said against it."""
        ids, dois = work["ids"], []
        if (not work["found"] or work.get("other")) and (longer := mended(entry, ids["doi"])):
            dois.append(longer)
        if not work["found"]:
            dois += else_meant(ids["doi"])
        for doi in dois:
            again = self.resolve({**ids, "doi": doi}, entry)
            if again["found"] and not again.get("other") and not again["unreached"]:
                return again
        return None

    def at_arxiv(self, work: dict, entry: str = "") -> None:
        """The title, the authors and the abstract of a paper by its number at arXiv."""
        arxiv, ids = self.services.arxiv, work["ids"]
        found = arxiv.numbered(ids["arxiv"])
        if found is None:
            work["unreached"] = work.get("unreached") or arxiv.trouble
            return
        if not found["abstract"] or found["title"] == "Error":
            if not ids.get("doi"):
                work.update(found=False, why=Worded("no such number at arXiv"))
            else:
                work["stray"] = {"number": f"arXiv:{ids.pop('arxiv')}", "title": ""}
            return
        if not work["title"]:
            identify(work, found, entry)
        elif self._leads_elsewhere(work, found, entry):
            return
        work["abstract"] = work["abstract"] or found["abstract"]

    @staticmethod
    def _leads_elsewhere(work: dict, found: Record | None, entry: str) -> bool:
        """Whether the paper under the number of arXiv that stands beside a DOI is another one: that is told, and
        nothing is taken from there."""
        if not found or not found["title"] or not is_stray(found, work, entry):
            return False
        work["stray"] = {"number": f"arXiv:{work['ids'].pop('arxiv')}", "title": found["title"]}
        return True

    def at_pmc(self, work: dict, entry: str = "") -> dict | None:
        """The full text of a work, if PubMed Central has it and it is open."""
        return at_pmc(self.services, work, entry)

    def open_copies(self, work: dict) -> Copies:
        return open_copies(self.services, work)

    def kept_text(self, number: str) -> dict:
        """The text of a paper that OpenAlex keeps under a number of its own."""
        return self.services.openalex.kept_text(number)


def _nothing_yet(ids: dict) -> dict:
    return {
        "ids": dict(ids),
        "title": "",
        "notices": [],
        "retracted": False,
        "found": True,
        "open": False,
        "abstract": "",
        "unreached": "",
    }
