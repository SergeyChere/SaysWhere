# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The report on a manuscript: what the person decided, and nothing that they did not. Apart from it stand the sources that
could not be opened and what is wrong with the references themselves."""

from __future__ import annotations

from html import escape

from .review import CONFIRMS, DENIES, NOWHERE, Document, unfound, wrong_with
from .sentences import short

UNTIED, CLOSED, OPEN = "untied", "closed", "open"
GROUPS = {DENIES: "Not confirmed by the source",
          NOWHERE: "Not found among the places shown",
          UNTIED: "Not looked at: citations that fit no entry of the list, or more than one",
          CLOSED: "Not looked at: the source could not be opened",
          OPEN: "Not looked at",
          CONFIRMS: "Confirmed by the source"}
STYLE = """body{font:16px/1.5 Georgia,serif;max-width:46rem;margin:2rem auto;padding:0 1rem;color:#1c1c1a}
h1{font-size:1.4rem} h2{font-size:1.1rem;margin:2rem 0 .5rem;border-bottom:1px solid #ccc} li{margin:0 0 .9rem}
.of{color:#555;font-size:.9rem} q{font-style:italic} @media print{body{margin:0}}"""


def rows(document: Document) -> list[dict]:
    """Every check of a manuscript in its order, with the group it stands in."""
    answers, out = document.owner.answers.of(document.id), []
    for i, claim in enumerate(document.claims):
        page = document.reading.page_of(document.phrases[i]["at"][0]) + 1
        for one in document.checks(i):
            key = one["source"]
            line, item = answers.get((document.ids[i], key), {}), document.item(key) if key else {}
            shut = item.get("state") == "done" and item.get("outcome") != "read"
            group = line.get("answer") or (UNTIED if not key else CLOSED if shut else OPEN)
            entry = document.sources[key]["text"] if key else document.parsed["cites"][one["cite"]]["written"]
            out.append({"group": group, "claim": claim, "page": page, "entry": entry, "line": line})
    return out


def report(document: Document) -> str:
    """The report as a page of HTML that stands alone, to print or to copy into a review."""
    found, name = rows(document), escape(document.meta["name"])
    count = {group: sum(row["group"] == group for row in found) for group in GROUPS}
    unseen = count[OPEN] + count[CLOSED] + count[UNTIED]
    out = [f"<!DOCTYPE html><html lang=en><meta charset=utf-8><title>Citations of {name}</title><style>{STYLE}</style>",
           f"<h1>Citations of {name}</h1>",
           f"<p>{len(found)} checks, each of a phrase and one source of it: {count[CONFIRMS]} confirmed, {count[DENIES]} not confirmed, "
           f"{count[NOWHERE]} not found among the places shown, {unseen} not looked at.</p>",
           "<p class=of>The answers are the reviewer's own. waldoc showed places in the sources and judged nothing.</p>"]
    if not document.parsed["list"]:
        out.append("<p><b>No list of references was found in this manuscript.</b></p>")
    wrong = [(one["text"], what) for key, one in document.sources.items() if (what := wrong_with(document.item(key)))]
    if wrong:
        out += [f"<h2>Something is wrong with the reference itself: {len(wrong)}</h2><ol>",
                *(f"<li>{escape(short(text, 400))}<br><b>{escape('; '.join(what))}</b></li>" for text, what in wrong), "</ol>"]
    if by_hand := [one["text"] for key, one in document.sources.items() if unfound(document.item(key))]:
        out += [f"<h2>Not found at Crossref: check by hand: {len(by_hand)}</h2>", "<p class=of>That says nothing against them: many books, reports and web sites are not there.</p><ol>",
                *(f"<li>{escape(short(text, 400))}</li>" for text in by_hand), "</ol>"]
    if unknown := [one["text"] for key, one in document.sources.items() if document.item(key).get("unreached")]:
        out += [f"<h2>Not fully checked, for a service did not answer: {len(unknown)}</h2><ol>", *(f"<li>{escape(short(text, 400))}</li>" for text in unknown), "</ol>"]
    for group, title in GROUPS.items():
        if count[group]:
            out += [f"<h2>{title}: {count[group]}</h2><ol>", *(as_item(row) for row in found if row["group"] == group), "</ol>"]
    return "\n".join(out) + "\n</html>\n"


def as_item(row: dict) -> str:
    line = row["line"]
    page = f"p. {row['page']}: " if row["page"] else ""
    quote = f"<br><q>{escape(short(line['quote'], 500))}</q>" if line.get("quote") else ""
    if quote and line.get("page"):
        quote += f" (p. {line['page']} of the file)"
    read = " Only the abstract was read." if line.get("read") == "abstract" else ""
    looked = ""
    if row["group"] == NOWHERE and line.get("seen"):
        looked = f" {line['seen']} of its {line['of']} sentences were shown, the closest to the phrase" + (
            "; the whole text was searched for " + ", ".join(f"\u201c{words}\u201d" for words in line["searched"]) if line.get("searched") else "") + "."
    return f"<li>{page}{escape(short(row['claim'], 600))}{quote}<br><span class=of>{escape(short(row['entry'], 300))}{read}{escape(looked)}</span></li>"
