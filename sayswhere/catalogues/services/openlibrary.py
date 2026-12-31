# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Open Library: books."""

from __future__ import annotations

from urllib.parse import urlencode

from ...references import signer
from ..questions import WORD, Question
from .addresses import Manners
from .catalogue import Record
from .service import Client, Service
from .titles import PRINT

FEW, MANY = 5, 20  # books in an answer: to a search, and to one without the author


class OpenLibrary(Client):
    name = "Open Library"

    def __init__(self, address: str, manners: Manners):
        self.service = Service(self.name, manners, pauses=9)
        self.services = (self.service,)
        self.address = address

    def can_be_asked(self, question: Question) -> bool:
        return question.has_title

    def candidates(self, question: Question) -> list[Record]:
        return self._search(question.title, "" if question.titled else signer(question.entry, question.title))

    def by_anybody(self, question: Question) -> list[Record]:
        """Books with such a title, whoever wrote them."""
        return self._search(question.title, "", MANY)

    def _search(self, title: str, author: str, most: int = FEW) -> list[Record]:
        params = {
            "title": " ".join(WORD.findall(title.split(": ")[0])),
            **({"author": author} if author else {}),
            "limit": str(most),
            "fields": "key,title,author_name,first_publish_year",
        }
        _, data = self.service.json(f"{self.address}/search.json?{urlencode(params)}", "docs")
        return [record_of(item) for item in data.get("docs") or []]


def record_of(item: dict) -> Record:
    """A book with all its editions at once, the first of them first."""
    people = [str(one) for one in item.get("author_name") or []]
    return {
        "title": PRINT.sub("", str(item.get("title") or "")),
        "author": people[0].split()[-1] if people and people[0] else "",
        "people": people,
        "year": item.get("first_publish_year"),
        "kind": "book",
        "anew": True,
        "ids": {},
        "link": f"https://openlibrary.org{item.get('key') or ''}",
    }
