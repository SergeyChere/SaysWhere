# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Open Library: books."""

from __future__ import annotations

import re
from urllib.parse import urlencode

from ...references import isbn_in, signer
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
        found = self._search(question.title, "" if question.titled else signer(question.entry, question.title))
        numbered = self.book(isbn) if (isbn := isbn_in(question.entry)) else None
        return [numbered, *found] if numbered else found

    def by_anybody(self, question: Question) -> list[Record]:
        """Books with such a title, whoever wrote them."""
        return self._search(question.title, "", MANY)

    def book(self, isbn: str) -> Record | None:
        """The one edition that has an ISBN."""
        query = urlencode({"bibkeys": f"ISBN:{isbn}", "jscmd": "data", "format": "json"})
        _, data = self.service.json(f"{self.address}/api/books?{query}")
        return record_of_edition(next(iter(data.values()))) if data else None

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
    link = f"https://openlibrary.org{item.get('key') or ''}"
    return _book(str(item.get("title") or ""), item.get("author_name") or [], item.get("first_publish_year"), link)


def record_of_edition(item: dict) -> Record:
    title = ": ".join(filter(None, (item.get("title"), item.get("subtitle"))))
    year = re.search(r"\b\d{4}\b", str(item.get("publish_date") or ""))
    people = [one.get("name") or "" for one in item.get("authors") or []]
    return _book(title, people, int(year[0]) if year else None, str(item.get("url") or ""))


def _book(title: str, people: list[str], year: int | None, link: str) -> Record:
    return {
        "title": PRINT.sub("", title),
        "author": people[0].split()[-1] if people and people[0] else "",
        "people": people,
        "year": year,
        "kind": "book",
        "anew": True,
        "ids": {},
        "link": link,
    }
