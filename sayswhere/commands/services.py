# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Whether the services answer: each is asked for something that is known."""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import NamedTuple

from .. import home
from ..catalogues import Question, Works, papers_of
from ..files import paper_text
from ..references import identifiers, journal_in
from ..sources import Reader

LECUN = "LeCun Y, Bengio Y, Hinton G. Deep learning. Nature 2015"
VASWANI = "Vaswani A, et al. Attention is all you need."
IOANNIDIS = (
    "Ioannidis JPA. Why most published research findings are false. PLoS Med 2005;2:e124. "
    "doi:10.1371/journal.pmed.0020124"
)


class Asker:
    """How the services are asked. Each answer is a dictionary; "unreached" says who did not answer."""

    def __init__(self, contact: str, key: str):
        self.works = Works(contact, key)
        self.services, self.reader = self.works.services, Reader(contact, works=self.works)

    def known(self, entry: str) -> dict:
        return self.works.resolve(identifiers(entry), entry)

    def read(self, entry: str) -> dict:
        return self.reader.look({"text": entry, "ids": identifiers(entry)})

    def copies(self, entry: str) -> dict:
        work = self.known(entry)
        return {**self.works.open_copies(work), "unreached": work["unreached"]}

    def text_at_pubmed(self, entry: str) -> dict:
        work, pubmed = self.known(entry), self.services.pubmed
        self.works.at_pmc(work, entry)  # by which it learns its number there
        body = pubmed.text(work["ids"]["pmcid"])[1]
        return {"text": paper_text(body or b"<none/>")[1], "unreached": pubmed.trouble}

    def text_at_openalex(self, entry: str) -> dict:
        kept = self.copies(entry).get("kept")
        return self.works.kept_text(kept) if kept else {"outcome": "none is kept"}

    def preprints(self, entry: str) -> dict:
        arxiv = self.services.arxiv
        return {"there": arxiv.candidates(Question(entry)), "unreached": arxiv.trouble}

    def preprint_at_datacite(self, entry: str) -> dict:
        datacite = self.services.arxiv.datacite
        found = datacite.numbered(identifiers(entry)["arxiv"])
        return {"there": [found] if found else [], "unreached": datacite.trouble}

    def year_of_journal(self, entry: str) -> dict:
        found = papers_of(self.services, *journal_in(entry))
        return {"there": found.papers, "unreached": self.services.crossref.works.trouble}

    def books(self, entry: str) -> dict:
        library = self.services.openlibrary
        return {"there": library.candidates(Question(entry)), "unreached": library.trouble}

    def book_at_crossref(self, isbn: str) -> dict:
        crossref = self.services.crossref
        return {"there": [*filter(None, [crossref.book(isbn)])], "unreached": crossref.trouble}

    def book_at_openlibrary(self, isbn: str) -> dict:
        library = self.services.openlibrary
        return {"there": [*filter(None, [library.book(isbn)])], "unreached": library.trouble}


class Check(NamedTuple):
    """Something that a service is asked, whether the answer is right, and what is told of it."""

    name: str
    ask: Callable[[Asker, str], dict]
    entry: str
    is_right: Callable[[dict], bool]
    told: Callable[[dict], str]


def _first(found: dict) -> str:
    return next((f"{one['title']}, {one['year']}" for one in found["there"]), "nothing")


def _size(item: dict) -> str:
    return f"{item.get('part')}, {len(item.get('sentences', ()))} sentences, {item.get('url')}"


def _letters(found: dict) -> str:
    return f"{len(found['text'])} characters" if found.get("text") else found.get("outcome", "nothing")


def _notices(work: dict) -> str:
    return "; ".join(f"{notice['label']} {notice['date']}" for notice in work["notices"])


def _has(title: str) -> Callable[[dict], bool]:
    return lambda found: any(title in one["title"].lower() for one in found["there"])


