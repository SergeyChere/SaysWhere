# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""What other programs may call: whether cited works exist, and where a text says something. These names, and what they
give, stay as they are from version to version. Everything else may change.

    from sayswhere import api

    asked = api.References("you@example.org")                       # the e-mail signs the requests, as the services ask
    for told in asked.check(api.entries("paper.docx", data)):       # or a list of your own
        print(told["verdict"], told["reference"], *told["why"])
    api.Source("boats.pdf", data).places("Boats of glass sink in the first night")
"""

from __future__ import annotations

from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from typing import TypedDict

from . import files, manuscript
from .catalogues import Works
from .references import doubted, identifiers, offered, unanswered, unfound
from .sources import PLACES, Reader, from_file, places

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


class Place(TypedDict):
    """A sentence of a source."""

    text: str
    page: int | None  # of the file, from 1
    printed: str  # the number that is printed on it, "" if there is none


class References:
    """Looks references up at the services that know papers. They get the words of each and the e-mail, and nothing
    else."""

    def __init__(self, email: str, openalex_key: str = "", works: Works | None = None):
        self._finder = Reader(email, openalex_key, works).finder

    def check(self, references: Iterable[str]) -> list[Told]:
        """What is told of each, in their order. Those of one list are held against each other as well: one may have the
        authors of the next."""
        listed = [*references]
        with ThreadPoolExecutor(AT_ONCE) as pool:
            found = [*pool.map(self._look_up, listed)]
        known = [(f"\u201c{one}\u201d", item, one) for one, (item, _) in zip(listed, found)]
        return [_told(*known[n][1:], work, known[:n] + known[n + 1 :]) for n, (_, work) in enumerate(found)]

    def find(self, title: str) -> Told:
        """The work with a title, which may be misspelt."""
        item, work = self._look_up(title, titled=True)
        return _told(item, title, work, [])

    def _look_up(self, reference: str, titled: bool = False) -> tuple[dict, dict]:
        source = {"text": reference, "ids": identifiers(reference), "listed": True, "titled": titled}
        item, work, _ = self._finder.identify(source)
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
    return NOT_FOUND, [unfound(item, reference) or AN_ADDRESS, *small]


def _work(work: dict) -> Work:
    people = [one.strip(", ") for one in work.get("people", ())]
    said = {"title": work["title"], "people": people, "year": work.get("year")}
    return {**said, "ids": dict(work["ids"]), "link": work.get("link") or ""}


def numbers(words: str) -> dict[str, str]:
    """The numbers of a work that stand in some words: "doi", "arxiv", "pmid", "pmcid"."""
    return identifiers(words)


def entries(name: str, data: bytes) -> list[str]:
    """The entries of the list of references in a PDF, a DOCX or a text."""
    return [one["text"] for one in manuscript.parse(files.read(name, data))["sources"] if one["listed"]]


class Source:
    """A paper or a book as a file of the person's own. It is read on this computer, and nothing of it goes out."""

    def __init__(self, name: str, data: bytes):
        self._read = from_file(name, data)

    def places(self, phrase: str, count: int = PLACES) -> list[Place]:
        """The sentences that are closest to a phrase by their words, the closest first."""
        numbers = self._read["numbers"]
        return [_place(one, numbers) for one in places(phrase, self._read["sentences"], count)]


def _place(sentence: dict, numbers: list[str]) -> Place:
    page = sentence.get("page")
    printed = numbers[page] if page is not None and page < len(numbers) else ""
    return {"text": sentence["text"], "page": None if page is None else page + 1, "printed": printed or ""}
