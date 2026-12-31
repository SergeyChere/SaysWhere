# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 SergeyChere
"""A source as its sentences."""

from __future__ import annotations

import contextlib
import re

from .. import files, manuscript
from ..catalogues import words
from ..files import decoded, is_html, parse_html
from ..text import GAP, REF, Worded, digest, in_parts, is_worth_showing, marks, relays, sentence_spans

# the way a source is looked for and cut into sentences: what an older SaysWhere has kept of it, a text or none, is
# asked for anew
CUT = 10
# what a paper says of its licence, and not of its subject
LEGAL = re.compile(
    r"\bdistributed under the terms\b|\bunder the terms (?:and conditions )?of the creative commons\b"
    r"|\bthis is an open[- ]access article\b|\ball rights reserved\b|"
    r"\bprovided the original (?:work|author)|^\s*licen[cs]e\s*:|^\s*(?:\u00a9|copyright\b.{0,12}\b(?:19|20)\d\d)",
    re.I,
)
FIRST_SENTENCES, SHARE = 40, 0.6  # of a file, in which so many of the words of the title have to be


def cut(
    text: str, pages: list[int] | None = None, skip: frozenset | set = frozenset(), marked: bool = False
) -> list[dict]:
    """The sentences of a source, each with the page it stands on if the source has pages, and "relays" if it carries a
    reference of its own (`marked`: the source is known to mark them): a paragraph is a line. The lines `skip` are left
    out."""
    out, at, marked = [], 0, marked or marks(text)
    for n, line in enumerate(text.split("\n")):
        for a, b in [part for span in sentence_spans(line) for part in in_parts(line, *span)] if n not in skip else ():
            whole = " ".join(line[a:b].split())
            said = whole.replace(REF, GAP)
            if is_worth_showing(said.replace(GAP, "")) and not LEGAL.search(said):
                page = next((p for p in pages[at + a : at + b] if p >= 0), None) if pages else None
                own = {"relays": True} if relays(whole, marked) else {}
                out.append({"text": said, **({} if page is None else {"page": page}), **own})
        at += len(line) + 1
    return out


def entries(reading: files.Reading) -> set[int]:
    """The lines of a source that are its own list of references: they have the words of its subject and say nothing."""
    parsed, out = manuscript.parse(reading), set()
    for one in parsed["sources"] if parsed["list"] else ():
        if one["listed"]:
            first = reading.text.count("\n", 0, one["at"][0])
            out.update(range(first, first + reading.text.count("\n", *one["at"]) + 1))
    return out


def from_file(name: str, data: bytes) -> dict:
    """A source that the person gave as a file: its sentences, each of a PDF with its page, and the numbers printed on
    the pages. A page that the person saved is read as one of the web is."""
    given = {"where": "a file you gave", "file": name}
    if files.is_book(data):
        return {**_from_book(name, data), **given}
    if is_html(name, data):
        return {**_from_page(name, data), **given}
    reading = files.read(name, data)
    text, pages = _with_gaps(reading) if reading.at else (reading.text, [])
    return {
        "outcome": "read",
        "cut": CUT,
        "part": "full text",
        **given,
        "kind": "pdf" if reading.pages else "docx" if data[:4] == b"PK\x03\x04" else "text",
        "numbers": reading.numbers,
        "sentences": cut(text, pages, entries(reading)),
        "sha256": digest(reading.text),
    }


def _from_page(name: str, data: bytes) -> dict:
    text = parse_html(decoded(data)).text
    if not text.strip():
        raise files.DocumentError(Worded("{0}: no text in it", name))
    read = as_text({"outcome": "read", "text": text, "url": ""}, "full text")
    return {**{key: one for key, one in read.items() if key != "url"}, "kind": "html", "numbers": []}


def _from_book(name: str, data: bytes) -> dict:
    """An EPUB, a page of the web for each chapter; many a one says where the pages of the printed book begin."""
    book = files.read_book(data)
    if not book.text.strip():
        raise files.DocumentError(Worded("{0}: no text in it", name))
    read = {"outcome": "read", "cut": CUT, "part": "full text", "kind": "epub", "numbers": book.numbers}
    return {**read, "sentences": cut(book.text, book.pages), "sha256": digest(book.text)}


def _with_gaps(reading: files.Reading) -> tuple[str, list[int]]:
    """The text of a PDF, and the page of each letter. A gap stands where the reader of files changed something: a
    raised number, a word joined at a line's end."""
    text, pages, last = [], [], None
    for i, letter in enumerate(reading.text):
        place, before = reading.at[i], reading.text[i - 1] if i else " "
        inside = letter.isalnum() and (before.isalnum() or before == "-")
        if last is not None and (place == files.ABOVE != last or inside and apart(reading, last, place)):
            text.append(GAP)
            pages.append(-1)
        text.append(letter)
        pages.append(reading.places[place][0] if place >= 0 else -1)
        last = place
    return "".join(text), pages


def apart(reading: files.Reading, one: int, other: int) -> bool:
    """Whether two letters of one word stand on different lines."""
    if one < 0 or other < 0:
        return False
    (page, _, top, _, bottom), after = reading.places[one], reading.places[other]
    return after[0] != page or after[2] >= bottom or after[4] <= top


def of_pdf(data: bytes) -> dict:
    """A PDF that a site has, read as one that the person gives is; {} where it cannot be, for it is a scan, say."""
    with contextlib.suppress(Exception):  # whatever is wrong with it, it is still a copy that the person can open
        read = from_file("copy.pdf", data)
        return {key: one for key, one in read.items() if key not in ("part", "where", "file")}
    return {}


def is_it(item: dict, title: str) -> bool:
    """Whether a file holds the work of this title, as far as its first sentences tell; True where that cannot be
    said."""
    want, first = words(title), item["sentences"][:FIRST_SENTENCES]
    return len(want) < 3 or len(want & words(" ".join(one["text"] for one in first))) >= SHARE * len(want)


def as_text(page: dict, part: str) -> dict:
    """A text that was read, as its sentences; of one that was not, why."""
    if page["outcome"] != "read":
        return {key: page[key] for key in ("outcome", "note", "url") if key in page}
    if "sentences" in page:  # of a PDF, each with its page
        return {**{key: value for key, value in page.items() if key != "tried"}, "part": part}
    text, marked = page["text"], page.get("marked", False) or part == "abstract"  # which hardly ever has any
    return {
        "outcome": "read",
        "cut": CUT,
        "part": part,
        "url": page["url"],
        "sentences": cut(text, skip=entries(files.Reading(text, end=len(text))), marked=marked),
        "sha256": page.get("sha256") or digest(text),
    }
