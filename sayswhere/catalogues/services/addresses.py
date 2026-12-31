# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Whom SaysWhere asks about cited works."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Addresses:
    """Where the services answer. About a cited work nobody else is asked; the tests put servers of their own here."""

    crossref: str = "https://api.crossref.org"
    europepmc: str = "https://www.ebi.ac.uk/europepmc/webservices/rest"
    ncbi: str = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
    arxiv: str = "https://export.arxiv.org/api/query"
    datacite: str = "https://api.datacite.org"
    openalex: str = "https://api.openalex.org"
    openalex_texts: str = "https://content.openalex.org"
    openlibrary: str = "https://openlibrary.org"
    handles: str = "https://doi.org/api/handles"


@dataclass(frozen=True)
class Manners:
    """How they are asked: `contact` signs the requests, an e-mail or a page; `pause` is the shortest one between two of
    them, in seconds."""

    contact: str
    pause: float = 0.12
    proxies: dict | None = None

    @property
    def mail(self) -> str:
        return self.contact if "@" in self.contact and "://" not in self.contact else ""
