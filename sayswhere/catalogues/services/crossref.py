# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 SergeyChere
"""Crossref: most papers that have a DOI, what their publishers say of them, and the journals."""

from __future__ import annotations

import html
import re
from typing import NamedTuple
from urllib.parse import quote, urlencode

from ...references import place_in, signers, title_at
from ...text import plainly, short
from ..questions import WORD, Question, sent, words
from .addresses import Manners
from .catalogue import Record
from .service import Client, Service
from .titles import PART, PRINT, in_one_script, in_words, with_lost_letters

SELECT = (
    "DOI,type,title,subtitle,author,issued,container-title,short-container-title,volume,page,article-number,"
    "is-referenced-by-count"
)
# what Crossref has beside a paper, often with the same title and the same people
NO_PAPER = {"peer-review", "component", "grant", "journal-issue"}
PRINTS = "type:journal-article,type:proceedings-article,type:book-chapter"  # what a journal prints, or a series
BOOKS = "type:book,type:monograph,type:edited-book,type:reference-book"
# "Invited Paper: ", as Crossref has the titles of a conference
INVITED = re.compile(r"^\W*invited (?:paper|talk)\W+(?=\w)", re.I)
AT_ONCE = 1000  # papers in one answer
ENOUGH = 10  # papers of a journal and a year: so many say that it has all of them
FEW, MANY, MOST = 5, 20, 50  # works in an answer: to a search, to a looser one, to the loosest
AUTHORS = 6  # whose names are searched for
SAID = 250  # characters of a reference on the list of a work
BEHIND_TITLE = 150  # characters of a reference that say where the work stands
LINKED = re.compile(r"\b(?:doi|https?|PMID|arXiv)\b", re.I)


class Journal(NamedTuple):
    """How many papers a journal has printed in a year, as Crossref counts them."""

    name: str
    issns: list[str]
    papers: int
    is_whole: bool  # whether it should have all of them


class Crossref(Client):
    name = "Crossref"

    def __init__(self, address: str, manners: Manners):
        # it lets one who names an e-mail ask for ten works a second and three searches, three at once
        self.works = Service(self.name, manners, at_once=3)
        self.searches = Service(self.name, manners, pauses=3)
        self.services = self.searches, self.works
        self.address, self.signed = address, {"mailto": manners.mail} if manners.mail else {}

    def can_be_asked(self, question: Question) -> bool:
        return len(words(question.entry)) > 1

    def candidates(self, question: Question) -> list[Record]:
        """More of them for a title and no more: many works may have it."""
        return self._search({"query.bibliographic": sent(question.entry)}, MANY if question.titled else FEW)

    def registered(self, doi: str) -> tuple[int, dict]:
        """The status, and what is registered under a DOI, in the form of Crossref; {} for nothing."""
        query = f"?{urlencode(self.signed)}" if self.signed else ""
        status, data = self.works.json(f"{self.address}/works/{quote(doi, safe='/')}{query}", "message")
        found = data.get("message")
        return status, found if isinstance(found, dict) else {}

    def record(self, doi: str) -> Record | None:
        found = self.registered(doi)[1]
        return record_of(found) if found else None

    def book(self, isbn: str) -> Record | None:
        """The book with an ISBN, which each of its chapters has as well."""
        return next(iter(self._search({"filter": f"isbn:{isbn},{BOOKS}"}, 1)), None)

    def of_its_year(self, question: Question) -> list[Record]:
        """The works that are most like a reference, of its year and of those beside it."""
        asked = " ".join([question.title, *question.people])
        return self._search({"query.bibliographic": asked, "filter": _around(question.year)}, MOST)

    def of_these_people(self, question: Question) -> list[Record]:
        """What the people whom a reference names have published in its year, or in those beside it: by their whole
        names."""
        people = signers(question.entry, question.title)[:AUTHORS]
        asked = " ".join(word for one in people for word in one.words)
        return self._search({"query.author": asked, "filter": _around(question.year)}, MANY)

    def of_its_place(self, question: Question) -> list[Record]:
        """What may stand in the place that a reference gives, whatever its title: asked for by the journal, the volume
        and the page alone, with the names of the people. A reference that has no title is that already: what is like
        it, and more of it than before."""
        entry = question.entry
        if not question.title:
            return self._search({"query.bibliographic": sent(entry)}, MANY)
        if place_in(entry)[1] < 2:
            return []
        behind = LINKED.split(entry[title_at(entry)[1] :], maxsplit=1)[0].strip(" .,;")
        return self._search({"query.bibliographic": " ".join([*question.people, behind[:BEHIND_TITLE]])}, MANY)

    def journal(self, name: str, year: int) -> Journal | None:
        """A journal that a reference names: the one with that very name which has all the papers of the year, or the
        last one with it."""
        query = " ".join(word for word in name.replace("&", " ").split() if word.lower() not in ("the", "and"))
        address = f"{self.address}/journals?{urlencode({'query': query, 'rows': '20', **self.signed})}"
        _, data = self.works.json(address, "message")
        known = None
        for one in _items(data):
            if telling_words(str(one.get("title") or "")) != telling_words(name):
                continue
            known = _counted(one, year)
            if known.is_whole:
                break
        return known

    def printed(self, journal: Journal, year: int, like: str, most: int) -> tuple[list[Record], int]:
        """The papers of a journal and a year, and how many there are: with some journals the number that it counts is
        one of figures. Where they are too many for one answer, the `most` that are `like` a reference. A journal has a
        number for what is printed and one for what is not, and its papers may know but one of them."""
        for issn in journal.issns:
            papers, count = self._of_journal(issn, year, AT_ONCE if journal.papers <= AT_ONCE else 0)
            if count and journal.papers > AT_ONCE:
                papers = self._likest(issn, year, count, like, most)
            if count or self.works.trouble:
                return papers, count or journal.papers
        return [], journal.papers

    def _likest(self, issn: str, year: int, count: int, like: str, most: int) -> list[Record]:
        if count <= AT_ONCE:
            return self._of_journal(issn, year, AT_ONCE)[0]
        return self._of_journal(issn, year, most, like)[0] if like else []

    def _of_journal(self, issn: str, year: int, rows: int, like: str = "") -> tuple[list[Record], int]:
        query = {
            **({"query.bibliographic": like} if like else {}),
            "filter": f"from-pub-date:{year},until-pub-date:{year},{PRINTS}",
            "select": SELECT,
            "rows": str(rows),
            **self.signed,
        }
        _, data = self.works.json(f"{self.address}/journals/{issn}/works?{urlencode(query)}", "message")
        count = int((data.get("message") or {}).get("total-results") or 0)
        return [record_of(item) for item in _items(data)], count

    def _search(self, query: dict, rows: int) -> list[Record]:
        query = {**query, "rows": str(rows), "select": SELECT, **self.signed}
        _, data = self.searches.json(f"{self.address}/works?{urlencode(query)}", "message")
        return [record_of(item) for item in _items(data) if item.get("DOI") and item.get("type") not in NO_PAPER]


