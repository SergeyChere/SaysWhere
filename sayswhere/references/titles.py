# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The title of a reference."""

from __future__ import annotations

import re

from ..text import MONTH
from .beginnings import (
    NO_TITLE,
    PLACE,
    STOP,
    WORD,
    YEAR,
    goes_on_with_names,
    is_journal,
    is_names,
    people_end,
    whole_names_end,
)
from .people import UNDATED
from .publishers import ABBREVIATED, HOUSE, PRESS

QUOTED = re.compile(
    r"(?:[\u201c\u00ab\u201e]|\"(?=\S))([^\u201c\u201d\"\u00ab\u00bb]{8,400})[\u201d\"\u00bb\u201c]"
    r"|(?<!\w)[\u2018']([^\u2018\u2019']{20,300})[,.?!]?[\u2019'](?!\w)"
)
_WORD = r"\W?[^\W\d_][\w'\u2019-]*"
_LINK = r"(?!(?:and|et|und|y|e|i|de|den|der|van|von|del|della|da|di|dos|la|le|ter|zu)\b|d['\u2019])"
INITIAL = re.compile(
    r"(?<=\b[^\W\d_])\.\s+(?="
    + _LINK
    + r"[a-z]|"
    + _WORD
    + r"(?:\s*:\s|\s+and\s+(?:[a-z]|"
    + _WORD
    + r"\s+"
    + _WORD
    + r"\s+"
    + _WORD
    + r"[\s:])|\s+"
    + _LINK
    # "Lee K. Videos and their", "Lee K. Deep Learning For Cats"; not "K. Lee, A. Roe"
    + r"(?:[a-z\d(]|"
    + _WORD
    + r"(?:[:?!]|\s+"
    + _LINK
    + r"\w[\w'\u2019-]*(?!\.?,)))))"
)
COLON = re.compile(r"[^:]{3,}?(?:\b[^\W\d_]\.|\bal\.?|\(\s*" + YEAR + r"\s*\))\s*:\s+")  # "Smith, J., Roe, B.: A title"
# "Jane Smith. 2020. ", "Smith, J. (2020). "
DATED = re.compile(
    r"([^():\d]{3,}?)[.,;]\s*" + YEAR + r"[.:]\s+|([^():]{3,}?)\(\s*" + YEAR + r"[^()]{0,20}\)\s*[.,:]?\s*"
)
# what stands between the people and the title: a stop, a year
BEHIND = re.compile(
    rf"(?:\s*,?\s*\(?\b(?:eds?|editors?|hrsg|dir|red|ред)\b\.?\)?)?(?:\s*[,.]?\s*\(?\s*\b{YEAR}(?:,?\s*{MONTH}\b\.?(?:\s*\d{{1,2}})?)?\s*\)?\s*[.,:;]?\s*|\s*[,.]?\s*\((?:{UNDATED})\)\s*[.,:;]?\s*|\s*[.,:;]\s*|\s+)",
    re.I,
)
# what is no part of a title
BESIDE = re.compile(
    r",\s+(?=[Ii]n:?\s+(?:Proc|[A-Z0-9])|[Vv]ol(?:ume|\.)?\s*\d+\s+of\s+[A-Z]|(?:Proceedings|Proc\."
    r"|Transactions)\s|(?:doi|DOI)\b|(?:\d+(?:st|nd|rd|th)|first|second|third|fourth|fifth|sixth|seventh|eighth"
    r"|ninth|tenth|rev(?:ised)?\.?)\s+[Ee]d)|\s+(?=https?://|arXiv)|\u201d(?=\s)"
)
# the words are parted for sure, or capitals in a row could be cut in a million ways
LAST = re.compile(r"[,;]\s+((?:(?:[A-Z][\w.&'\u2019-]*|of|and|the|for)(?:\s+|$))+)$")
TAIL = re.compile(
    r"(?:[,.;]?\s*(?:\(?\b"
    + YEAR
    + r"\b\)?|\b(?:vol(?:ume|\.)?|no\.|pp?\.)\s*\d+\S*|\[[^\]]*\]|\((?:\d+(?:st|nd|rd|th)|rev(?:ised)?|first|second"
    r"|third)\s+ed[^)]*\)|\b" + MONTH + r"\b\.?(?:\s+\d{1,2})?))+\s*[.,]*$",
    re.I,
)
LATEX = re.compile(r"\\[\"'`^~=.uvHcdbkr](?:\s*\{(\w)\}|(?<=[\"'`^~=.])(\w))")  # "Sch\\"olkopf", as BibTeX has it
# in a title in small letters only names have a capital: it has ended, or a journal, a series or a publisher follows
NEW_PIECE = re.compile(
    r",\s+(?=[A-Z](?![IVX]*\b)|(?:to appear|in press|preprint|submitted|accepted|unpublished|forthcoming)\b)"
)


def goes_on(piece: str) -> bool:
    """Whether what stands behind a question mark is still the title: "Forgery? Investigating Replication in Models"."""
    said = WORD.findall(piece)
    return (
        len(said) > 2
        and not PLACE.match(piece)
        and not re.search(r"\d", piece)
        and (
            sum(word.islower() and word not in ("of", "and", "the", "for", "in") for word in said) > 0
            or len(said) > 4
            or said[0] in ("A", "An", "On", "How", "What", "Why", "Towards", "Toward")
        )
    )