CHECKS = (
    Check(
        "Crossref, a work by its DOI",
        Asker.known,
        f"{LECUN}. doi:10.1038/nature14539",
        lambda work: work["title"] == "Deep learning" and not work.get("other"),
        lambda work: work["title"],
    ),
    Check(
        "Crossref, a work by its journal and page",
        Asker.known,
        f"{LECUN};521:436-44.",
        lambda work: work["ids"].get("doi") == "10.1038/nature14539",
        lambda work: work["ids"].get("doi", "nothing"),
    ),
    Check(
        "Crossref, a retraction",
        Asker.known,
        "Wakefield AJ, et al. Lancet 1998;351:637-41. doi:10.1016/S0140-6736(97)11096-0",
        lambda work: work["retracted"],
        _notices,
    ),
    Check(
        "Crossref, the papers of a journal and a year",
        Asker.year_of_journal,
        "Ioannidis JPA. Why most published research findings are false. PLoS Medicine 2005;2:e124.",
        _has("research findings are false"),
        lambda found: f"{len(found['there'])} papers",
    ),
    Check(
        "Crossref, a book by its ISBN",
        Asker.book_at_crossref,
        "9783030814649",
        lambda found: any(one["ids"]["doi"] == "10.1007/978-3-030-81465-6" for one in found["there"]),
        _first,
    ),
    Check(
        "doi.org, a DOI that is made up",
        Asker.known,
        "Nobody N. A paper that was never written. doi:10.1234/sayswhere-made-this-up",
        lambda work: work.get("why") == "no such DOI",
        lambda work: work.get("why", "found"),
    ),
    Check(
        "doi.org, a DOI of another agency",
        Asker.known,
        "The pandas development team. pandas-dev/pandas: Pandas. Zenodo. doi:10.5281/zenodo.3509134",
        lambda work: work["found"],
        lambda work: work.get("why", "exists, though Crossref does not know it"),
    ),
    Check(
        "Europe PMC, a full text",
        Asker.read,
        IOANNIDIS,
        lambda item: item.get("where") == "PubMed Central",
        _size,
    ),
    Check(
        "PubMed Central, the same text",
        Asker.text_at_pubmed,
        IOANNIDIS,
        lambda found: len(found["text"]) > 400,
        _letters,
    ),
    Check(
        "arXiv, a paper",
        Asker.read,
        f"{VASWANI} arXiv:1706.03762",
        lambda item: item["outcome"] == "read",
        _size,
    ),
    Check(
        "arXiv, a paper by its title",
        Asker.preprints,
        f"{VASWANI} 2017.",
        lambda found: any(one["ids"].get("arxiv") == "1706.03762" for one in found["there"]),
        _first,
    ),
    Check(
        "DataCite, a paper of arXiv",
        Asker.preprint_at_datacite,
        "arXiv:1706.03762",
        _has("attention is all you need"),
        _first,
    ),
    Check(
        "Open Library, a book",
        Asker.books,
        "Cormen TH, Leiserson CE, Rivest RL. Introduction to algorithms. MIT Press; 1990.",
        _has("introduction to algorithms"),
        _first,
    ),
    Check(
        "Open Library, a book by its ISBN",
        Asker.book_at_openlibrary,
        "9780980200447",
        _has("slow reading"),
        _first,
    ),
    Check(
        "OpenAlex, an open copy",
        Asker.copies,
        IOANNIDIS,
        lambda found: found["access"] == "open",
        lambda found: found["access"],
    ),
)
WITH_KEY = Check(
    "OpenAlex, a text out of a PDF",
    Asker.text_at_openalex,
    IOANNIDIS,
    lambda found: found["outcome"] == "read",
    _letters,
)


def main() -> int:
    settings = home.settings()
    contact, key = settings["email"], settings["openalex_key"]
    asker = Asker(contact or input("Your e-mail, which signs the requests: ").strip(), key)
    failed = [check.name for check in (*CHECKS, *([WITH_KEY] if key else [])) if not _is_fine(asker, check)]
    return int(bool(failed))


def _is_fine(asker: Asker, check: Check) -> bool:
    """Whether a service gives the right answer; it is told how it went."""
    started = time.monotonic()
    asker.works.wake()
    try:
        found = check.ask(asker, check.entry)
        trouble = found.get("unreached")
        fine, told = not trouble and check.is_right(found), trouble or check.told(found)
    except Exception as error:  # whatever it is, the others are still asked
        fine, told = False, f"{type(error).__name__}: {error}"
    print(f"{'ok    ' if fine else 'FAILED'} {check.name}: {told} ({time.monotonic() - started:.1f} s)", flush=True)
    return fine
