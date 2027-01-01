# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 SergeyChere
"""The services that know papers, all on one port of this computer, each under its own path; a module for each."""

from __future__ import annotations

import json
import re
from urllib.parse import parse_qs, unquote, urlsplit

from sayswhere.catalogues.services.addresses import Addresses
from sayswhere.catalogues.works import Works
from tests.support.sites import CONTACT, Site

from . import arxiv, crossref, europepmc, openalex, openlibrary
from .records import BOOKS, CROSSREF, JATS, JOURNALS, PREPRINTS

SETTINGS = frozenset(  # of a request, which tell nothing of a manuscript
    "select rows mailto email resultType format pageSize max_results limit fields".split()
)


def handle(at: Services, query: dict, doi: str) -> dict | None:
    return {"responseCode": 1} if doi.startswith("10.5281/zenodo.") else None


ROUTES = {  # a path -> who answers there; what stands in the brackets is told
    r"/crossref/works": crossref.works,
    r"/crossref/works/(.+)": crossref.work,
    r"/crossref/journals": crossref.journals,
    r"/crossref/journals/([^/]+)/works": crossref.papers,
    r"/handles/(.+)": handle,
    r"/europepmc/search": europepmc.search,
    r"/europepmc/PMC(\d+)/.*": europepmc.text,
    r"/ncbi/efetch\.fcgi": europepmc.text_at_pubmed,
    r"/arxiv": arxiv.papers,
    r"/datacite/dois": arxiv.at_datacite,
    r"/datacite/dois/10\.48550/arXiv\.(.+)": arxiv.one_at_datacite,
    r"/datacite/dois/(.+)": arxiv.other_at_datacite,
    r"/openlibrary/search\.json": openlibrary.books,
    r"/openlibrary/api/books": openlibrary.editions,
    r"/openalex/works": openalex.works,
    r"/openalex/works/https://doi\.org/(.+)": openalex.copies,
    r"/content/works/W(\d+)\..*": openalex.text,
}


class Services(Site):
    """`more` works by their DOI, and `full`: a DOI -> the paper in JATS, which Europe PMC then has. A test may fill the
    shelves below."""

    def __init__(self, open_page: str = "", more: dict | None = None, full: dict | None = None):
        self.open_page = open_page
        self.known = {**CROSSREF, **(more or {})}
        self.journals, self.books, self.preprints = JOURNALS, BOOKS, {**PREPRINTS}
        self.full = {"10.1000/good": JATS, **(full or {})}
        self.deposits: dict[str, tuple] = {}  # a DOI of DataCite -> the title, the authors, the year, the kind
        self.failing: dict[str, list[int]] = {}  # the beginning of a path -> the errors that the next requests get
        self.kept: dict[str, str] = {}  # a DOI -> the paper in TEI, which OpenAlex keeps
        self.licence = ""  # of the open copies
        self.medline: list[dict] = []  # what only Europe PMC has, as it gives it
        self.editions: dict[str, dict] = {}  # "ISBN:9780306406157": the book as Open Library gives it
        self.citing: dict[str, list[dict]] = {}  # a title -> the papers in whose lists it stands, the oldest first
        self.printed: dict[str, int] = {}  # "J Ponds 1998": how many papers of it Europe PMC has
        self.issues: dict[str, list[dict]] = {}  # "1000-0002 1998": the papers of that journal and year at Crossref
        super().__init__({}, self.reply)

    def works(self, openalex_key: str = "", pause: float = 0.0) -> Works:
        """The program's own client, asking these stand-ins."""
        names = {name: name for name in Addresses.__dataclass_fields__} | {"openalex_texts": "content"}
        here = Addresses(**{name: f"{self.base}/{path}" for name, path in names.items()})
        return Works(CONTACT, openalex_key, here, pause, proxies={})

    def asked(self) -> list[str]:
        """What the program has told them: the words and the numbers of every request, as a person would read them."""
        return [_as_words(path) for path in self.paths()]

    def reply(self, path: str, query: dict) -> tuple:
        for start, statuses in self.failing.items():
            if path.startswith(start) and statuses:
                said = b"<html>The proxy of your hospital says hello</html"
                return statuses.pop(), {"Content-Type": "text/html"}, said
        found = self._found(path, query)
        if found is None:
            return 404, {"Content-Type": "text/plain"}, b"Resource not found."
        if isinstance(found, bytes):
            return 200, {"Content-Type": "application/xml"}, found
        return 200, {"Content-Type": "application/json"}, json.dumps(found).encode()

    def _found(self, path: str, query: dict) -> dict | bytes | None:
        for pattern, answer in ROUTES.items():
            if there := re.fullmatch(pattern, path):
                return answer(self, query, *there.groups())
        return None


def _as_words(path: str) -> str:
    parts = urlsplit(path)
    told = [said[0] for name, said in parse_qs(parts.query).items() if name not in SETTINGS]
    return " ".join([unquote(parts.path).split("/", 2)[-1], *told])
