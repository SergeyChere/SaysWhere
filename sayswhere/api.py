# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 SergeyChere
"""What other programs may call: whether cited works exist, and where a text says something. These names, and what they
give, stay as they are from version to version. Everything else may change.

    from sayswhere import api

    asked = api.References("you@example.org")                       # the e-mail signs the requests, as the services ask
    for told in asked.check(api.entries("paper.docx", data)):       # or a list of your own
        print(told["verdict"], told["reference"], *told["why"])
    for one in asked.missing(api.entries("paper.docx", data)):      # what three of them cite, and the list has not
        print(one["work"]["title"], one["work"]["link"])
    api.Source("boats.pdf", data).places("Boats of glass sink in the first night")
    opened = asked.open("Roe A. Boats of glass. J Ponds 2018;5:1-9.")        # the text of a cited work, if it is open
    if opened["source"]:
        opened["source"].passages(["Boats of glass sink", "A glass hull does not last the night"])
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import TypedDict

from . import files, home, manuscript, references
from .catalogues import Works
from .references import (
    Neighbour,
    doubted,
    identifiers,
    is_same_title,
    isbn_in,
    link_of,
    nowhere,
    offered,
    unanswered,
    unfound,
    with_neighbours,
)
from .sources import CUT, PLACES, Reader, from_file, is_it, page_of, places, places_by_ways, places_of_all, unread
from .text import GAP, short

AT_ONCE = 8  # references; each service is asked at its own pace all the same
VERDICTS = CONFIRMED, DIFFERS, WRONG, NOT_FOUND, NOT_ANSWERED, NOT_ASKED = (
    "confirmed",  # there is such a work, and the reference has it right
    "differs",  # there is, and the reference has it a little otherwise
    "wrong",  # something speaks against it: another work, other authors, a retraction, or nobody has it who should
    "not found",  # nobody has it, which proves nothing: many books, reports and pages of the web are nowhere
    "not answered",  # a service did not answer: ask again later
    "not asked",  # it does not look like a reference
)
NO_REFERENCE = "It does not look like a reference, so nobody was asked for it"
AN_ADDRESS = "No service has it. It gives a web address, which was not opened"
CALLED = 80  # letters of a reference by which another one names it
FIRST = 40  # sentences of a file in which it says what it is
IMPRINT = 200  # of a book, in which its ISBN stands
PAPER = 600  # that a paper has at most: the ISBN in one is that of the book in which it was printed
STAMP = re.compile(r"\barXiv:\S+v\d+\s+\[[^\]]+\]\s+\d+ \w+ \d{4}")  # which arXiv puts into the margin of a paper


class Work(TypedDict):
    """A work as the services have it."""

    title: str
    people: list[str]  # "Family, First" or "First Family"
    year: int | None
    ids: dict[str, str]  # "doi", "arxiv", "pmid", "pmcid"
    link: str


class Told(TypedDict):
    """What is told of a reference."""

    reference: str
    verdict: str  # one of VERDICTS
    why: list[str]  # in words, for a person
    work: Work | None
    meant: list[dict[str, str]]  # works that may be meant instead: what "says" which, and the number to "take" it by
    nowhere: bool  # of a "wrong" one, whether no more speaks against it than that nobody has it: that is no proof


class Missed(TypedDict):
    """A work that several of the works on a list cite, and the list has not."""

    work: Work
    by: list[str]  # the references that cite it


class Place(TypedDict):
    """A sentence of a source."""

    text: str
    page: int | None  # of the file, from 1
    printed: str  # the number that is printed on it, "" if there is none


class Passage(Place):
    """A place with what stands around it."""

    at: int  # its number among the sentences of the source, for `read`
    before: str
    after: str


class Opened(TypedDict):
    """A cited work, and what could be read of it."""

    told: Told
    source: Source | None  # its text
    part: str  # "full text", "abstract" or "web page"; "" if nothing could be read
    link: str  # where it was read, or where a person may open it
    why: str  # why there is no text, or no more of it, in words for a person


class References:
    """Looks references up at the services that know papers. They get the words of each and the e-mail, and nothing
    else."""

    def __init__(self, email: str, openalex_key: str = "", works: Works | None = None, reader: Reader | None = None):
        self._finder = (reader or Reader(email, openalex_key, works)).finder
        self._known: dict[tuple[str, bool], tuple[dict, dict]] = {}

    def check(self, references: Iterable[str]) -> list[Told]:
        """What is told of each, in their order. Those of one list are held against each other as well: one may have the
        authors of the next."""
        listed = [*references]
        found = self._look_all_up(listed)
        called = [f"\u201c{short(one, CALLED)}\u201d" for one in listed]
        others = [Neighbour(*one, work.get("cites_words") or []) for *one, (_, work) in zip(called, listed, found)]
        items = [with_neighbours(item, one, others) for one, (item, _) in zip(listed, found)]
        known = [*zip(called, items, listed)]
        return [_told(*known[n][1:], work, known[:n] + known[n + 1 :]) for n, (_, work) in enumerate(found)]

    def find(self, title: str) -> Told:
        """The work with a title. If the title is misspelt, the works that may be meant; if the work is called a little
        otherwise, that is told."""
        item, work = self._look_up(title, titled=True)
        told = _told(item, title, work, [])
        if told["verdict"] == CONFIRMED and not is_same_title(work["title"], title):
            return {**told, "verdict": DIFFERS, "why": [f"It is called \u201c{work['title']}\u201d"]}
        return told

    def book(self, isbn: str) -> Told:
        """The book with an ISBN."""
        item, work = self._finder.book(isbn)
        return _told(item, f"ISBN {isbn}", work, [])

    def open(self, reference: str) -> Opened:
        """A cited work and its text, if there is an open copy: the full one, or else the abstract. Where nobody has the
        work and the reference gives a web address, the page there is read, and whoever keeps it sees that somebody
        reads it. It may take half a minute."""
        item, work = self._look_up(reference)
        told, address = _told(item, reference, work, []), ""
        if item.get("outcome") == "address":
            address, item = item["link"], {key: one for key, one in item.items() if key != "outcome"}
        if "outcome" in item:
            return {"told": told, "source": None, "part": "", "link": "", "why": " ".join(told["why"])}
        read = self._finder.read(reference, item, work, address)
        return {
            "told": told,
            "source": Source.of(read) if read.get("sentences") else None,
            "part": read.get("part", ""),
            "link": read.get("url") or read.get("pdf") or read.get("link") or "",
            "why": unread(read),
        }

    def missing(self, references: Iterable[str]) -> list[Missed]:
        """The works that at least three of the works on a list cite, and the list has not: up to ten, those first that
        most of them cite. Crossref has the lists of references by which that is told; nobody made these works up."""
        listed = [*dict.fromkeys(references)]
        works = {one: work for one, (_, work) in zip(listed, self._look_all_up(listed))}
        lists = {one: work["cites"] for one, work in works.items() if work.get("cites")}
        own = {(work.get("ids") or {}).get("doi", "") for work in works.values()}
        found = self._finder.works.missing.of(lists, own, listed)
        return [{"work": _work({**one["work"], "link": link_of(one["work"]["ids"])}), "by": one["by"]} for one in found]

    def _look_all_up(self, references: list[str]) -> list[tuple[dict, dict]]:
        with ThreadPoolExecutor(AT_ONCE) as pool:
            return [*pool.map(self._look_up, references)]

    def _look_up(self, reference: str, titled: bool = False) -> tuple[dict, dict]:
        """A reference is asked for once, unless a service did not answer."""
        if known := self._known.get((reference, titled)):
            return known
        source = {"text": reference, "ids": identifiers(reference), "listed": True, "titled": titled}
        item, work, _ = self._finder.identify(source)
        if not unanswered(item):
            self._known[reference, titled] = item, work
        return item, work


def _told(item: dict, reference: str, work: dict, others: list[tuple[str, dict, str]]) -> Told:
    wrong, small = doubted(item, reference, others)
    is_there = bool(work.get("title")) and "outcome" not in item
    verdict, why = _verdict(item, reference, is_there, wrong, small)
    return {
        "reference": reference,
        "verdict": verdict,
        "why": why,
        "work": _work(work) if is_there else None,
        "meant": [{"says": one["says"], "take": one["take"]} for one in offered(item)],
        "nowhere": len(wrong) == 1 and nowhere(item, reference),
    }


def _verdict(item: dict, reference: str, is_there: bool, wrong: list[str], small: list[str]) -> tuple[str, list[str]]:
    if wrong:
        return WRONG, wrong
    if is_there:
        return (DIFFERS, small) if small else (CONFIRMED, [])
    if item.get("outcome") == "not-asked":
        return NOT_ASKED, [NO_REFERENCE]
    if silent := unanswered(item):
        return NOT_ANSWERED, [silent]
    gives_address = item.get("outcome") == "address"
    return NOT_FOUND, [*filter(None, [unfound(item, reference) or gives_address and AN_ADDRESS]), *small]


def _work(work: dict) -> Work:
    people = [one.strip(", ") for one in work.get("people", ())]
    said = {"title": work["title"], "people": people, "year": work.get("year")}
    return {**said, "ids": dict(work["ids"]), "link": work.get("link") or ""}


def numbers(words: str) -> dict[str, str]:
    """The numbers of a work that stand in some words: "doi", "arxiv", "pmid", "pmcid"."""
    return identifiers(words)


def is_paper(reference: str) -> bool:
    """Whether a reference looks like that of a paper, in a journal, at a conference or in an archive of preprints. The
    services have most papers, and few of the books, the reports and the pages of the web."""
    return references.is_paper(reference)


def entries(name: str, data: bytes) -> list[str]:
    """The entries of the list of references in a PDF, a DOCX or a text."""
    return [one["text"] for one in manuscript.parse(files.read(name, data))["sources"] if one["listed"]]


class Source:
    """A paper or a book as a file of the person's own. It is read on this computer, and nothing of it goes out."""

    def __init__(self, name: str, data: bytes):
        self._read = from_file(name, data)
        front = files.front(data)
        self._read["ids"] = numbers(" ".join([*STAMP.findall(front), front, self._first(FIRST)]))
        self._read["says"] = files.about(data)[0] if files.is_book(data) else ""
        if self._read["says"] or len(self._read["sentences"]) > PAPER:
            self._read["isbn"] = isbn_in(f"{front} {self._first(IMPRINT)}")

    @classmethod
    def kept(cls, said: dict) -> Source | None:
        """What `to_keep` gave, so that a book is read once. None if this SaysWhere would read it otherwise: then it has
        to be read anew."""
        if said.get("cut") != CUT:
            return None
        source = cls.__new__(cls)
        source._read = said
        return source

    @classmethod
    def of(cls, read: dict) -> Source:
        """What `References.open` has read."""
        source = cls.__new__(cls)
        source._read = {"ids": {}, **read}
        return source

    def to_keep(self) -> dict:
        """What was read, for a file of JSON."""
        return self._read

    @property
    def numbers(self) -> dict[str, str]:
        """The DOI and the like at its beginning. They may be those of a work that it cites: `shows` tells."""
        return self._read["ids"]

    @property
    def isbn(self) -> str:
        """The ISBN of a book, which has it on one of its first pages; "" of a paper, or where none is found."""
        return self._read.get("isbn", "")

    @property
    def says(self) -> str:
        """What an EPUB says of itself, in the form of a reference; "" for other files."""
        return self._read.get("says", "")

    @property
    def begins(self) -> str:
        """Its first words: the title, as a rule, and the authors."""
        return short(self._first(3))

    def _first(self, count: int) -> str:
        return self._said(0, count)

    def shows(self, title: str) -> bool:
        """Whether its beginning has the words of a title, or what an EPUB says of itself; True where that cannot be
        said."""
        return is_it({"sentences": [{"text": self.says}, *self._read["sentences"][:FIRST]]}, title)

    def places(self, phrase: str, count: int = PLACES) -> list[Place]:
        """The sentences that are closest to a phrase by their words, the closest first."""
        return [self._place(one) for one in places(phrase, self._read["sentences"], count)]

    def passages(self, ways: Iterable[str], count: int = PLACES, around: int = 1) -> list[Passage]:
        """The places that are closest to a thought, which may be said in several ways, each with so many sentences
        before and after it."""
        found = places_by_ways(ways, self._read["sentences"], count)
        return [
            {
                **self._place(one),
                "at": one["n"],
                "before": self._said(one["n"] - around, one["n"]),
                "after": self._said(one["n"] + 1, one["n"] + 1 + around),
            }
            for one in found
        ]

    def read(self, at: int = 0, count: int = 40) -> list[Place]:
        """So many sentences from the one with the number `at` on, as they stand; none behind the last one."""
        return [self._place(one) for one in self._read["sentences"][max(at, 0) : max(at, 0) + count]]

    @property
    def size(self) -> int:
        """How many sentences it has."""
        return len(self._read["sentences"])

    def _said(self, first: int, end: int) -> str:
        return " ".join(one["text"].replace(GAP, "") for one in self._read["sentences"][max(first, 0) : max(end, 0)])

    def _place(self, sentence: dict) -> Place:
        page, printed = page_of(self._read, sentence)
        return {
            "text": sentence["text"].replace(GAP, ""),
            "page": None if page is None else page + 1,
            "printed": printed,
        }


def settings() -> dict[str, str]:
    """What the person has given to SaysWhere on this computer: "email" and "openalex_key", "" where there is none."""
    return home.settings()


def folder() -> Path:
    """The person's own folder of SaysWhere. Another program keeps its things there under its own name."""
    return home.folder()


def nearest(phrase: str, sources: Mapping[str, Source], count: int = PLACES) -> list[tuple[str, Place]]:
    """The sentences of several sources that are closest to a phrase, each with the name of its source."""
    said = {name: one.to_keep()["sentences"] for name, one in sources.items()}
    return [(name, sources[name]._place(one)) for name, one in places_of_all(phrase, said, count)]