def _items(data: dict) -> list[dict]:
    return (data.get("message") or {}).get("items") or []


def _around(year: int) -> str:
    return f"from-pub-date:{year - 1},until-pub-date:{year + 1}"


def _counted(journal: dict, year: int) -> Journal:
    counts = dict((journal.get("breakdowns") or {}).get("dois-by-issued-year") or [])
    here, beside = counts.get(year, 0), [counts[near] for near in (year - 1, year + 1) if counts.get(near)]
    # a year with half the papers of the next one was registered in part
    whole = here >= max(ENOUGH, min(beside, default=0) / 2)
    return Journal(" ".join(html.unescape(journal["title"]).split()), journal.get("ISSN") or [], here, whole)


def telling_words(name: str) -> list[str]:
    """The words of the name of a journal by which two of them are compared."""
    return [word for word in WORD.findall(plainly(html.unescape(name))) if word not in ("the", "and")]


def record_of(item: dict) -> Record:
    people = [_name_of(one) for one in item.get("author") or []]
    first, second = ([one.split(",")[0] for one in people] + ["", ""])[:2]
    names = [*(item.get("container-title") or []), *(item.get("short-container-title") or [])]
    volume, kind = str(item.get("volume") or ""), str(item.get("type") or "")
    pages = str(item.get("page") or item.get("article-number") or "").removeprefix(f"{item.get('volume')}_")
    return {
        "title": _title_of(item, "chapter" in kind),
        "author": first,
        "second": second,
        "people": people,
        "year": (((item.get("issued") or {}).get("date-parts") or [[None]])[0] or [None])[0],
        "journal": html.unescape(" | ".join(names)),
        "volume": volume,
        "page": re.split(r"[-\u2013,]", pages)[0].strip(),
        "pages": pages,
        "ids": {"doi": str(item.get("DOI") or "").lower()},
        "kind": _kind_of(kind, names),
        "anew": "book" in kind or kind == "monograph",
        "citations": int(item.get("is-referenced-by-count") or 0),
    }


def cited_by(item: dict) -> tuple[list[str], list[str]]:
    """The list of references of a work, as its publisher gave it to Crossref: the DOIs, which four in five have, and
    the others in their words."""
    listed = item.get("reference") or []
    dois = (str(one.get("DOI") or "").lower() for one in listed)
    words = (_said_of(one) for one in listed if not one.get("DOI"))
    return [*dict.fromkeys(filter(None, dois))], [*dict.fromkeys(filter(None, words))]


def _said_of(reference: dict) -> str:
    named = (reference.get(name) for name in ("author", "year", "article-title", "volume-title", "journal-title"))
    said = in_words(str(reference.get("unstructured") or ". ".join(map(str, filter(None, named)))))
    return short(re.sub(r"\s+(?=[.,;:)])", "", said), SAID)  # "<i>Ponds</i>." leaves a space behind


def _name_of(author: dict) -> str:
    family, given = author.get("family"), author.get("given") or ""
    said = f"{family}, {given}".strip() if family else author.get("name") or ""
    return with_lost_letters(in_one_script(html.unescape(said)))


def _title_of(item: dict, of_chapter: bool) -> str:
    title, more = (PRINT.sub("", in_words(" ".join(item.get(name) or []))) for name in ("title", "subtitle"))
    if words(more) - words(title):  # "BLEU", "a method for ..."
        title += f": {more}"
    return INVITED.sub("", PART.sub("", title) if of_chapter else title)


def _kind_of(kind: str, journals: list[str]) -> str:
    if kind == "monograph" or "book" in kind and "chapter" not in kind:
        return "book"
    if kind == "posted-content" or "SSRN Electronic Journal" in journals:
        return "preprint"
    return "article" if kind == "journal-article" else ""
