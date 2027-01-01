# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 SergeyChere
"""What Crossref has under the DOI of a reference, and whether the reference describes that work."""

from __future__ import annotations

import re

from ..references import Differences, compare, is_misspelt, link_of, same_signers, signers, title_in
from ..text import whole
from .judging import NAMES_ONLY, TRANSLATED, beside_number, in_latin, is_it, is_other, same_place
from .questions import words
from .services import IDENTITY, Record, Services, without_tags
from .services.crossref import cited_by, record_of

RETRACTS = {"retraction", "withdrawal", "removal"}
SPEAKS = 5  # words of a reference that are none of the work's own: so many are another title


def look_up_doi(services: Services, work: dict, entry: str, titled: bool) -> int:
    """What Crossref has of a work by its DOI; the status, 404 where another agency has given that out. `titled`: the
    reference is a title and no more."""
    status, item = services.crossref.registered(work["ids"]["doi"])
    work["unreached"] = services.crossref.works.trouble
    if not item:
        return status
    record = record_of(item)
    work.update({key: record[key] for key in IDENTITY}, abstract=without_tags(str(item.get("abstract") or "")))
    work["other"], told = _beside(work, record, item, entry)
    work["differs"] = {} if work["other"] or titled else {**told, **_page_of(work)}
    if work["other"] == "title":
        _ask_arxiv(services, work, entry)
    work["cites"], work["cites_words"] = ([], []) if work["other"] else cited_by(item)
    work["notices"] += _notices(item)
    work["retracted"] = _is_retracted(work["notices"])
    licences = (str(licence.get("URL") or "") for licence in item.get("license") or [])
    work["open"] = any("creativecommons.org/" in licence for licence in licences)
    return status


def _page_of(work: dict) -> dict:
    """What the search by its place has told of the page."""
    told = work.get("differs") or {}
    return {"page": told["page"]} if "page" in told else {}


def _beside(work: dict, record: Record, item: dict, entry: str) -> tuple[bool | str, Differences]:
    """Whether the reference describes another work, "title" for one of the same people; and if not, what it says
    otherwise."""
    if work.get("by") == "title":
        return False, compare(record, entry)
    if work.get("by") == "place":
        if not _has_another_title(record, item, _up_to_place(entry, record["volume"]), entry):
            return False, compare(record, entry)
        return ("title" if same_signers(record, signers(entry, title_in(entry))) else True), {}
    if is_other(record, entry) and (_is_elsewhere(record, item, entry) or _shares_nothing(record, entry)):
        return True, {}
    return beside_number(record, entry)


def _is_elsewhere(record: Record, item: dict, entry: str) -> bool:
    """Whether a reference gives another title than that of a work, or another place: where the journal, the volume and
    the page agree, only a title speaks against the work. That they stand in the number itself says nothing."""
    said = NAMES_ONLY.sub(" ", entry)
    return _has_another_title(record, item, entry, entry) or not same_place(record, said, known=True)


def _up_to_place(entry: str, volume: str) -> str:
    """A reference without what stands behind its volume: no title, but a table may stand there, in a PDF."""
    before = re.match(rf"(?s).*\b{re.escape(volume)}\b", entry) if volume else None
    return before[0] if before else entry


def _has_another_title(record: Record, item: dict, said: str, entry: str) -> bool:
    """Whether a reference gives a title, and not the one of the work, nor a translation of it."""
    people = " ".join(one.get("family") or one.get("name") or "" for one in item.get("author") or [])
    left = words(said) - words(record["title"]) - words(record["journal"]) - words(people)
    if sum(word.isalpha() and len(word) > 3 for word in left) < SPEAKS or TRANSLATED.search(entry):
        return False
    if in_latin(entry) != in_latin(record["title"]):
        return False
    return not whole(record["title"], entry) and not is_misspelt(record["title"], entry)


def _shares_nothing(record: Record, entry: str) -> bool:
    """Whether neither the title that a reference gives nor its people are those of the work, however short the title
    is: a number and a place that were copied from another reference agree with each other, and not with it."""
    title = title_in(entry)
    people = signers(entry, title)
    if not title or not people or TRANSLATED.search(entry) or in_latin(entry) != in_latin(record["title"]):
        return False
    return not words(title) & words(record["title"]) and not same_signers(record, people)


def _ask_arxiv(services: Services, work: dict, entry: str) -> None:
    """Whether arXiv has a paper with the title that a reference gives, by the people whom it names: it was given
    another one in print."""
    records = services.arxiv.titled(title_in(entry))
    if any(is_it({**one, "differs": compare(one, entry)}, entry, False) for one in records):
        work["other"], work["differs"] = False, {"printed": work["title"]}
    elif services.arxiv.trouble:
        work["missed"] = [services.arxiv.name]


def _notices(item: dict) -> list[dict]:
    """What was printed about a work, a correction or a retraction, in the order of time."""
    out = []
    for update in item.get("updated-by") or []:
        kind = str(update.get("type") or "").lower().replace("-", "_")
        out.append(
            {
                "type": kind,
                "label": update.get("label") or kind.replace("_", " ").capitalize(),
                "date": _date_of(update, item),
                "url": link_of({"doi": str(update["DOI"]).lower()}) if update.get("DOI") else "",
            }
        )
    return sorted(out, key=lambda notice: notice["date"])


def _date_of(update: dict, item: dict) -> str:
    """When a notice was printed. One that a publisher has put under the number of the work itself has, as a rule, the
    day of the work: then nobody knows its own."""
    date, day_of_work = _parts(update.get("updated")), _parts(item.get("issued"))
    under_its_number = str(update.get("DOI") or "").lower() == str(item.get("DOI") or "").lower()
    if under_its_number and date[: len(day_of_work)] == day_of_work:
        return ""
    return "-".join(f"{part:02d}" for part in date)


def _parts(date: dict | None) -> list[int]:
    """The year, the month and the day, as many as are known."""
    return [part for part in ((date or {}).get("date-parts") or [[]])[0] if isinstance(part, int)]


def _is_retracted(notices: list[dict]) -> bool:
    """A work reinstated after its retraction stands again."""
    said = [notice["type"] for notice in notices if notice["type"] in RETRACTS or notice["type"] == "reinstatement"]
    return bool(said) and said[-1] in RETRACTS
