# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Where to look further for a work that nobody has."""

from __future__ import annotations

import re
import xml.etree.ElementTree as ElementTree

from ..files import listed
from ..references import compare, heavy, link_of, people_in, signers, title_at, year_in
from ..text import whole
from .questions import Question
from .services import Services
from .services.europepmc import record_of
from .texts import file_of

FIRST_AUTHORS = 3
READ = 2  # papers whose lists of references are read
SAID = 300  # characters of the reference there


def who_cites(services: Services, question: Question) -> dict:
    """The papers that cite a work which nobody has, as far as Europe PMC can search their lists of references: how
    many give its title, the oldest of them, and what the reference has otherwise than that one. They prove nothing,
    for a mistake is copied with a reference; but a paper that was printed before there were language models has it
    from somewhere."""
    count, papers = services.europepmc.citing(question.title)
    if not papers:
        return {}
    first = record_of(papers[0])
    out = {
        "at": services.europepmc.name,
        "papers": count,
        "since": str(papers[0].get("firstPublicationDate") or ""),
        "title": first["title"].rstrip("."),
        "people": first["people"][:FIRST_AUTHORS],
        "more": max(0, len(first["people"]) - FIRST_AUTHORS),
        "link": link_of(first["ids"]),
    }
    if len(signers(question.entry, question.title)) < 2:  # nobody to compare
        return out
    numbers = [paper["pmcid"] for paper in papers if paper.get("pmcid")][:READ]
    return {**out, **next(filter(None, (_as_cited(services, number, question) for number in numbers)), {})}


def _as_cited(services: Services, number: str, question: Question) -> dict:
    """How an open paper cites the work, and what the reference has otherwise; {} if it does not."""
    for entry in _entries_of(services, number):
        record = as_work(entry)
        if whole(question.title, record["title"]):
            told = {} if record["cut"] else compare(record, question.entry)
            other = {"differs": told, "signed": record["people"]} if heavy(told) else {}
            return {"said": record["said"][:SAID], **other}
    return {}


def _entries_of(services: Services, number: str) -> list[dict]:
    try:
        return listed(body) if (body := file_of(services, number)[1]) else []
    except ElementTree.ParseError:
        return []


def as_work(record: dict) -> dict:
    """An entry of another paper's list as a record of the work, with what is not marked there read out of its words;
    "cut": whether it names only the first of the authors."""
    said, at = record["said"], title_at(record["said"])
    people, more = people_in(said[: at[0]]) if at else ([], False)
    return {
        **record,
        "title": record["title"] or (said[slice(*at)] if at else ""),
        "people": record["people"] or [one.said for one in people],
        "year": record["year"] or year_in(said) or None,
        "cut": more or bool(re.search(r"\bet al\b", said)),
    }
