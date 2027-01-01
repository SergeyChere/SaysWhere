# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 SergeyChere
"""The services that know papers, each in a module of its own."""

from __future__ import annotations

from .addresses import Addresses, Manners
from .arxiv import Arxiv, DataCite
from .catalogue import IDENTITY, Catalogue, Record, first_authors
from .crossref import Crossref, telling_words
from .europepmc import EuropePmc, numbers_of
from .handles import Handles
from .openalex import Copies, OpenAlex
from .openlibrary import OpenLibrary
from .pubmed import PubMedCentral
from .titles import PART, without_tags


class Services:
    """All of them, as they are asked for one person."""

    def __init__(self, manners: Manners, openalex_key: str = "", addresses: Addresses | None = None):
        at = addresses or Addresses()
        self.crossref = Crossref(at.crossref, manners)
        self.handles = Handles(at.handles, manners)
        self.datacite = DataCite(at.datacite, manners)
        self.arxiv = Arxiv(at.arxiv, self.datacite, manners)
        self.openalex = OpenAlex(at.openalex, at.openalex_texts, openalex_key, manners)
        self.europepmc = EuropePmc(at.europepmc, manners)
        self.pubmed = PubMedCentral(at.ncbi, manners)
        self.openlibrary = OpenLibrary(at.openlibrary, manners)
        self.all = (
            self.crossref,
            self.handles,
            self.arxiv,
            self.openalex,
            self.europepmc,
            self.pubmed,
            self.openlibrary,
        )

    @property
    def catalogues(self) -> tuple[Catalogue, ...]:
        """Those that are asked for the work of a reference, in this order."""
        return self.crossref, self.arxiv, self.openalex, self.europepmc, self.openlibrary

    def wake(self) -> None:
        """One that has failed is asked again at once."""
        for one in self.all:
            one.wake()


__all__ = [
    "Addresses",
    "Copies",
    "IDENTITY",
    "Manners",
    "PART",
    "Record",
    "Services",
    "first_authors",
    "numbers_of",
    "telling_words",
    "without_tags",
]
