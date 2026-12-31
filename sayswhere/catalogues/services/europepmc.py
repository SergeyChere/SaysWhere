# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Europe PMC: papers of medicine and biology, their open texts, and who cites whom."""

from __future__ import annotations

import re
from urllib.parse import urlencode

from ..questions import WORD, Question, phrases
from .addresses import Manners
from .catalogue import Record
from .service import Client, Service
from .titles import in_words

FEW, AT_ONCE = 5, 1000  # papers in one answer
ENOUGH = 20  # papers of a journal and a year: so many say that it has all of them
PHRASE = 5  # words of a title by which who cites it is found: "Machine learning and law" is a part of many a title
NUMBERS = "doi", "pmid", "pmcid"


class EuropePmc(Client):
    name = "Europe PMC"

    def __init__(self, address: str, manners: Manners):
        self.service, self.texts = Service(self.name, manners, at_once=3), Service(self.name, manners, at_once=3)
        self.services = self.service, self.texts
        self.address, self.signed = address, {"email": manners.mail} if manners.mail else {}

    def can_be_asked(self, question: Question) -> bool:
        return question.has_title

    def candidates(self, question: Question) -> list[Record]:
        """It puts the newest first, not the likest, so the halves of a title are asked for only where the whole one is
        nowhere."""
        said, *halves = phrases(question.title)
        for some in filter(None, ([said], halves)):
            if found := self._papers(self._search(" OR ".join(f'TITLE:"{one}"' for one in some), FEW)):
                return [record_of(item) for item in found]
        return []

    def paper(self, ids: dict) -> dict | None:
        """All that it has of a paper, by one of its numbers, in its own form; None if there is none."""
        query = _by_number(ids)
        return next(iter(self._papers(self._search(query, 1, "core"))), None) if query else None

    def text(self, number: str) -> tuple[int, bytes]:
        """The file of an open paper, in JATS."""
        return self.texts.get(f"{self.address}/{number}/fullTextXML", accept="application/xml")

    def journal(self, name: str, year: int) -> tuple[int, list[Record]]:
        """How many papers a journal has printed in a year, and the papers, if one answer holds them."""
        journal = " ".join(WORD.findall(name))
        data = self._search(f'JOURNAL:"{journal}" AND PUB_YEAR:{year}', AT_ONCE)
        count = int(data.get("hitCount") or 0)
        return count, [record_of(item) for item in self._papers(data)] if count <= AT_ONCE else []

    def citing(self, title: str) -> tuple[int, list[dict]]:
        """How many papers have a title in their lists of references, and the oldest of them, in its own form."""
        said = phrases(title)[0]
        if len(said.split()) < PHRASE:
            return 0, []
        query = f'REF:"{said}" AND FIRST_PDATE:[1800-01-01 TO 2100-12-31]'
        data = self._search(query, FEW, sort="FIRST_PDATE_D asc")
        papers = self._papers(data)
        return int(data.get("hitCount") or len(papers)), papers

    def _search(self, query: str, most: int, kind: str = "lite", **more: str) -> dict:
        params = {"query": query, "resultType": kind, "format": "json", "pageSize": str(most), **more, **self.signed}
        return self.service.json(f"{self.address}/search?{urlencode(params)}", "resultList")[1]

    @staticmethod
    def _papers(data: dict) -> list[dict]:
        return (data.get("resultList") or {}).get("result") or []


def _by_number(ids: dict) -> str:
    if ids.get("pmcid"):
        return f"PMCID:{ids['pmcid']}"
    if ids.get("doi"):
        return f'DOI:"{ids["doi"]}"'
    return f"EXT_ID:{ids['pmid']} AND SRC:MED" if ids.get("pmid") else ""


def numbers_of(item: dict) -> dict[str, str]:
    said = {key: str(item[key]) for key in NUMBERS if item.get(key)}
    return {key: number.lower() if key == "doi" else number for key, number in said.items()}


def record_of(item: dict) -> Record:
    """Of the authors it writes "Smith JA, Roe B."."""
    signed = [one.strip() for one in str(item.get("authorString") or "").rstrip(". ").split(",")]
    people = [re.sub(r"\s+([A-Z]{1,4})$", r", \1", one) for one in signed if one]
    return {
        "title": in_words(str(item.get("title") or "")),
        "author": people[0].split(",")[0] if people else "",
        "people": people,
        "year": int(item["pubYear"]) if str(item.get("pubYear") or "").isdecimal() else None,
        "kind": "preprint" if item.get("source") == "PPR" else "",
        "ids": numbers_of(item),
        "journal": str(item.get("journalTitle") or ""),
        "volume": str(item.get("journalVolume") or ""),
        "pages": str(item.get("pageInfo") or ""),
    }
