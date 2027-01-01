# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 SergeyChere
"""arXiv, and DataCite, which has the papers of arXiv as well, and what is in `deposits`."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

from .records import ATOM, ATOM_ENTRY, ATOM_FEED

if TYPE_CHECKING:
    from . import Services

SCIFACT = ("2104.12345", "1706.03762")  # numbers for which it gives the one real paper


def papers(at: Services, query: dict) -> bytes:
    if query.get("id_list") in SCIFACT:
        return ATOM.encode()
    entries = [
        ATOM_ENTRY.format(number, title, year, "".join(f"<author><name>{one}</name></author>" for one in signed))
        for number, (title, signed, year) in at.preprints.items()
        if number == query.get("id_list") or _is_asked_for(query, title, signed)
    ]
    return ATOM_FEED.format("".join(entries)).encode()


def _is_asked_for(query: dict, title: str, signed: list[str]) -> bool:
    """By a phrase of its title, or by a word of it and two of its people."""
    said, title, people = query.get("search_query", ""), _plain(title), _plain(" ".join(signed))
    if any(_plain(one) in title for one in re.findall(r'ti:"([^"]+)"', said)):
        return True
    names = set(re.findall(r'au:"([^"]+)"', said))
    if not names and query.get("max_results") != "50":
        return False
    return any(one in title for one in re.findall(r"ti:(\w+)", said)) and _count(names, people) >= min(2, len(names))


def at_datacite(at: Services, query: dict) -> dict:
    if query.get("sort") != "relevance":  # the newest come first, not the likest
        return {"data": [_as_datacite(at, "1912.00055")]}
    phrases = [_plain(one) for one in re.findall(r'titles\.title:"([^"]+)"', query["query"])]
    names = set(re.findall(r"creators\.name:\(([^)]+)\)", query["query"]))
    return {
        "data": [
            _as_datacite(at, number)
            for number, (title, signed, _) in at.preprints.items()
            if any(one in _plain(title) for one in phrases) or _count(names, _plain(" ".join(signed))) > 1
        ]
    }


def one_at_datacite(at: Services, query: dict, number: str) -> dict | None:
    return {"data": _as_datacite(at, number)} if number in at.preprints else None


def other_at_datacite(at: Services, query: dict, doi: str) -> dict | None:
    return {"data": _described(doi, *at.deposits[doi])} if doi in at.deposits else None


def _as_datacite(at: Services, number: str) -> dict:
    return _described(f"10.48550/arxiv.{number}", *at.preprints[number], "Preprint")


def _described(doi: str, title: str, signed: list[str], year: int, kind: str) -> dict:
    names = [one.split() for one in signed]
    return {
        "id": doi,
        "attributes": {
            "doi": doi,
            "types": {"resourceTypeGeneral": kind},
            "titles": [{"title": title}],
            "publicationYear": year,
            "creators": [{"name": f"{one[-1]}, {one[0]}", "givenName": one[0], "familyName": one[-1]} for one in names],
            "descriptions": [
                {"descriptionType": "Other", "description": "5 pages"},
                {"descriptionType": "Abstract", "description": "We made them and we watched them."},
            ],
        },
    }


def _plain(text: str) -> str:
    return " ".join(re.findall(r"\w+", text.lower()))


def _count(names: set[str], people: str) -> int:
    return sum(one in people for one in names)
