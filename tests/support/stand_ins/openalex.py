# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""OpenAlex: works that Crossref does not have, where an open copy is, and the texts that it keeps."""

from __future__ import annotations

import gzip
from typing import TYPE_CHECKING

from .records import OPENALEX

if TYPE_CHECKING:
    from . import Services


def works(at: Services, query: dict) -> dict:
    asked = query["search.title"].split()
    return {
        "results": [one for one in OPENALEX.values() if all(word in one["title"].lower().split() for word in asked)]
    }


def copies(at: Services, query: dict, doi: str) -> dict | None:
    if doi not in at.known:
        return None
    page = {"10.1000/elsewhere": (at.open_page, None), "10.1000/pdf": (None, at.open_page + ".pdf")}.get(doi)
    place = {"landing_page_url": page[0], "pdf_url": page[1], "license": at.licence or None} if page else None
    answer = {"open_access": {"is_oa": bool(page) or doi in at.full}, "best_oa_location": place}
    if "has_content" in query["select"]:
        answer["id"] = f"https://openalex.org/W{list(at.known).index(doi)}"
        answer["has_content"] = {"pdf": True, "grobid_xml": doi in at.kept}
    return answer


def text(at: Services, query: dict, number: str) -> bytes | None:
    return gzip.compress(at.kept[list(at.known)[int(number)]].encode()) if query.get("api_key") else None
