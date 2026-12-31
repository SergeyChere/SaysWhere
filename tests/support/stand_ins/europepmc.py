# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Europe PMC and PubMed Central: papers, who cites a title, how many a journal has in a year, and the texts of
papers."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from . import Services


def search(at: Services, query: dict) -> dict:
    asked = query["query"]
    if title := re.match(r'REF:"([^"]+)"', asked):
        there = at.citing.get(title[1], [])
        return {"hitCount": len(there), "resultList": {"result": there[: int(query["pageSize"])]}}
    if journal := re.fullmatch(r'JOURNAL:"([^"]+)" AND PUB_YEAR:(\d+)', asked):
        there = [one for one in at.medline if one["pubYear"] == journal[2]]
        return {"hitCount": at.printed.get(" ".join(journal.groups()), 0), "resultList": {"result": there}}
    if phrases := re.findall(r'TITLE:"([^"]+)"', asked):
        return {"resultList": {"result": _titled(at, phrases)}}
    return {"resultList": {"result": _numbered(at, asked)}}


def _titled(at: Services, phrases: list[str]) -> list[dict]:
    """The newest first."""
    there = [one for one in at.medline if any(phrase.lower() in one["title"].lower() for phrase in phrases)]
    return sorted(there, key=lambda one: one["pubYear"], reverse=True)[:5]


def _numbered(at: Services, asked: str) -> list[dict]:
    """The work of a DOI or of a number, as a list of one."""
    for n, (doi, work) in enumerate(at.known.items(), 1):
        if f'"{doi}"' in asked or f"PMC{n}11" in asked or asked.startswith(f"EXT_ID:{n}0000 "):
            one = {
                "id": f"{n}0000",
                "pmid": f"{n}0000",
                "doi": doi,
                "title": work["title"][0],
                "authorString": work["author"][0]["family"] + " J.",
                "pubYear": str(work["issued"]["date-parts"][0][0]),
            }
            return [one | ({"pmcid": f"PMC{n}11", "isOpenAccess": "Y"} if doi in at.full else {})]
    return []


def text(at: Services, query: dict, number: str) -> bytes:
    return at.full[list(at.known)[int(number[:-2]) - 1]].encode()


def text_at_pubmed(at: Services, query: dict) -> bytes | None:
    """The same file, and another element around it."""
    if query["db"] != "pmc":
        return None
    file = text(at, query, query["id"]).decode()
    return f"<pmc-articleset>{file.partition('?>')[2] or file}</pmc-articleset>".encode()
