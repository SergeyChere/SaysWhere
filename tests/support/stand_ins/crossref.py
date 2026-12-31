# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Crossref: works by their words or by their authors, journals, and the papers of a journal in a year."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from . import Services


def works(at: Services, query: dict) -> dict:
    """The likest first: those that share the most words with what is asked; or the books with an ISBN."""
    if isbn := re.match(r"isbn:(\d{13}),type:book,", query.get("filter", "")):
        books = [
            doi for doi, work in at.known.items() if isbn[1] in work.get("ISBN", ()) and "chapter" not in work["type"]
        ]
        return {"message": {"items": [{"DOI": doi, **at.known[doi]} for doi in books]}}
    asked = set(re.sub("[.,]", " ", query.get("query.bibliographic") or query["query.author"]).lower().split())
    signers = 9 if "query.author" in query else 1

    def likeness(doi: str) -> int:
        work = at.known[doi]
        said = [*work["title"], *(one["family"] for one in work["author"][:signers]), work["volume"]]
        return len(asked & set(" ".join(said).lower().split()))

    first, last = re.findall(r"date:(\d{4})", query["filter"]) if "filter" in query else ("0", "9999")
    there = [
        {"DOI": doi.upper(), **at.known[doi]}
        for doi in sorted(at.known, key=lambda doi: -likeness(doi))
        if int(first) <= at.known[doi]["issued"]["date-parts"][0][0] <= int(last)
    ]
    return {"message": {"items": there[: int(query["rows"])]}}


def work(at: Services, query: dict, doi: str) -> dict | None:
    return {"message": {"DOI": doi, **at.known[doi]}} if doi in at.known else None


def journals(at: Services, query: dict) -> dict:
    """Those that have each of the words asked for."""
    asked = _words(query["query"])
    return {"message": {"items": [one for one in at.journals if asked <= _words(one["title"])]}}


def papers(at: Services, query: dict, issn: str) -> dict:
    year, kinds = re.findall(r"date:([0-9]{4})", query["filter"])[0], query["filter"].split(",")
    there = [
        one for one in at.issues.get(f"{issn} {year}", []) if f"type:{one.get('type', 'journal-article')}" in kinds
    ]
    asked = set(query.get("query.bibliographic", "").lower().split())
    likest = sorted(there, key=lambda one: -len(asked & set(one["title"][0].lower().split())))
    return {"message": {"total-results": len(there), "items": likest[: int(query["rows"])]}}


def _words(text: str) -> set[str]:
    return set(re.findall(r"\w+", text.lower()))
