# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""What a reference manager writes into the field of a citation."""

from __future__ import annotations

import base64
import html
import json
import re
from xml.etree import ElementTree


def sources_of_field(says: str, data: str) -> list[dict]:
    """The sources that Zotero, Mendeley or EndNote wrote into a citation: each as an entry of a list of references
    would say it ("text"), with its DOI and the page that the author gave."""
    try:
        if "CSL_CITATION" in says or says.startswith("MENDELEY_CITATION"):
            body = (
                says.split("CSL_CITATION", 1)[1]
                if "CSL_CITATION" in says
                else base64.b64decode(says.split("_", 3)[-1] + "==").decode("utf-8", "replace")
            )
            items = json.JSONDecoder().raw_decode(body[body.index("{") :])[0].get("citationItems") or []
            return [found for item in items if (found := from_csl(item))]
        if "EN.CITE" in says or "<EndNote>" in says:
            if "<EndNote>" not in says and data:
                says = base64.b64decode("".join(data.split()) + "==").decode("utf-8", "replace")
            if "<EndNote>" in says:
                root = ElementTree.fromstring(says[says.index("<EndNote>") : says.rindex("</EndNote>") + 10])
                return [found for cite in root.iter("Cite") if (found := from_endnote(cite))]
    except (ValueError, IndexError, ElementTree.ParseError, AttributeError, TypeError):
        pass
    return []


def entry_text(authors: list[str], title: str, journal: str, year: str, volume: str, pages: str, doi: str) -> str:
    where = (f"{year}" if year else "") + (f";{volume}" if volume else "") + (f":{pages}" if pages else "")
    names = ", ".join(authors[:6]) + (", et al" if len(authors) > 6 else "")
    return " ".join(
        part.rstrip(". ") + "." for part in (names, title, journal, where, f"doi:{doi}" if doi else "") if part.strip()
    )


def from_csl(item: dict) -> dict | None:
    about = item.get("itemData") or {}

    def plain(value):
        return html.unescape(re.sub(r"<[^>]+>", "", str(value or ""))).strip()

    title = plain(about.get("title"))
    if not title:
        return None
    people = [
        " ".join(
            filter(
                None, [plain(a.get("family") or a.get("literal")), "".join(w[0] for w in plain(a.get("given")).split())]
            )
        )
        for a in about.get("author") or []
    ]
    dates = (about.get("issued") or {}).get("date-parts") or [[""]]
    year = str((dates[0] or [""])[0])
    doi = plain(about.get("DOI")).lower().removeprefix("https://doi.org/")
    return {
        "text": entry_text(
            people,
            title,
            plain(about.get("container-title-short") or about.get("container-title")),
            year,
            plain(about.get("volume")),
            plain(about.get("page")),
            doi,
        )
        + (f" {about['URL']}" if about.get("URL") and not doi else ""),
        "title": title,
        "year": year,
        "doi": doi,
        "page": plain(item.get("locator")),
    }


def from_endnote(cite) -> dict | None:
    record = cite.find("record")
    if record is None:
        return None

    def say(path):
        return " ".join("".join(node.itertext()).strip() for node in record.findall(path)[:1])

    title = say("titles/title")
    if not title:
        return None
    people = ["".join(a.itertext()).strip() for a in record.findall("contributors/authors/author")]
    year, doi = say("dates/year"), say("electronic-resource-num").lower().removeprefix("https://doi.org/")
    return {
        "text": entry_text(people, title, say("titles/secondary-title"), year, say("volume"), say("pages"), doi),
        "title": title,
        "year": year,
        "doi": doi,
        "page": (cite.findtext("Pages") or "").strip(),
    }