def title_at(entry: str) -> tuple[int, int] | None:
    """Where the title of a reference stands, as far as its form tells: in quotation marks; or behind the authors, or
    the year behind them, up to the next stop, or the journal. None where there is none, as in "O. Virtanen, Agron. 3,
    44-50 (1999)"."""
    quoted = QUOTED.search(entry)
    if quoted and len(WORD.findall(quoted[1] or quoted[2])) >= 2:
        n = 1 if quoted[1] else 2
        end = quotes_end(entry, quoted.start(n)) if n == 1 else quoted.end(n)
        return quoted.start(n), quoted.start(n) + len(entry[quoted.start(n) : end].rstrip(" ,."))
    lead = re.match(r"\s*(?:\[[^\]]{1,20}\]|\(?\d{1,3}[.)])\s+", entry)
    begin = start = listed = lead.end() if lead else 0
    people = people_end(entry, begin)
    colon, dated, behind = (
        COLON.match(entry, begin),
        DATED.match(entry, begin),
        BEHIND.match(entry, people) if people else None,
    )
    if (
        behind
        and (entry[people - 1] == "." or behind.group().strip() or entry[:people].endswith("others"))
        and not (behind.group().strip() in ("", ",") and goes_on_with_names(entry, behind.end()))
    ):
        start = behind.end()
        # "J. Roe, Bo Lee, A title"
        if behind.group().strip() == "," and (after := whole_names_end(entry, start)) > start:
            start = listed = after
    elif colon and is_names(colon[0].rstrip(": ")):
        start = colon.end()
    elif (
        dated
        and is_names(dated[1] or dated[2])
        and not re.search(r"\.\s+[^.]*\b(?!" + _LINK[3:-1] + r")[a-z]{3,}[^.]*$", dated[1] or dated[2])
    ):
        start = dated.end()
    else:
        for after, before, stops in sorted(
            {(m.end(), m.start(), one is STOP) for one in (STOP, INITIAL) for m in one.finditer(entry, begin)}
        ):
            if not is_names(entry[start : before + 1], start == begin):
                break
            if stops or not goes_on_with_names(entry, after):  # "Ann F. Lee Roe and Bo Fox. A title"
                start = after
        start = start if start > begin else (listed := whole_names_end(entry, begin))
    ends = sorted(
        (m.start() + (m[0][0] in "?!"), m.end(), m[0][0] in "?!" and "." not in m[0])
        for one in (STOP, INITIAL)
        for m in one.finditer(entry, start + 3)
    ) + [(len(entry), len(entry), False)]
    end = next(
        (
            a
            for n, (a, b, asks) in enumerate(ends)
            if not (asks and n + 1 < len(ends) and goes_on(entry[b : ends[n + 1][0]]))
        ),
        len(entry),
    )
    inside = BESIDE.search(entry, start, end)
    end = inside.start() if inside else end
    end = piece.start() if listed > begin and (piece := NEW_PIECE.search(entry, start, end)) else end
    # "flows J. Stat. Phys. 133 435-47"
    place = next(
        (
            m.start()
            for m in re.finditer(rf",\s+|(?<=[a-z])\s+(?=(?:{ABBREVIATED})\.)", entry[start : end + 1])
            if is_journal(entry, start + m.end())
        ),
        None,
    )
    said = TAIL.sub("", entry[start : start + place if place else end]).rstrip(" .,;:")
    # "Boats, Oslo University Press", "Boats (Oslo University Press, 2001)"
    while (last := LAST.search(said) or re.search(r"\s+\(([^()]{3,90})\)?$", said)) and (
        PRESS.search(last[1]) or HOUSE.search(last[1])
    ):
        said = said[: last.start()]
    if (
        sum(len(word) > 1 for word in WORD.findall(said)) < 2
        and not (len(said) > 6 and said[:1].isupper())
        or NO_TITLE.match(said)
        or is_journal(entry, start)
        or is_place(said)
        or len(said) < 30
        and re.search(r"\bet\.? al$", said)
    ):
        return None
    return start, start + len(said)


def quotes_end(entry: str, begin: int) -> int:
    """Where the quotation marks close that have opened before `begin`, those of a word inside left out: "The meaning of
    "likely" in talk"."""
    marks = [m.start() for m in re.finditer('[\u201c\u201d"\u00ab\u00bb]', entry[begin : begin + 400])]

    def opens(at):
        return entry[begin + at - 1].isspace() and at + 1 < len(entry) - begin and not entry[begin + at + 1].isspace()

    inside = 0
    for at in marks:
        if at and opens(at):
            inside += 1
        elif not inside:
            return begin + at
        else:
            inside -= 1
    return begin + next((at for at in marks if at > 7), 0)


def is_place(piece: str) -> bool:
    """Whether a piece is a journal with its numbers: "Agron. 3, 44-50 (1999)", "Biology of ponds 9, e56038"."""
    said = WORD.findall(piece)
    return (
        sum(word.isdigit() for word in said) >= 2
        and not any(word.islower() and len(word) > 3 for word in said)
        or bool(re.fullmatch(r"[^\d,.:;]{2,70},?\s\d{1,4},\s*[a-z]{0,6}\d+", piece))
    )


def title_in(entry: str) -> str:
    """The words of the title that a reference gives; "" where there is none."""
    entry = LATEX.sub(r"\1\2", entry)
    at = title_at(entry)
    return " ".join(WORD.findall(entry[slice(*at)])[:30]) if at else ""
