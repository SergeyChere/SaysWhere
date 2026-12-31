# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Where a reference says that its work stands: journal, year, volume, page."""

from __future__ import annotations

import re

from ...text import MONTH
from .beginnings import people_end
from .patterns import YEAR
from .publishers import ARCHIVE
from .short_names import written_out
from .titles import title_at, title_in

# a journal, a volume and a page
_PLACED = (
    r"([^\W\d][^\d,;(]{1,90}?)\.?,?\s+(\d{1,4})(?:\s*\(\d+\))?(?:\s*[,:]\s*(?:\d{1,2},\s*)?"
    r"|\s+(?=[A-Za-z]?\d{2}))([A-Za-z]{0,2}\d+)"
)
DATED_PLACE, CLOSED_PLACE = (
    re.compile(rf"\b({YEAR})\)?[.,;:]?\s*{_PLACED}"),
    re.compile(rf"\W*{_PLACED}[^()]{{0,20}}?(?:\(|,\s*)({YEAR})\b"),
)
NO_JOURNAL = re.compile(
    rf"(?:[Ii]n|[Dd]ans|[Ee]n|В)\b:?\s|{MONTH}\b|.*\b(?:[Pp]ress|[Pp]ublish\w*|[Vv]erlag|[Tt]hes[ei]s|[Dd]issertation|[Aa]ccessed|[Rr]etrieved|[Aa]vailable|https?|www|URL|[Oo]nline)\b"
)
# what stands behind the name of a journal
VOLUMED = re.compile(
    r"[\d;(\[]|(?:^|[,.\s])(?:[Vv]ol(?:ume|s)?|[Bb]d|[Nn]o|[Ii]ssue|[Pp]p?|[Aa]rt(?:icle)?|[Dd][Oo][Ii]|https?"
    r"|arXiv)\b[.:]?\s*(?=[\d:]|$)|\s//?\s|\s[-\u2013\u2014]\s"
)
YEARS = re.compile(r"(?<![\d./])(?:1[4-9]|20)\d\d(?!\d|\.\d{4})")
SINGLE_YEAR = re.compile(r"(?<![\w./-])(?:19|20)\d\d(?!\w|\.\d{4})")
NUMBERS_OF_PAGES = re.compile(r"\w?\d+\s*[-\u2010-\u2014]+\s*\w?\d+")
LINKED = re.compile(r"\b(?:doi|https?|PMID|arXiv)\b", re.I)
VOLUME = re.compile(r"\b[1-9]\d{0,3}\b")
# the first page: "5-17", or behind a colon, a comma or "p.", or at the very end
FROM_TO = re.compile(r"(?<![\w.(])[A-Za-z]?([1-9]\d{0,5})\s*[-\u2010-\u2014]+\s*[A-Za-z]?\d{1,6}\b(?!\s*\))")
ONE_PAGE = re.compile(r"(?::|,|\bpp?\.?)\s*[A-Za-z]?(?:0+(?=\d{4}))?([1-9]\d{0,5})\b(?!\s*(?:\(|pages\b|,\s*[Aa]rt))")
AT_THE_END = re.compile(r"(?<=\d)\s+[A-Z]?(?:0+(?=\d{4}))?([1-9]\d{1,5})\W*$")
LONGEST = 120  # letters of the name of a journal


def years_in(text: str) -> list[int]:
    """The years that stand in a text, and may be pages; the beginning of a number of arXiv, "2008.02187", is none."""
    return [int(year) for year in YEARS.findall(text)]


def year_in(entry: str) -> int:
    """The year of a reference that has a title and gives one year, neither in the title nor as a page; else 0."""
    at = title_at(entry)
    said = NUMBERS_OF_PAGES.sub(" ", entry[: at[0]] + " " + entry[at[1] :]) if at else ""
    years = {int(year) for year in SINGLE_YEAR.findall(said)}
    return years.pop() if len(years) == 1 else 0


def journal_in(entry: str) -> tuple[str, int]:
    """What stands behind the title of a reference, up to a number: its journal, if it has one, or a publisher, or a
    place; and its year. A service that knows journals tells which it is."""
    at, year = title_at(entry), year_in(entry)
    if not at or not year:
        return "", 0
    behind = re.sub(r"^(?:[\W_]|\(?" + YEAR + r"\b)+", "", entry[at[1] :])
    name = VOLUMED.split(behind)[0].strip(' .,:;-\u2013\u2014"\u201d\u2019')
    if not 2 < len(name) <= LONGEST or NO_JOURNAL.match(behind[: len(name) + 4]) or re.search(ARCHIVE, name, re.I):
        return "", 0
    return name, year


def place_in(entry: str) -> tuple[str, int]:
    """The volume and the first page that a reference gives behind the name of its journal, or the number of the paper,
    "026501"; "" and 0 for what it does not say."""
    name, year = journal_in(entry)
    if not name:
        return "", 0
    said = _without_date(LINKED.split(entry[title_at(entry)[1] :].partition(name)[2], maxsplit=1)[0], year)
    page = _page(said)
    volume = VOLUME.search(said[: page.start()] if page else said)
    return (volume[0], int(page[1]) if page else 0) if volume else ("", 0)


def _without_date(said: str, year: int) -> str:
    behind_year = rf"\(?\b{year}\b\)?(?!\s*[-\u2010-\u2014]+\s*\d)(?:\s*{MONTH}\b\.?(?:\s*\d{{1,2}}\b)?)?"
    before_year = rf"\b{MONTH}\b\.?\s*\d{{0,2}}(?=\W+{year}\b)"
    return re.sub(f"{behind_year}|{before_year}", " ", said)


def _page(said: str) -> re.Match | None:
    found = [*FROM_TO.finditer(said)] or [*ONE_PAGE.finditer(said)]
    return found[-1] if found else AT_THE_END.search(said)


def in_full(entry: str) -> str:
    """A reference that gives no title, with the name of its journal written out where astronomers shorten it to
    letters: "A&A, 641, A6"."""
    at = people_end(entry, 0)
    return entry if title_in(entry) else entry[:at] + written_out(entry[at:])


def place_alone(entry: str) -> tuple[str, int, str, int]:
    """The journal, in full, the year, the volume and the first page of a reference that gives no title: "Roe, A. 2023,
    ApJ, 947, 84", "Roe A 2023 Phys. Scr. 5 084" or "A. Roe, Phys. Rep. 5, 12 (2010)"; "" and 0 if it is written
    otherwise."""
    said = in_full(entry)
    if dated := DATED_PLACE.search(said):
        year, name, volume, page = dated.groups()
    elif closed := CLOSED_PLACE.match(said, people_end(said, 0)):
        name, volume, page, year = closed.groups()
    else:
        return "", 0, "", 0
    return name.strip(" ."), int(year[:4]), volume, int(re.sub(r"\D", "", page))
