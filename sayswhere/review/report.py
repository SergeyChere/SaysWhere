# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The report."""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from html import escape

from ..references import CARE, clue, near, unanswered, unfound
from ..text import short
from .answers import ANSWERS, CONFIRMS, DENIES, NOWHERE
from .document import Document
from .page import of_sources
from .reach import PART, READ, UNFOUND, WHOLE, WRONG, reach

UNTIED, CLOSED, OPEN = "untied", "closed", "open"
GROUPS = {
    DENIES: "Not confirmed by the source",
    NOWHERE: "Not found among the places shown",
    UNTIED: "Not looked at: citations that fit no entry of the list, or more than one",
    CLOSED: "Not looked at: the source could not be opened",
    OPEN: "Not looked at",
    CONFIRMS: "Confirmed by the source",
}
# no browser translates it by itself, for that would send the words of the manuscript to its maker
HEAD = "<!DOCTYPE html><html lang=en translate=no><meta charset=utf-8><meta name=google content=notranslate>"
STYLE = """body{font:16px/1.5 Georgia,serif;max-width:46rem;margin:2rem auto;padding:0 1rem;color:#1c1c1a}
h1{font-size:1.4rem} h2{font-size:1.1rem;margin:2rem 0 .5rem;border-bottom:1px solid #ccc} li{margin:0 0 .9rem}
.of{color:#555;font-size:.9rem} q{font-style:italic} li,q{unicode-bidi:plaintext} @media print{body{margin:0}}"""
ENTRY, PHRASE, QUOTE, HEADING, SOURCE = 400, 600, 500, 200, 300  # characters that are shown of each


def report(document: Document) -> str:
    """The report as a page of HTML that stands alone, to print or to copy into a review."""
    rows, name = _rows(document), escape(document.meta["name"])
    found, rest = reach(document, of_sources(document)), "Phrases that rest on nothing but"
    parts = (
        [
            f"{HEAD}<title>SaysWhere: report</title><style>{STYLE}</style>",  # it stays in the browser's history
            f"<h1>Citations of {name}</h1>",
        ],
        _summary(document, rows),
        _how_far(found),
        _wrong(document),
        _section(f"{rest} a reference with something wrong", _phrases(document, found[WRONG])),
        _by_hand(document),
        _section(f"{rest} works that were not found", _phrases(document, found[UNFOUND])),
        _small(document),
        _not_looked_up(document),
        _not_answered(document),
        *(_group(title, [row for row in rows if row["group"] == group]) for group, title in GROUPS.items()),
        _homeless(document),
    )
    return "\n".join(line for part in parts for line in part) + "\n</html>\n"


def _rows(document: Document) -> list[dict]:
    """Every check of a manuscript in its order, with the group it stands in; none of a row of numbers without a
    word."""
    answers, paper, out = document.answers_that_stand(), document.paper, []
    for i, phrase in enumerate(paper.phrases):
        page, said = paper.reading.page_of(phrase["at"][0]) + 1, paper.wording(i)
        for one in document.checks.of(i):
            line = answers.get((paper.ids[i], one["source"]), {})
            group = line.get("answer") or _unanswered_group(document, one["source"])
            if group in (UNTIED, *ANSWERS) or not paper.mute[i]:
                entry = _entry_of(document, one)
                out.append({"group": group, "phrase": said["text"], "head": said["head"], "page": page})
                out[-1] |= {"entry": entry, "line": line}
    return out


def _unanswered_group(document: Document, key: str) -> str:
    if not key:
        return UNTIED
    item = document.library.item(key)
    return CLOSED if item.get("state") == "done" and item.get("outcome") != "read" else OPEN


def _entry_of(document: Document, check: dict) -> str:
    if check["source"]:
        return document.library.sources[check["source"]]["text"]
    return document.paper.cites[check["cite"]]["written"]


def _summary(document: Document, rows: list[dict]) -> list[str]:
    count = {group: sum(row["group"] == group for row in rows) for group in GROUPS}
    unseen = count[OPEN] + count[CLOSED] + count[UNTIED]
    silent = sum(len(document.checks.of(i)) for i, mute in enumerate(document.paper.mute) if mute)
    said = (
        f"{len(rows)} checks, each of a phrase and one source of it: {count[CONFIRMS]} confirmed, "
        f"{count[DENIES]} not confirmed, {count[NOWHERE]} not found among the places shown, {unseen} not looked at."
    )
    if silent:
        said += (
            f" {silent} more citations stand beside numbers alone, as in a table without a head: there is nothing to "
            "check."
        )
    out = [
        f"<p>{said}</p>",
        "<p class=of>The answers are the reviewer's own. SaysWhere showed places in the sources and judged "
        "nothing.</p>",
    ]
    if not document.paper.parsed["list"]:
        out.append("<p><b>No list of references was found in this manuscript.</b></p>")
    if not document.shelf.reader:
        out.append("<p>SaysWhere worked without an e-mail, so whether the cited works exist was not looked up.</p>")
    return out


