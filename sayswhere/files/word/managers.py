# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""What Zotero, Mendeley and EndNote write into the field of a citation."""

from __future__ import annotations

import base64
import html
import json
import re
import xml.etree.ElementTree as ElementTree
from typing import NamedTuple


class Cited(NamedTuple):
    """A source as a reference manager has it."""

    people: list[str]
    title: str
    journal: str
    year: str
    volume: str
    pages: str
    doi: str
    page: str  # the one that the author names
    address: str = ""

    def text(self) -> str:
        """The source as an entry of a list of references would say it."""
        names = ", ".join(self.people[:6]) + (", et al" if len(self.people) > 6 else "")
        volume, pages = f";{self.volume}" if self.volume else "", f":{self.pages}" if self.pages else ""
        doi, address = f"doi:{self.doi}" if self.doi else "", "" if self.doi or not self.address else self.address
        parts = names, self.title, self.journal, f"{self.year}{volume}{pages}", doi
        said = " ".join(part.rstrip(". ") + "." for part in parts if part.strip())
        return f"{said} {address}" if address else said

    def as_dict(self) -> dict:
        return {"text": self.text(), "title": self.title, "year": self.year, "doi": self.doi, "page": self.page}


def sources_of_field(says: str, data: str) -> list[dict]:
    """The sources of a citation; [] for a field of anything else, or one that cannot be read."""
    try:
        if "CSL_CITATION" in says or says.startswith("MENDELEY_CITATION"):
            found = map(_from_csl, _csl_items(says))
        elif "EN.CITE" in says or "<EndNote>" in says:
            found = map(_from_endnote, _endnote_cites(says, data))
        else:
            return []
        return [one.as_dict() for one in found if one is not None]
    except (ValueError, IndexError, ElementTree.ParseError, AttributeError, TypeError):
        return []


def _decoded(said: str) -> str:
    return base64.b64decode(said + "==").decode("utf-8", "replace")


def _number(doi: str) -> str:
    return doi.lower().removeprefix("https://doi.org/")


def _csl_items(says: str) -> list[dict]:
    """Zotero writes JSON as it is, and the newer Mendeley packs it."""
    body = says.split("CSL_CITATION", 1)[1] if "CSL_CITATION" in says else _decoded(says.split("_", 3)[-1])
    return json.JSONDecoder().raw_decode(body[body.index("{") :])[0].get("citationItems") or []


def _plain(value) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", str(value or ""))).strip()


def _from_csl(item: dict) -> Cited | None:
    about = item.get("itemData") or {}
    title = _plain(about.get("title"))
    if not title:
        return None
    dates = (about.get("issued") or {}).get("date-parts") or [[""]]
    return Cited(
        [_signed(one) for one in about.get("author") or []],
        title,
        _plain(about.get("container-title-short") or about.get("container-title")),
        str((dates[0] or [""])[0]),
        _plain(about.get("volume")),
        _plain(about.get("page")),
        _number(_plain(about.get("DOI"))),
        _plain(item.get("locator")),
        about.get("URL") or "",
    )


def _signed(author: dict) -> str:
    """ "Roe AB"."""
    initials = "".join(word[0] for word in _plain(author.get("given")).split())
    return " ".join(filter(None, [_plain(author.get("family") or author.get("literal")), initials]))


def _endnote_cites(says: str, data: str) -> list[ElementTree.Element]:
    if "<EndNote>" not in says and data:
        says = _decoded("".join(data.split()))
    if "<EndNote>" not in says:
        return []
    return list(ElementTree.fromstring(says[says.index("<EndNote>") : says.rindex("</EndNote>") + 10]).iter("Cite"))


def _from_endnote(cite: ElementTree.Element) -> Cited | None:
    record = cite.find("record")

    def say(path: str) -> str:
        return " ".join("".join(node.itertext()).strip() for node in record.findall(path)[:1])

    title = say("titles/title") if record is not None else ""
    if not title:
        return None
    return Cited(
        ["".join(one.itertext()).strip() for one in record.findall("contributors/authors/author")],
        title,
        say("titles/secondary-title"),
        say("dates/year"),
        say("volume"),
        say("pages"),
        _number(say("electronic-resource-num")),
        (cite.findtext("Pages") or "").strip(),
    )
