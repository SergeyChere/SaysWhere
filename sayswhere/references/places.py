# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Where a reference says that its work stands: journal, year, volume, page."""

from __future__ import annotations

import re

from ..text import MONTH
from .beginnings import YEAR, people_end
from .publishers import ARCHIVE
from .titles import title_at, title_in

# The journals of astronomy, as its papers write them and as the services do.
SHORT_NAMES = dict(
    pair.split("=")
    for pair in (
        "AJ=The Astronomical Journal;ApJ=The Astrophysical Journal;ApJL=The Astrophysical Journal "
        "Letters;ApJS=The Astrophysical Journal Supplement Series;A&A=Astronomy & Astrophysics;"
        "A&AS=Astronomy and Astrophysics Supplement Series;A&ARv=The Astronomy and Astrophysics Review;A&A "
        "Rv=The Astronomy and Astrophysics Review;ARA&A=Annual Review of Astronomy and Astrophysics;"
        "MNRAS=Monthly Notices of the Royal Astronomical Society;QJRAS=Quarterly Journal of the Royal "
        "Astronomical Society;PASP=Publications of the Astronomical Society of the Pacific;"
        "PASJ=Publications of the Astronomical Society of Japan;PASA=Publications of the Astronomical Society of "
        "Australia;AcA=Acta Astronomica;RMxAA=Revista Mexicana de Astronomia y Astrofisica;"
        "NatAs=Nature Astronomy;Natur=Nature;Sci=Science;SSRv=Space Science Reviews;Ap&SS=Astrophysics and Space "
        "Science;NewA=New Astronomy;NewAR=New Astronomy Reviews;AN=Astronomische Nachrichten;"
        "JCAP=Journal of Cosmology and Astroparticle Physics;JHEP=Journal of High Energy Physics;SoPh=Solar "
        "Physics;RNAAS=Research Notes of the AAS;RAA=Research in Astronomy and Astrophysics;"
        "OJAp=The Open Journal of Astrophysics;PhRvL=Physical Review Letters;PhRvD=Physical Review D;PhR=Physics "
        "Reports;Icar=Icarus;PNAS=Proceedings of the National Academy of Sciences"
    ).split(";")
)
SHORTENED = re.compile(
    r"(?<![\w&.])(" + "|".join(sorted(map(re.escape, SHORT_NAMES), key=len, reverse=True)) + r")(?![\w&])"
)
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


def years_in(text: str) -> list[int]:
    """The years that stand in a text, and may be pages; the beginning of a number of arXiv, "2008.02187", is none."""
    return [int(year) for year in re.findall(r"(?<![\d./])(?:1[4-9]|20)\d\d(?!\d|\.\d{4})", text)]


def year_in(entry: str) -> int:
    """The year of a reference that has a title and gives one year, neither in the title nor as a page; else 0."""
    at = title_at(entry)
    said = re.sub(r"\w?\d+\s*[-\u2010-\u2014]+\s*\w?\d+", " ", entry[: at[0]] + " " + entry[at[1] :]) if at else ""
    years = {int(year) for year in re.findall(r"(?<![\w./-])(?:19|20)\d\d(?!\w|\.\d{4})", said)}
    return years.pop() if len(years) == 1 else 0


def journal_in(entry: str) -> tuple[str, int]:
    """What stands behind the title of a reference, up to a number: its journal, if it has one, or a publisher, or a
    place; and its year. A service that knows journals tells which it is (works.Works.has_journal)."""
    at, year = title_at(entry), year_in(entry)
    behind = re.sub(r"^(?:[\W_]|\(?" + YEAR + r"\b)+", "", entry[at[1] :]) if at else ""
    name = VOLUMED.split(behind)[0].strip(' .,:;-\u2013\u2014"\u201d\u2019')
    return (
        (name, year)
        if year
        and 2 < len(name) <= 120
        and not NO_JOURNAL.match(behind[: len(name) + 4])
        and not re.search(ARCHIVE, name, re.I)
        else ("", 0)
    )


def place_in(entry: str) -> tuple[str, int]:
    """The volume and the first page that a reference gives behind the name of its journal, or the number of the paper,
    "026501"; "" and 0 for what it does not say."""
    name, year = journal_in(entry)
    behind = (
        re.split(
            r"\b(?:doi|https?|PMID|arXiv)\b", entry[title_at(entry)[1] :].partition(name)[2], maxsplit=1, flags=re.I
        )[0]
        if name
        else ""
    )
    said = re.sub(
        rf"\(?\b{year}\b\)?(?!\s*[-\u2010-\u2014]+\s*\d)(?:\s*{MONTH}\b\.?(?:\s*\d{{1,2}}\b)?)?|\b{MONTH}\b\.?\s*\d{{0,2}}(?=\W+{year}\b)",
        " ",
        behind,
    )
    pages = (
        [*re.finditer(r"(?<![\w.(])[A-Za-z]?([1-9]\d{0,5})\s*[-\u2010-\u2014]+\s*[A-Za-z]?\d{1,6}\b(?!\s*\))", said)]
        or [
            *re.finditer(
                r"(?::|,|\bpp?\.?)\s*[A-Za-z]?(?:0+(?=\d{4}))?([1-9]\d{0,5})\b(?!\s*(?:\(|pages\b|,\s*[Aa]rt))", said
            )
        ]
        or [re.search(r"(?<=\d)\s+[A-Z]?(?:0+(?=\d{4}))?([1-9]\d{1,5})\W*$", said)]
    )[-1]
    volume = re.search(r"\b[1-9]\d{0,3}\b", said[: pages.start()] if pages else said)
    return (volume[0], int(pages[1]) if pages else 0) if volume else ("", 0)


def in_full(entry: str) -> str:
    """A reference that gives no title, with the name of its journal written out where astronomers shorten it to
    letters: "A&A, 641, A6"."""
    at = people_end(entry, 0)
    return entry if title_in(entry) else entry[:at] + SHORTENED.sub(lambda m: SHORT_NAMES[m[1]], entry[at:])


def place_alone(entry: str) -> tuple[str, int, str, int]:
    """The journal, in full, the year, the volume and the first page of a reference that gives no title: "Roe, A. 2023,
    ApJ, 947, 84", "Roe A 2023 Phys. Scr. 5 084" or "A. Roe, Phys. Rep. 5, 12 (2010)"; "" and 0 if it is written
    otherwise."""
    said = in_full(entry)
    dated, closed = DATED_PLACE.search(said), CLOSED_PLACE.match(said, people_end(said, 0))
    year, name, volume, page = (
        dated.groups() if dated else (closed[4], *closed.groups()[:3]) if closed else ("0", "", "", "0")
    )
    return name.strip(" ."), int(year[:4]), volume, int(re.sub(r"\D", "", page))
