# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 SergeyChere
"""OpenAlex: works of all kinds, gathered from pages; where open copies of them are, and the texts that it keeps."""

from __future__ import annotations

import time
import xml.etree.ElementTree as ElementTree
import zlib
from typing import TypedDict
from urllib.parse import quote, urlencode

from ...files import paper_text
from ...references import identifiers
from ...text import REF
from ..questions import WORD, Question
from .addresses import Manners
from .catalogue import Record
from .service import MAX_ANSWER, Client, Service
from .titles import in_words

FEW, WORDS, PAGES = 5, 25, 3  # works in an answer, words of a title that are asked for, pages that are told
ALLOWANCE = 3600  # seconds until it is asked again for a text, once the free ones of a day are used up
FIELDS = "open_access,best_oa_location,locations,abstract_inverted_index"
WITH_TEXTS = f"{FIELDS},id,has_content"
KINDS = {"book": "book", "preprint": "preprint"}


class Copies(TypedDict, total=False):
    """Where open copies of a work are."""

    access: str  # "open", "closed" or "unknown"
    pages: list[str]  # addresses to read
    pdf: str  # an address that is only shown
    kept: str  # the number under which OpenAlex keeps the text of a PDF
    free: bool  # whether the licence of that lets anybody read it with a program
    abstract: str


class OpenAlex(Client):
    name = "OpenAlex"

    def __init__(self, address: str, texts: str, key: str, manners: Manners):
        self.service, self.texts = Service(self.name, manners, at_once=3), Service(self.name, manners, at_once=3)
        self.services = self.service, self.texts
        self.address, self.at_texts, self.key = address, texts, key
        self.mail = manners.mail
        self.spent = 0.0  # until when the free allowance of texts is taken to be used up

    def can_be_asked(self, question: Question) -> bool:
        return bool(self.key) and question.has_title  # without a key it hardly ever answers

    def candidates(self, question: Question) -> list[Record]:
        params = {
            "search.title": " ".join(WORD.findall(question.title.lower())[:WORDS]),
            "per_page": str(FEW),
            "select": "id,doi,ids,type,title,authorships,publication_year,primary_location,cited_by_count",
            "api_key": self.key,
        }
        _, data = self.service.json(f"{self.address}/works?{urlencode(params)}", "results")
        return [one for item in data.get("results") or [] if (one := record_of(item))["title"]]

    def copies(self, ids: dict, number: str = "") -> Copies | None:
        """Where open copies of a work are, by its DOI, its number at arXiv or the `number` that OpenAlex gave it; None
        if it has none of them, or OpenAlex does not know."""
        doi = ids.get("doi") or (f"10.48550/arxiv.{ids['arxiv']}" if ids.get("arxiv") else "")
        name = f"https://doi.org/{quote(doi, safe='/')}" if doi else number
        data = self._work(name) if name else {}
        return copies_of(data) if isinstance(data.get("open_access"), dict) else None

    def _work(self, name: str) -> dict:
        signed = {"api_key": self.key} if self.key else {"mailto": self.mail} if self.mail else {}
        data: dict = {}
        for fields in (WITH_TEXTS, FIELDS) if self.key else (FIELDS,):
            address = f"{self.address}/works/{name}?{urlencode({'select': fields, **signed})}"
            status, data = self.service.json(address, "open_access")
            if status != 400:  # a field that it does not know spoils the whole request
                break
        return data

    def kept_text(self, number: str) -> dict:
        """The text of a paper as OpenAlex keeps it, read by GROBID out of an open PDF: with the person's key a hundred
        of them a day cost nothing. "outcome" is "read", "allowance" when that is used up, or "" for no text."""
        if time.monotonic() < self.spent:
            return {"outcome": "allowance"}
        address = f"{self.at_texts}/works/{number}.grobid-xml?{urlencode({'api_key': self.key})}"
        status, body = self.texts.get(address, "application/xml", none=(404, 429))
        if status == 429:
            self.spent = time.monotonic() + ALLOWANCE
            return {"outcome": "allowance"}
        title, text = _unpacked(body) if status == 200 and body else ("", "")
        return {"outcome": "read", "title": title, "text": text, "marked": REF in text} if text else {"outcome": ""}


def _unpacked(body: bytes) -> tuple[str, str]:
    try:
        return paper_text(zlib.decompressobj(31).decompress(body, MAX_ANSWER) if body[:2] == b"\x1f\x8b" else body)
    except (ElementTree.ParseError, zlib.error):
        return "", ""


def copies_of(data: dict) -> Copies:
    places = [one for one in [data.get("best_oa_location"), *(data.get("locations") or [])] if one]
    places = [one for one in places if one.get("is_oa", True)]
    pages = dict.fromkeys(filter(_is_page, (one.get("landing_page_url") or "" for one in places)))
    words = sorted((at, word) for word, ats in (data.get("abstract_inverted_index") or {}).items() for at in ats)
    keeps = (data.get("has_content") or {}).get("grobid_xml")
    return {
        "access": "open" if data["open_access"].get("is_oa") else "closed",
        "pages": [*pages][:PAGES],
        "pdf": next((one["pdf_url"] for one in places if one.get("pdf_url")), ""),
        "kept": str(data.get("id") or "").rsplit("/", 1)[-1] if keeps else "",
        "free": any(str(one.get("license") or "").startswith(("cc", "public-domain")) for one in places),
        "abstract": " ".join(word for _, word in words),
    }


def _is_page(address: str) -> bool:
    return bool(address) and not address.lower().split("?")[0].endswith(".pdf")


def record_of(item: dict) -> Record:
    authors = [one.get("author") or {} for one in item.get("authorships") or []]
    people = [" ".join(str(one.get("display_name") or "").split()) for one in authors]
    page = str((item.get("primary_location") or {}).get("landing_page_url") or "")
    ids = {**identifiers(page), **identifiers(str((item.get("ids") or {}).get("pmid") or ""))}
    if not item.get("doi"):
        ids.pop("doi", None)
    return {
        "title": in_words(str(item.get("title") or "")),
        "author": people[0].split()[-1] if people and people[0] else "",
        "people": people,
        "year": item.get("publication_year"),
        "kind": KINDS.get(str(item.get("type") or ""), ""),
        "ids": {**ids, **identifiers(str(item.get("doi") or ""))},
        "openalex": str(item.get("id") or "").rsplit("/", 1)[-1],
        "link": page,
        "citations": int(item.get("cited_by_count") or 0),
    }