def _how_far(found: dict[str, list[int]]) -> list[str]:
    """How far the manuscript could be checked."""
    citing, whole, part = sum(len(found[kind]) for kind in READ), len(found[WHOLE]), len(found[PART])
    said = (
        f"{citing} phrases cite something. SaysWhere read a source whole for {whole} of them, an abstract or a page of "
        f"the web alone for {part}, and nothing for {citing - whole - part}."
    )
    return [f"<p>{said}</p>"] if citing else []


def _phrases(document: Document, numbers: list[int]) -> Iterator[str]:
    for i in numbers:
        page = document.paper.reading.page_of(document.paper.phrases[i]["at"][0]) + 1
        words = escape(short(document.paper.wording(i)["text"], PHRASE))
        yield f"<li>{_at_page(page)}{words}</li>"


def _at_page(page: int) -> str:
    return f"p. {page}: " if page else ""


def _section(title: str, items: Iterable[str], note: str = "") -> list[str]:
    """A heading with the number of its items, and a list of them; nothing if there are none."""
    items = [*items]
    if not items:
        return []
    return [f"<h2>{title}: {len(items)}</h2>", *([f"<p class=of>{note}</p>"] if note else []), "<ol>", *items, "</ol>"]


def _of_entry(text: str, told: str = "") -> str:
    return f"<li>{escape(short(text, ENTRY))}" + (f"<br><b>{escape(told)}.</b>" if told else "") + "</li>"


def _wrong(document: Document) -> list[str]:
    library, items = document.library, []
    for key, one in library.sources.items():
        if what := library.doubts(key)[0]:
            other = near(library.item(key))
            more = f" {escape(other)}." if other and other not in what else ""
            items.append(_of_entry(one["text"], "; ".join(what)).removesuffix("</li>") + f"{more}</li>")
    return _section("Something is wrong with the reference itself", items, CARE)


def _by_hand(document: Document) -> list[str]:
    library, items = document.library, []
    for key, one in library.sources.items():
        if unfound(item := library.item(key), library.entry(key)):
            items.append(_of_entry(one["text"], near(item) or clue(item)))
    note = (
        "That says nothing against them: many books, reports, web sites and papers in other languages are nowhere at "
        "the services that know papers."
    )
    return _section("Not found: check by hand", items, note)


def _small(document: Document) -> list[str]:
    told = ((one["text"], document.library.doubts(key)[1]) for key, one in document.library.sources.items())
    return _section(
        "Small differences from the work itself", (_of_entry(text, "; ".join(what)) for text, what in told if what)
    )


def _not_looked_up(document: Document) -> list[str]:
    library = document.library
    found = (one for key, one in library.sources.items() if library.item(key).get("outcome") == "not-asked")
    note = "Nothing of it was sent out, since it may be the manuscript's own text. Check it by hand."
    title = "Not looked up, for it does not look like a reference"
    return _section(title, (_of_entry(one["text"]) for one in found), note)


def _not_answered(document: Document) -> list[str]:
    library = document.library
    found = (one for key, one in library.sources.items() if unanswered(library.item(key)))
    return _section("Not fully checked, for a service did not answer", (_of_entry(one["text"]) for one in found))


def _group(title: str, rows: list[dict]) -> list[str]:
    return _section(title, map(_of_check, rows))


def _homeless(document: Document) -> list[str]:
    items = (
        f"<li>{escape(short(line['phrase'], PHRASE))}<br><span class=of>{escape(line['answer'])}: "
        f"{escape(short(line['source'], SOURCE))}</span></li>"
        for line in document.homeless()
    )
    note = "Look at these phrases once more: the answers fit none of the checks above."
    return _section("Answers to phrases that this version of SaysWhere reads otherwise", items, note)


def _of_check(row: dict) -> str:
    line = row["line"]
    head = f"<span class=of>{escape(short(row['head'], HEADING))}</span><br>" if row["head"] else ""
    phrase, entry = escape(short(row["phrase"], PHRASE)), escape(short(row["entry"], SOURCE))
    notes = _how_it_was_read(row["group"], line) + escape(_how_far_it_was_sought(row["group"], line))
    return f"<li>{_at_page(row['page'])}{head}{phrase}{_quoted(line)}<br><span class=of>{entry}{notes}</span></li>"


def _quoted(line: dict) -> str:
    if not line.get("quote"):
        return ""
    page, printed = line.get("page"), escape(line.get("printed") or "")
    where = f" (p. {page} of the file)" if page else f" (p. {printed})" if printed else ""
    return f"<br><q>{escape(short(line['quote'], QUOTE))}</q>{where}"


def _how_it_was_read(group: str, line: dict) -> str:
    read = " Only the abstract was read." if line.get("read") == "abstract" else ""
    if group == CONFIRMS and line.get("relays"):
        read += " This place cites another work: the finding may be taken from there."
    return read


def _how_far_it_was_sought(group: str, line: dict) -> str:
    if group != NOWHERE or not line.get("seen"):
        return ""
    words = ", ".join(f"\u201c{said}\u201d" for said in line.get("searched") or ())
    seen = f" {line['seen']} of its {line['of']} sentences were shown, the closest to the phrase"
    return seen + (f"; the whole text was searched for {words}" if words else "") + "."
