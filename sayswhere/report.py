# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The report on a manuscript: what the person decided, and nothing that they did not. Apart from it stand the sources that
could not be opened and what is wrong with the references themselves."""

from __future__ import annotations

from html import escape

from .doubts import CARE, clue, near, unanswered, unfound
from .review import ANSWERS, CONFIRMS, DENIES, NOWHERE, Document
from .sentences import short

UNTIED, CLOSED, OPEN = "untied", "closed", "open"
GROUPS = {
    DENIES: "Not confirmed by the source",
    NOWHERE: "Not found among the places shown",
    UNTIED: "Not looked at: citations that fit no entry of the list, or more than one",
    CLOSED: "Not looked at: the source could not be opened",
    OPEN: "Not looked at",
    CONFIRMS: "Confirmed by the source",
}
STYLE = """body{font:16px/1.5 Georgia,serif;max-width:46rem;margin:2rem auto;padding:0 1rem;color:#1c1c1a}
h1{font-size:1.4rem} h2{font-size:1.1rem;margin:2rem 0 .5rem;border-bottom:1px solid #ccc} li{margin:0 0 .9rem}
.of{color:#555;font-size:.9rem} q{font-style:italic} @media print{body{margin:0}}"""


def rows(document: Document) -> list[dict]:
    """Every check of a manuscript in its order, with the group it stands in; none of a row of numbers without a word."""
    answers, out = document.answers(), []
    for i in range(len(document.phrases)):
        page, said = document.reading.page_of(document.phrases[i]["at"][0]) + 1, document.wording(i)
        for one in document.checks(i):
            key = one["source"]
            line, item = answers.get((document.ids[i], key), {}), document.item(key) if key else {}
            shut = item.get("state") == "done" and item.get("outcome") != "read"
            group = line.get("answer") or (UNTIED if not key else CLOSED if shut else OPEN)
            entry = document.sources[key]["text"] if key else document.parsed["cites"][one["cite"]]["written"]
            if group in (UNTIED, *ANSWERS) or not document.mute[i]:
                out.append(
                    {
                        "group": group,
                        "phrase": said["text"],
                        "head": said["head"],
                        "page": page,
                        "entry": entry,
                        "line": line,
                    }
                )
    return out


def report(document: Document) -> str:
    """The report as a page of HTML that stands alone, to print or to copy into a review."""
    found, name = rows(document), escape(document.meta["name"])
    count = {group: sum(row["group"] == group for row in found) for group in GROUPS}
    unseen, silent = (
        count[OPEN] + count[CLOSED] + count[UNTIED],
        sum(len(document.checks(i)) for i, mute in enumerate(document.mute) if mute),
    )
    out = [
        f"<!DOCTYPE html><html lang=en><meta charset=utf-8><title>Citations of {name}</title><style>{STYLE}</style>",
        f"<h1>Citations of {name}</h1>",
        f"<p>{len(found)} checks, each of a phrase and one source of it: {count[CONFIRMS]} confirmed, {count[DENIES]} not confirmed, "
        f"{count[NOWHERE]} not found among the places shown, {unseen} not looked at."
        + (
            f" {silent} more citations stand beside numbers alone, as in a table without a head: there is nothing to check."
            if silent
            else ""
        )
        + "</p>",
        "<p class=of>The answers are the reviewer's own. SaysWhere showed places in the sources and judged "
        "nothing.</p>",
    ]
    if not document.parsed["list"]:
        out.append("<p><b>No list of references was found in this manuscript.</b></p>")
    wrong = [
        (one["text"], what, near(item))
        for key, one in document.sources.items()
        if (what := document.doubts(key)[0]) and (item := document.item(key))
    ]
    if wrong:
        out += [
            f"<h2>Something is wrong with the reference itself: {len(wrong)}</h2>",
            f"<p class=of>{CARE}</p><ol>",
            *(
                f"<li>{escape(short(text, 400))}<br><b>{escape('; '.join(what))}.</b>{f' {escape(other)}.' if other and other not in what else ''}</li>"
                for text, what, other in wrong
            ),
            "</ol>",
        ]
    if by_hand := [
        (one["text"], near(item) or clue(item))
        for key, one in document.sources.items()
        if unfound(item := document.item(key), document.entry(key))
    ]:
        out += [
            f"<h2>Not found: check by hand: {len(by_hand)}</h2>",
            "<p class=of>That says nothing against them: many books, reports, web sites and papers in other "
            "languages are nowhere at the services that know papers.</p><ol>",
            *(
                f"<li>{escape(short(text, 400))}{f'<br><b>{escape(other)}.</b>' if other else ''}</li>"
                for text, other in by_hand
            ),
            "</ol>",
        ]
    if small := [(one["text"], what) for key, one in document.sources.items() if (what := document.doubts(key)[1])]:
        out += [
            f"<h2>Small differences from the work itself: {len(small)}</h2><ol>",
            *(f"<li>{escape(short(text, 400))}<br><b>{escape('; '.join(what))}.</b></li>" for text, what in small),
            "</ol>",
        ]
    if unasked := [
        one["text"] for key, one in document.sources.items() if document.item(key).get("outcome") == "not-asked"
    ]:
        out += [
            f"<h2>Not looked up, for it does not look like a reference: {len(unasked)}</h2>",
            "<p class=of>Nothing of it was sent out, since it may be the manuscript's own text. Check it by "
            "hand.</p><ol>",
            *(f"<li>{escape(short(text, 400))}</li>" for text in unasked),
            "</ol>",
        ]
    if unknown := [one["text"] for key, one in document.sources.items() if unanswered(document.item(key))]:
        out += [
            f"<h2>Not fully checked, for a service did not answer: {len(unknown)}</h2><ol>",
            *(f"<li>{escape(short(text, 400))}</li>" for text in unknown),
            "</ol>",
        ]
    for group, title in GROUPS.items():
        if count[group]:
            out += [
                f"<h2>{title}: {count[group]}</h2><ol>",
                *(as_item(row) for row in found if row["group"] == group),
                "</ol>",
            ]
    if lost := document.homeless():
        out += [
            f"<h2>Answers to phrases that this version of SaysWhere reads otherwise: {len(lost)}</h2>",
            "<p class=of>Look at these phrases once more: the answers fit none of the checks above.</p><ol>",
            *(
                f"<li>{escape(short(line['phrase'], 600))}<br><span class=of>{escape(line['answer'])}: {escape(short(line['source'], 300))}</span></li>"
                for line in lost
            ),
            "</ol>",
        ]
    return "\n".join(out) + "\n</html>\n"


def as_item(row: dict) -> str:
    line = row["line"]
    page = f"p. {row['page']}: " if row["page"] else ""
    quote = f"<br><q>{escape(short(line['quote'], 500))}</q>" if line.get("quote") else ""
    if quote and line.get("page"):
        quote += f" (p. {line['page']} of the file)"
    read = " Only the abstract was read." if line.get("read") == "abstract" else ""
    read += (
        " This place cites another work: the finding may be taken from there."
        if row["group"] == CONFIRMS and line.get("relays")
        else ""
    )
    looked = ""
    if row["group"] == NOWHERE and line.get("seen"):
        looked = (
            f" {line['seen']} of its {line['of']} sentences were shown, the closest to the phrase"
            + (
                "; the whole text was searched for " + ", ".join(f"\u201c{words}\u201d" for words in line["searched"])
                if line.get("searched")
                else ""
            )
            + "."
        )
    head = f"<span class=of>{escape(short(row['head'], 200))}</span><br>" if row["head"] else ""
    return f"<li>{page}{head}{escape(short(row['phrase'], 600))}{quote}<br><span class=of>{escape(short(row['entry'], 300))}{read}{escape(looked)}</span></li>"
