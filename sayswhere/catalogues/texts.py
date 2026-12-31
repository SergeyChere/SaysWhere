# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The text of a work, if it is open."""

from __future__ import annotations

import xml.etree.ElementTree as ElementTree

from ..files import paper_text
from ..references import compare, link_of
from ..text import REF
from .judging import is_other
from .services import Copies, Record, Services, numbers_of, without_tags
from .services.europepmc import record_of

SHORTEST = 400  # characters: less is no text of a paper
IDENTITY = ("title", "author", "people", "year")
RETRACTED = "Retracted Publication"


def file_of(services: Services, number: str) -> tuple[int, bytes, str]:
    """An open paper in JATS, from Europe PMC or from PubMed Central itself; and why there is none, if neither has
    answered."""
    status, body = services.europepmc.text(number)
    trouble = services.europepmc.texts.trouble
    if trouble:  # its search may answer all the same
        status, body = services.pubmed.text(number)
        trouble = services.pubmed.trouble and trouble
    return status, body, trouble


def identify(work: dict, record: Record, entry: str) -> None:
    """What a service says of a work that is known by its number alone, and whether the reference describes another."""
    work.update({key: record[key] for key in IDENTITY}, other=is_other(record, entry))
    work["differs"] = {} if work["other"] else compare(record, entry)


def at_pmc(services: Services, work: dict, entry: str = "") -> dict | None:
    """The full text of a work that PubMed Central holds as open access; None when Europe PMC has none. On the way the
    work learns its other numbers, its title, a retraction that PubMed knows of, and its abstract."""
    ids, europepmc = work["ids"], services.europepmc
    if not (ids.get("pmcid") or ids.get("doi") or ids.get("pmid")):
        return None
    found = europepmc.paper(ids)
    work["unreached"] = work.get("unreached") or europepmc.trouble
    if not found:
        if not europepmc.trouble and not ids.get("doi") and not ids.get("arxiv"):
            work.update(found=False, why="no such number at PubMed")
        return None
    _learn(work, found, entry)
    if not ids.get("pmcid") or found.get("isOpenAccess") != "Y":
        return None
    return _text_of(services, work)


def _learn(work: dict, found: dict, entry: str) -> None:
    ids = work["ids"]
    ids.update({kind: number for kind, number in numbers_of(found).items() if not ids.get(kind)})
    if not work["title"]:
        identify(work, record_of(found), entry)
    if RETRACTED in ((found.get("pubTypeList") or {}).get("pubType") or []) and not work["retracted"]:
        work["notices"].append({"type": "retraction", "label": "Retracted publication", "date": "", "url": ""})
        work["retracted"] = True
    work["link"] = work["link"] or link_of(ids)
    work["abstract"] = work["abstract"] or without_tags(str(found.get("abstractText") or ""))


def _text_of(services: Services, work: dict) -> dict | None:
    number = work["ids"]["pmcid"]
    status, body, trouble = file_of(services, number)
    work["unreached"] = work.get("unreached") or trouble
    try:
        title, text = paper_text(body) if status == 200 and body else ("", "")
    except ElementTree.ParseError:
        return None
    if len(text) <= SHORTEST:
        return None
    return {
        "title": title or work["title"],
        "text": text,
        "where": services.pubmed.name,
        "part": "full text",
        "marked": REF in text,
        "url": f"https://pmc.ncbi.nlm.nih.gov/articles/{number}/",
    }


def open_copies(services: Services, work: dict) -> Copies:
    """Where open copies of a work are, as far as OpenAlex knows."""
    ids, openalex = work["ids"], services.openalex
    nothing: Copies = {"access": "unknown", "pages": [], "pdf": ""}
    if not (ids.get("doi") or ids.get("arxiv") or work.get("openalex")):
        return nothing
    found = openalex.copies(ids, work.get("openalex") or "")
    if openalex.key:  # without one it hardly ever answers
        work["unreached"] = work.get("unreached") or openalex.trouble
    if found:
        work["abstract"] = work["abstract"] or found["abstract"]
        return found
    # OpenAlex did not answer, but Crossref names an open licence
    return {**nothing, "access": "open", "pages": [link_of({"doi": ids["doi"]})]} if work["open"] else nothing
