# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""A file as text, with where each of its characters stands: a manuscript, or a paper that it cites, as a PDF, a DOCX or
plain text, of any size. The file stays on the computer.

    reading = read("manuscript.pdf", data)

The text comes out as the parser of citations reads it (citations.py): a paragraph on a line, and after a heading such as
"References" an entry of the list on a line; the footnotes stand apart, after the text.

A PDF is read by PDFium, the reader that browsers use (pypdfium2), character by character in the order the file holds
them, which is the reading order of nearly every PDF, columns included. On top of it: a number of a source set as a
superscript becomes "[12]", and a power becomes "^2" (raised); a letter of mathematics or an emoji, which PDFium gives in
two halves, is one character again; an accent that the file sets beside its letter is put on it; the numbers of lines in a
manuscript's margin and the lines repeated at the top or bottom of the pages go; a word broken at a line's end is joined; a
paragraph that goes on in the next column, on the next page or after a figure is joined; a footnote is taken out of the
text it interrupts; a row of a table is a line of its own, its cells parted by " | ", and what the head of the table says is
kept with it (tables_as_rows). The links that the file has are kept: where in the file each leads, or its address.

A DOCX is a zip of XML, read with the standard library: its footnotes and endnotes, its tables, and what Zotero, Mendeley
and EndNote wrote into the fields of their citations. Anything else is text.

shortcut: a table whose cells the file holds column by column comes out as paragraphs, text set sideways is left out, and a
scanned page gives nothing; a reader of images when manuscripts show the need."""

from __future__ import annotations

import base64
import ctypes
import html
import io
import json
import math
import re
import statistics
import threading
import time
import unicodedata
import zipfile
from collections import Counter
from dataclasses import dataclass, field
from typing import NamedTuple
from xml.etree import ElementTree

MAX_TEXT = 50_000_000  # characters of one document: a very long book; more is refused
EDGE = 0.08  # the share of a page's height, at its top and at its bottom, where running lines stand
ENDS = ".!?:;\u2026\"'\u201d\u00bb)]"  # how a finished paragraph ends
# what a superscript of sources holds: 3 or 3,5 or 7-9; Unicode has a raised minus and no raised dash
CITED = re.compile(r"[\d,;\u2013\u2014\u2212\s-]+")
POWER = re.compile(r"[+\u2212\u2013-]?\d{1,3}")  # what a power holds: 2, 10, -1
# or n, 2n, n-1, 1/2; a, b and c are marks of notes
LETTERS = re.compile(r"[+\u2212\u2013-]?\d{0,2}[dijklmnpqstwxyzDKLMNT](?:[+\u2212\u2013-]\d{1,2})?|\d{1,2}/\d{1,2}")
# lengths of more than a letter, raised to areas and volumes
UNITS = {"cm", "mm", "km", "nm", "dm", "\u00b5m", "μm"}
# a name with a digit in it, a year, a version
NO_BASE = re.compile(r"[^\W\d_]{2}|(?:^|[^\d.])(?!2048)(?:1[6-9]|20)\d\ds?$|^v?\d+\.\d+\.\d+$|^v\d+\.\d+$")
HYPHENS = "-\u2010\u00ad\x02"  # how a word broken at a line's end is marked; PDFium writes the last
RAISED = "\u2070\u00b9\u00b2\u00b3\u2074\u2075\u2076\u2077\u2078\u2079\u207a\u207b\u2071\u207f"
ACCENTS = {
    "\u00a8": "\u0308",
    "\u00b4": "\u0301",
    "`": "\u0300",
    "\u02c6": "\u0302",
    "^": "\u0302",
    "\u02dc": "\u0303",
    "~": "\u0303",
    "\u00b8": "\u0327",
    "\u02c7": "\u030c",
    "\u02d8": "\u0306",
    "\u02da": "\u030a",
    "\u00af": "\u0304",
    "\u02d9": "\u0307",
    "\u02dd": "\u030b",
    "\u02db": "\u0328",
    # some files write an accent as the one that belongs to a letter, and set it beside it none the less
    **{chr(n): chr(n) for n in (*range(0x300, 0x30D), 0x327, 0x328)},
}
# Where LaTeX's fonts are pictures of letters, the file does not say what they are: the ligatures, dashes and quotes
# that
# its encodings keep where other files have no letter.
LATEX = dict(
    zip(
        [*range(0x0B, 0x10), *range(0x1B, 0x20), *range(0x10, 0x17)],
        "\ufb00\ufb01\ufb02\ufb03\ufb04" * 2 + "\u201c\u201d\u201e\u00ab\u00bb\u2013\u2014",
    )
)
# of Word's font of symbols
SYMBOLS = {0xF000 + code: chr(code) for code in range(0x21, 0x7F) if not chr(code).isalpha()}
# the raised and lowered digits of Cambria Math, which Word calls letters of Oriya
SMALL = {0x0B34 + n: sign for n, sign in enumerate("0123456789+\u2212=()")}
PDFIUM = threading.RLock()  # PDFium is not made for several threads at once
# How an entry by author and year begins: "Smith, J.", "Smith JP,", "J. P. Smith," or whatever stands before "(2020)"
AUTHOR = re.compile(
    r"[^\W\d_][\w'\u2019-]+,?\s+(?:[^\W\d_a-z]\.|[A-Z]{1,3}[,.\s]|\()"
    r"|(?:[^\W\d_a-z]\.[ -]?){1,4}\s*[^\W\d_][\w'\u2019-]+(?:[,.]|\s+and\b|\s+[^\W\d_a-z])|"
    r"[^\W\d_](?:[^.:;()]|(?<=\b[A-Z])\.){2,150}?[\s,.]\(?(?:19|20)\d\d[a-z]?\)?[.:,]"
)
# the names that begin an entry, written "Roe, A." or "Anna B. Roe and" or "Roe A,"; and no "MMLU (Roe et al., 2020)"
NAMED = re.compile(
    r"[^\W\d_a-z][\w'\u2019-]+(?:,\s+[^\W\d_a-z][\w.'\u2019-]*(?:[,;.]| [^\W\d_a-z]| and\b)|\s+[A-Z]{1,3}[,.])|"
    r"[^\W\d_a-z][\w.'\u2019-]*(?:\s+[^\W\d_a-z][\w.'\u2019-]*){1,3}(?:,|\.\s| and\b)"
)
FAMILY = re.compile(r"[^\W\d_a-z][\w'\u2019-]+,\s[^\W\d_a-z]\.")  # "Roe, A.", as no journal begins
# what stands for the authors of the entry before: "———. 2017b.", "---. Title", "—, 2005"; a dash before a name is a
# bullet
SAME = re.compile(
    r"[\u2014\u2015\u2e3a\u2e3b_](?:\s?[\u2014\u2015\u2e3a\u2e3b_])+|[\u2013-](?:\s?[\u2013-]){2,}"
    r"|[\u2014\u2015\u2e3a\u2e3b](?=\s?[.,:;(])"
)
DRAWN = re.compile(r"(?:,|and\b)\s")  # what stands behind the dash, where that is no letter but a line that is drawn
HEADING = re.compile(
    r"^\s{0,3}(?:#{1,6}\s*)?(?:\*\*|__)?\s*(?:(?:\d{1,3}|[IVX]{1,5})[.)]?\s+)?"
    r"(?:(?:(?:supplement(?:ary|al)|additional|online|appendix)\s+)?r ?eferences(?: and notes"
    r"| cited)?(?:\s*[\u2013\u2014:(-]\s*(?:supplement\w*|(?:online )?appendix)(?: \w+)?\)?|\s+(?:for|of|in"
    r"|from)\s+(?:the\s+)?(?:supplement\w*|(?:online )?appendix)(?: \w+)?)?|notes and references|reference list"
    r"|list of references|b ?ibliography|works cited|"
    r"literature(?: cited)?|sources|citations|(?:список (?:использованной |цитируемой )?)?литератур[аы]|библиография|"
    r"(?:список (?:использованных )?)?источник(?:и|ов)|(?:список )?літератур[аи]"
    r"|(?:список (?:використаних )?)?джерел(?:а)?)"
    r"\s*:?\s*(?:\*\*|__)?\s*:?\s*$",
    re.I,
)
# [3] a source, 3. a source, or (3) a source; the number may touch its source; and [Smi20] a source
ENTRY = re.compile(r"^\s{0,3}(?:\[(\d{1,3})\]|\(?(\d{1,3})[.)])(?:\s+|(?=[^\W\d_]))(\S.*)$")
# a point of a list may stand before it
LABELLED = re.compile(
    r"^\s{0,3}(?:[\u2022\u25e6\u25aa\u2023\u25cf\u25a0*\u2013\u2014-]\s+)?\[((?=[^\]]*[^\W\d_])[^\]\n]{2,80})\]\s"
    r"+(\S.*)$"
)
# 3 A source, as BMJ and The Lancet print it
BARE = re.compile(r"^\s{0,3}(\d{1,3})\s+((?:[^\W\d_]|[\"'\u2018\u201c]).*)$")
# what comes after a list of references: figures, tables, appendices
LEGEND = re.compile(
    r"^\s*(?:(?:supplementary |extended data )?(?:figures?|fig\.|tables?|appendix|supplement\w*|legends?)\b"
    r"|рисунок|рис\.|таблица|приложение)",
    re.I,
)
# the number of a page, on a line of its own, or between dashes
PAGE = re.compile(r"([\u2013\u2014-]?)\s?(\d{1,5})\s?\1")
# "A PROOFS": so small capitals are written, in the heading of an appendix
APPENDED = re.compile(r"[A-Z](?:\.\d{1,2})*\.?\s+[A-Z][A-Z\s&:-]{5,}$")
NOTE = re.compile(r"^\s*(?:\[(\d{1,3})\]|(\d{1,3})[.)]?(?=\s|[^\W\d_])|([*\u2020\u2021\u00a7\u00b6]{1,3}))\s*")
MAILED = re.compile(r"\W*(?:e-?mail|electronic mail)\b[^:@]{0,20}:", re.I)
CAPTION = re.compile(r"(?:Figure|Fig\.|Table|Scheme|Box|Рисунок|Рис\.|Таблица|Appendix)\s*[A-Z]?\d+\s*[.:|]")
# an address or a DOI at a line's end, and what goes on with it on the next line
CUT_ADDRESS = re.compile(r"(?:https?://|www\.|\b10\.\d{4,9}/)[^\s<>\"\u201c\u201d]*$", re.I)
# a DOI of the largest publisher, "10.1016/j.cp|c.2021.108171", cut anywhere
HALF, OTHER_HALF = re.compile(r"\b10\.1016/j\.[a-z]*$"), re.compile(r"[a-z]*\.(?:19|20)\d\d\.\d")
GOES_ON = re.compile(r"[a-z\d][^\s/._=%&?-]*[/._=%&?-]?[^\s]*\d|[a-z\d]+[/._=%&?-]\S")
BULLET = re.compile(r"[\u2022\u25e6\u25aa\u2023\u25cf\u25a0]\s")  # what begins a point of a list
# and its number, a cell of no table
MARK = re.compile(
    r"(?:[\u2022\u25e6\u25aa\u2023\u25cf\u25a0*\u2013\u2014-]|\(?(?:\d{1,3}|[a-z]|[ivx]{1,4})[.)]|\[\d{1,3}\])", re.I
)
FORMULA_NUMBER = re.compile(r"\(\d+(?:\.\d+)*[a-z]?\)")
MAYBE = "\ue004"  # a hyphen at a line's end inside a word, until the whole document tells whether it is the word's own
# between the cells of a row; around the head of its table, before the row, until the text is whole
CELLS, ROW = " | ", "\ue003"
NOWHERE, ABOVE = -1, -2  # in `at`: a character that the file does not have, and the brackets put around a raised number


class DocumentError(ValueError):
    pass


@dataclass
class Reading:
    """A file as text. Of a PDF, `at` holds for each character of the text the number of its place in `places`, or
    NOWHERE; a place is a page and the left, top, right and bottom of the character in shares of the page."""

    text: str
    end: int = 0  # where the text ends and the footnotes begin
    at: list[int] = field(default_factory=list)
    places: list[tuple] = field(default_factory=list)
    pages: list[tuple[float, float]] = field(default_factory=list)  # the width and the height of each page, in points
    numbers: list[str] = field(default_factory=list)  # the number printed on each page, "" where none is known
    raised: list[tuple[int, int]] = field(default_factory=list)  # where a raised number of sources became "[12]"
    # what the file itself says of a piece of its text, (start, end, what): (page, x, y), where a link leads; an
    # address;
    # or the list of sources that a reference manager wrote into a citation
    links: list[tuple] = field(default_factory=list)
    notes: list[tuple[int, int, str, int]] = field(default_factory=list)  # footnotes: start, end, label, page
    marks: list[tuple[int, int, int]] = field(default_factory=list)  # start, end of a footnote's mark, and which note
    listed: tuple[int, int] | None = None  # where a reference manager's list of references stands
    # a row of a table: its start -> its end, the head of its table
    rows: dict[int, tuple[int, str]] = field(default_factory=dict)

    def rectangles(self, start: int, end: int) -> list[list[float]]:
        """Where a piece of the text stands on the pages: a rectangle a line, [page, left, top, right, bottom]."""
        out: list[list[float]] = []
        for i in self.at[start:end]:
            if i < 0:
                continue
            page, left, top, right, bottom = self.places[i]
            last = out[-1] if out else None
            middle = (top + bottom) / 2
            if (
                last
                and last[0] == page
                and (
                    (last[2] < middle < last[4] or top < (last[2] + last[4]) / 2 < bottom)
                    and left > last[1] - 0.01
                    and left - last[3] < 0.08
                    or abs(left - last[1]) + abs(right - last[3]) < 1e-4
                    and top - 0.05 < last[4]
                    and bottom + 0.05 > last[2]
                )
            ):
                # beside the last one on its line, or under it on a page that is shown turned
                last[1:] = [min(last[1], left), min(last[2], top), max(last[3], right), max(last[4], bottom)]
            else:
                out.append([page, left, top, right, bottom])
        return [[r[0], *(round(v, 5) for v in r[1:])] for r in out]

    def page_of(self, start: int) -> int:
        """The page, from 0, where a piece of the text begins; -1 if the file has none."""
        return next((self.places[i][0] for i in self.at[start:] if i >= 0), -1)


def read(name: str, data: bytes) -> Reading:
    """A file, read: a PDF, a DOCX, or text in UTF-8 or the encoding it seems to be in."""
    if data[:5] == b"%PDF-" or b"%PDF-" in data[:1024]:
        reading = pdf_reading(data)
    elif data[:4] == b"PK\x03\x04":
        reading = docx_reading(data)
    elif b"\x00" in data[:4096] and not data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        raise DocumentError(f"{name}: neither a PDF, a DOCX nor text")
    else:
        reading = plain_reading(data)
    if not reading.text.strip():
        raise DocumentError(f"{name}: no text in it (a scan of pages is a picture, not text)")
    if len(reading.text) > MAX_TEXT:
        raise DocumentError(f"{name}: {len(reading.text):,} characters; the most is {MAX_TEXT:,}")
    return reading


# ---- text ----------------------------------------------------------------------------------------------------------


def decoded(data: bytes) -> str:
    for encoding in ("utf-8-sig", *(["utf-16"] if data[:2] in (b"\xff\xfe", b"\xfe\xff") else []), "cp1251"):
        try:  # shortcut: a text that is not UTF-8 is taken for Windows' Cyrillic; a guesser when others turn up
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def plain_reading(data: bytes) -> Reading:
    text = decoded(data).replace("\r\n", "\n").replace("\r", "\n")
    out, spans, length = [], [], 0
    for piece in filter(None, re.split(f"([{RAISED}]+(?:[,\u2013\u2014-][{RAISED}]+)*)", text)):
        above, piece = piece[0] in RAISED, unicodedata.normalize("NFKC", piece)
        if above:
            piece = raised("".join(out)[-60:], piece)
            if piece.startswith("["):
                spans.append((length, length + len(piece)))
        out.append(piece)
        length += len(piece)
    return Reading("".join(out), end=length, raised=spans)


# ---- raised numbers ------------------------------------------------------------------------------------------------


def power_follows(before: str) -> bool:
    """Whether a raised number right after this text is a power and not the number of a source: after a number (10 to
    the 9th, x1 squared), though not where its digits are part of a name ("COVID-19", "CP2K"), a year or a version
    ("v2.0"); after a letter that stands alone or is set as mathematics (n, x, R), after a unit of length (cm), and
    after a bracket that closes a formula rather than words: (n - 1) squared, but not (2019), (see below) or (AI)."""
    if not before or before[-1].isspace():
        return False
    # a letter with a hat is a letter
    last = before.rstrip("\u0300\u0301\u0302\u0303\u0304\u0307\u0308\u20d7")[-1:] or " "
    if "\U0001d400" <= last <= "\U0001d7ff":
        return True
    word = re.search(r"[^\s()\[\]/=+*,;\u00d7\u00b7]*$", before).group()
    if last.isdecimal() or re.search(r"\d[^\W\d_]$", word):
        return not NO_BASE.search(word)
    if last.isalpha():
        letters = re.search(r"[^\W\d_]+$", before).group()
        # but not "binary_c", nor "Eaton's"
        return letters in UNITS or len(letters) == 1 and not re.search(r"[^\W\d_]{2}\w*_|['\u2019]", word)
    if last in ")|":
        opening = before.rfind("(|"[")|".index(last)], 0, len(before) - 1)
        inside = before[opening + 1 : -1] if opening >= 0 else ""
        return bool(re.search(r"[^\W\d_]|[+\u2212\u00b7\u00d7/=<>-]", inside)) and not re.search(
            r"[^\W\d_]{3,}|^\w*[A-Z]\w*[A-Z]\w*$", inside
        )
    return False


def raised(before: str, text: str, after: str = "") -> str:
    """A run of raised characters as text, after what stands before it: a power becomes "^2" or "^(n-1)" (a number with
    a sign is one wherever it stands, and so is one before a sign), the numbers of sources become "[12]", anything else
    stays as it is."""
    # ten to the 4th or 5th
    tens = re.search(r"(?<![\w.])10$", before) and re.fullmatch(r"\d{1,2}\s?[\u2212\u2013-]\s?\d{1,2}", text)
    if (
        tens
        or POWER.fullmatch(text)
        and (
            not text[0].isdecimal()
            or after[:1] in tuple("=+\u2212\u00d7\u00b1<>\u2264\u2265/\u221d\u223c\u2248")
            or power_follows(before)
        )
        or LETTERS.fullmatch(text)
        and power_follows(before)
    ):
        text = text.replace("\u2212", "-").replace("\u2013", "-")
        return f"^{text}" if re.fullmatch(r"-?\w+", text) else f"^({text})"
    return f"[{text}]" if any(ch.isdecimal() for ch in text) and CITED.fullmatch(text) else text


# ---- PDF -----------------------------------------------------------------------------------------------------------


class Char(NamedTuple):
    text: str
    size: float
    base: float
    left: float
    right: float
    place: int


class Line(NamedTuple):
    left: float
    right: float
    base: float  # the height on the page, 0 at its bottom, 1 at its top
    size: float
    text: str
    at: list
    apart: dict  # the numbers that stand apart at its ends: side -> (number, its edges, where the rest ends, the rest)


def apart(real: list[Char]) -> dict[str, tuple]:
    """The numbers that stand apart at the ends of a line on the page, wherever the file has them, as a margin's line
    numbers do: for "left" and "right", the number, its two edges, where the text beside it begins or ends, and its
    digits."""
    out = {}
    for side, line, space in (
        ("left", sorted(real, key=lambda c: c.left), 0.4),
        ("right", sorted(real, key=lambda c: -c.right), 0.6),
    ):
        # to the next character
        inward = (lambda a, b: b.left - a.right) if side == "left" else (lambda a, b: a.left - b.right)
        run = []
        for c in line:
            if c.text.isdecimal() and (not run or -0.3 * c.size < inward(run[-1], c) < 0.5 * c.size):
                run.append(c)
                continue
            if 0 < len(run) < 5 and inward(run[-1], c) > space * c.size:
                digits = run if side == "left" else run[::-1]
                number = int("".join(d.text for d in digits))
                out[side] = (number, digits[0].left, digits[-1].right, c.left if side == "left" else c.right, digits)
            break
    return out


def without_line_numbers(pages: list[list[Line]]) -> list[list[Line]]:
    """The lines without the numbers that a manuscript has in its margins, when they come glued to the text: numbers
    one under another, growing (they may begin anew on each page), outside the block of the text, where no line of it
    begins or ends. The numbers of a list of references, which may stand apart as well, are no margin's: they stand
    in the block, and beside no text before the list nor beside its heading."""
    lines = {(i, j): line for i, page in enumerate(pages) for j, line in enumerate(page)}
    freed = set()  # the lines whose number at the left is gone
    for side in ("left", "right"):
        marked = {at: line.apart[side] for at, line in lines.items() if side in line.apart}
        flush = {
            tuple(at for at, m in marked.items() if abs(m[k] - edge) < 2)  # by their left edges, or by the right
            for k in (1, 2)
            for edge in {round(m[k]) for m in marked.values()}
        }
        for group in sorted(flush, key=len, reverse=True):
            column = {at: marked[at] for at in group if at in marked}
            numbers = [m[0] for m in column.values()]
            growing = sum(1 for one, other in zip(numbers, numbers[1:]) if 1 <= other - one <= 50)
            if len(column) < 5 or growing < 0.85 * (len(column) - 1):
                continue
            low, high = min(m[1] for m in column.values()), max(m[2] for m in column.values())
            inside = sum(
                1
                for at, line in lines.items()
                if at not in column
                and (low - 40 < line.left < high if side == "left" else low < line.right < high + 40)
            )
            # without the number
            rest = {at: lines[at].apart["both"] if at in freed else m[4] for at, m in column.items()}
            heading = max(
                (at for at, line in lines.items() if HEADING.match(rest[at][0] if at in rest else line.text)),
                default=(len(pages), 0),
            )
            before = [at for at in lines if at < heading]
            if inside > 0.2 * len(column) or (
                heading not in column and sum(1 for at in before if at in column) <= 0.04 * len(before)
            ):
                continue
            for at in column:
                line, ends = lines[at], marked.pop(at)[3]
                lines[at] = line._replace(**{side: ends}, text=rest[at][0], at=rest[at][1])
                if side == "left" and "right" in line.apart:
                    freed.add(at)
    return [[lines[i, j] for j in range(len(page))] for i, page in enumerate(pages)]


def written(line: list, main: float, base: float) -> tuple[str, list[int]]:
    """The characters of a line as text, with the place of each: a run of small raised digits is the numbers of sources
    and becomes "[12]", or a power and becomes "^2" (raised); a lowered one, as in CO2, stays where it is."""
    out: list[tuple[str, int]] = []
    run: list[tuple[str, int]] = []
    said, broken = "", False  # what stands before, as the file writes it: a letter of mathematics tells a power

    def end_run(after: str = "") -> None:
        nonlocal said
        text = "".join(c for c, _ in run)
        inside = run[: len(text.rstrip())]
        if inside:
            mark = raised(said, text.rstrip(), after)
            if mark.startswith("^"):
                kept = [(c, i) for c, (_, i) in zip(mark[1:].strip("()"), inside)]
                inside = [("^", NOWHERE), *([("(", NOWHERE), *kept, (")", NOWHERE)] if mark[1] == "(" else kept)]
            elif len(mark) > len(inside):
                inside = [("[", ABOVE), *inside, ("]", ABOVE)]
            out.extend(inside)
            if len(text) > len(text.rstrip()):
                out.append((" ", NOWHERE))
            said += mark
        run.clear()

    for c in line:
        if c is None:
            broken = True
        elif c.text.strip() and ((c.size < 0.9 * main and c.base - base > 0.15 * main) or c.text in RAISED):
            run += [(ch, c.place) for ch in unicodedata.normalize("NFKC", c.text)]
            broken = False  # a raised number stands right after its word
        elif run and not c.text.strip():
            run.append((" ", NOWHERE))
        else:
            closes = bool(run) and c.text in ".,;:)]"  # a mark right after a raised number stands next to it
            end_run(c.text)
            if broken and not closes:
                out.append((" ", NOWHERE))
                said += " "
            out += [(ch, c.place) for ch in unicodedata.normalize("NFKC", c.text)]
            said += c.text
            broken = False
    end_run()
    text: list[str] = []
    at: list[int] = []
    for ch, i in out:  # one space in a row, none at the ends
        if not ch.isspace():
            text.append(ch)
            at.append(i)
        elif text and text[-1] != " ":
            text.append(" ")
            at.append(NOWHERE)
    if text and text[-1] == " ":
        text.pop()
        at.pop()
    return "".join(text), at


def accented(line: list) -> list:
    """The line with an accent that the file sets beside its letter put on it: LaTeX's older fonts have no letter with
    an accent, and "Muller" with its two dots comes as the dots and the u under them, near one another or not. An i
    without its dot waits for the accent that stands before it."""
    out = list(line)
    for k, mark in enumerate(line):
        if mark is None or mark.text not in ACCENTS:
            continue
        middle = (mark.left + mark.right) / 2
        under = [
            n
            for n, c in enumerate(out)
            if c is not None
            and len(c.text) == 1
            and c.text.isalpha()
            and c.text not in ACCENTS
            and (
                c.left < mark.right
                and mark.left < c.right
                or c.text == "ı"
                and n == k + 1
                and c.left - mark.right < 0.3 * c.size
            )
        ]
        for n in sorted(under, key=lambda n: abs((out[n].left + out[n].right) / 2 - middle))[:1]:
            whole = unicodedata.normalize("NFC", ("i" if out[n].text == "ı" else out[n].text) + ACCENTS[mark.text])
            if len(whole) == 1:
                out[n], out[k] = out[n]._replace(text=whole), mark._replace(text="")
                # PDFium parts the letters around an accent that it finds out of its place
                for side in (k - 1, k + 1):
                    if (
                        0 <= side < len(out)
                        and out[side] is not None
                        and out[side].place == NOWHERE
                        and not out[side].text.strip()
                    ):
                        out[side] = out[side]._replace(text="")
    return [c for c in out if c is None or c.text]


def page_lines(textpage, raw, number: int, frame, height: float, places: list) -> list[Line]:
    """The lines of a PDF's page, in the file's order. The place of each character goes into `places`, in shares of the
    page as it is shown (`frame`), as high as its line."""
    x, y, left, right, bottom, top = (ctypes.c_double() for _ in range(6))
    matrix = raw.FS_MATRIX()
    lines: list[Line] = []
    line: list = []  # its characters; None is PDFium's break

    def close() -> None:
        whole = accented(line)
        real = [c for c in whole if c is not None and c.text.strip()]
        # PDFium marks a word broken at the line's end so; anywhere else it is a sign that the file does not name
        whole = [c._replace(text=" ") if c is not None and c.text == "\x02" and c is not real[-1] else c for c in whole]
        if real:
            main = Counter(round(c.size, 1) for c in real).most_common(1)[0][0]
            base = Counter(round(c.base, 1) for c in real if round(c.size, 1) == main).most_common(1)[0][0]
            text, at = written(whole, main, base)
            if text:
                own = apart(real)
                digits = {side: {d.place for d in number[4]} for side, number in own.items()}

                def without(gone):
                    return written([c for c in whole if c is None or c.place not in gone], main, base)

                numbers = {side: (*number[:4], without(digits[side])) for side, number in own.items()}
                if len(own) == 2:
                    numbers["both"] = without(digits["left"] | digits["right"])
                lines.append(
                    Line(min(c.left for c in real), max(c.right for c in real), base / height, main, text, at, numbers)
                )
        line.clear()

    count, second = raw.FPDFText_CountChars(textpage), False
    for i in range(count):
        if second:  # taken with the half before it
            second = False
            continue
        code = raw.FPDFText_GetUnicode(textpage, i)
        if 0xD800 <= code < 0xDC00 and i + 1 < count and 0xDC00 <= raw.FPDFText_GetUnicode(textpage, i + 1) < 0xE000:
            # PDFium counts in halves: a mathematical letter or an emoji, beyond Unicode's first plane, comes as two
            code = 0x10000 + ((code - 0xD800) << 10) + raw.FPDFText_GetUnicode(textpage, i + 1) - 0xDC00
            second = True
        character = chr(code) if not 0xD800 <= code < 0xE000 else "\ufffd"
        if raw.FPDFText_IsGenerated(textpage, i) == 1:
            if line:
                line.append(None if character in "\r\n" else Char(" ", 0.0, 0.0, 0.0, 0.0, NOWHERE))
            continue
        if code != 2 and unicodedata.category(character) in ("Cc", "Co"):  # a letter that the file does not name
            character = LATEX.get(code) or SYMBOLS.get(code) or " "
        # nobody writes Oriya there
        elif code in SMALL and not any(0x0B05 <= raw.FPDFText_GetUnicode(textpage, n) < 0x0B34 for n in range(count)):
            character = SMALL[code]
        size = raw.FPDFText_GetFontSize(textpage, i)
        if raw.FPDFText_GetMatrix(textpage, i, ctypes.byref(matrix)):
            across, up = math.hypot(matrix.a, matrix.b), math.hypot(matrix.c, matrix.d)
            if abs(matrix.b) > 0.1 * across:  # set sideways: a stamp in the margin, a table turned round
                continue
            size *= up or 1.0
        raw.FPDFText_GetCharOrigin(textpage, i, ctypes.byref(x), ctypes.byref(y))
        raw.FPDFText_GetCharBox(
            textpage, i, ctypes.byref(left), ctypes.byref(right), ctypes.byref(bottom), ctypes.byref(top)
        )
        first, last = (
            next((c for c in way if c is not None and c.text.strip()), None) for way in (line, reversed(line))
        )
        if (
            first is not None
            and character.strip()
            and (
                abs(y.value - first.base) > 0.6 * max(size, first.size)
                or left.value < first.left - 3 * first.size
                or abs(y.value - first.base) > 0.3 * first.size
                and left.value < first.left + size
                and last.left > first.left + 5 * size
            )
        ):
            close()  # another line: lower, higher, or back at the left; a small one may stand close under a large one
        place = NOWHERE
        if character.strip():
            place = len(places)
            places.append((number, *frame(left.value, y.value + 0.78 * size, right.value, y.value - 0.22 * size)))
        line.append(Char(character, size, y.value, left.value, right.value, place))
    close()
    return lines


def frame_of(page, raw):
    """How a page's own coordinates become shares of the page as it is shown, whatever its edges and its rotation."""
    whole = 1_000_000
    x, y = ctypes.c_int(), ctypes.c_int()
    points = []
    for a, b in ((0.0, 0.0), (1000.0, 0.0), (0.0, 1000.0)):
        raw.FPDF_PageToDevice(page, 0, 0, whole, whole, 0, a, b, ctypes.byref(x), ctypes.byref(y))
        points.append((x.value / whole, y.value / whole))
    (e, f), (ax, ay), (bx, by) = points
    ax, ay, bx, by = (ax - e) / 1000, (ay - f) / 1000, (bx - e) / 1000, (by - f) / 1000

    def frame(left: float, top: float, right: float, bottom: float) -> tuple:
        u = sorted((left * ax + top * bx + e, right * ax + bottom * bx + e))
        v = sorted((left * ay + top * by + f, right * ay + bottom * by + f))
        return u[0], v[0], u[1], v[1]

    return frame


def page_links(pdf, page, raw, frame) -> list[tuple]:
    """The links of a page: the rectangle of each, in shares of the page, and where it leads: (page, x, y) in the file,
    x or y None where the file does not say, or an address."""
    out, position, link = [], ctypes.c_int(0), raw.FPDF_LINK()
    has = [ctypes.c_int() for _ in range(3)]
    x, y, zoom = (ctypes.c_float() for _ in range(3))
    while raw.FPDFLink_Enumerate(page, ctypes.byref(position), ctypes.byref(link)):
        box = raw.FS_RECTF()
        if not raw.FPDFLink_GetAnnotRect(link, ctypes.byref(box)):
            continue
        where = frame(box.left, box.top, box.right, box.bottom)
        target = raw.FPDFLink_GetDest(pdf, link)
        action = raw.FPDFLink_GetAction(link)
        if not target and action:
            size = raw.FPDFAction_GetURIPath(pdf, action, None, 0)
            if size > 1:
                buffer = ctypes.create_string_buffer(size)
                raw.FPDFAction_GetURIPath(pdf, action, buffer, size)
                address = buffer.value.decode("utf-8", "replace").strip()
                if address.startswith(("http://", "https://")):
                    out.append((where, address))
                continue
            target = raw.FPDFAction_GetDest(pdf, action)
        to = raw.FPDFDest_GetDestPageIndex(pdf, target) if target else -1
        if to >= 0:
            known = raw.FPDFDest_GetLocationInPage(target, *map(ctypes.byref, (*has, x, y, zoom)))
            out.append(
                (where, (to, x.value if known and has[0].value else None, y.value if known and has[1].value else None))
            )
    return out


def joined(first: tuple[str, list], line: tuple[str, list]) -> tuple[str, list]:
    """A line added to its paragraph; a word broken at a line's end is whole again, but for its hyphen (settled)."""
    text, at = first
    if not text:
        return line
    if (
        (text[-1] in HYPHENS or text[-1] in "/_=&?%" and GOES_ON.match(line[0]))
        and CUT_ADDRESS.search(text[-300:])
        or HALF.search(text[-40:])
        and OTHER_HALF.match(line[0])
    ):
        # a hyphen of an address is its own
        return (text[:-1] + "-" if text[-1] in HYPHENS else text) + line[0], at + line[1]
    if text[-1:] in HYPHENS and len(text) > 1 and text[-2].isalpha() and line[0][:1].isalnum():
        if line[0][0].islower():
            text = text[:-1] + (MAYBE if not text[-2].isupper() else "-")  # NP-complete
        elif text[-1] != "-":  # a name of two parts, or a letter and a number: Addison-Wesley, COVID-19
            text = text[:-1] + "-"
    # a range of pages, 11-19, goes on
    elif not (text[-1:] in "-\u2013" and text[-2:-1].isdecimal() and line[0][:1].isdecimal()):
        text, at = text + " ", at + [NOWHERE]
    return text + line[0], at + line[1]


def settled(text: str, at: list, parted: Counter, whole: Counter) -> tuple[str, list]:
    """The hyphens at the ends of lines: one belongs to its word if the document writes the word with it more often than
    without it, inside its lines; or if the word has another hyphen beside it, "individual-|participant-data", and the
    document never writes the two parts as one. Any other has only broken the word."""
    if MAYBE not in text:
        return text, at
    gone = set()
    for i in (m.start() for m in re.finditer(MAYBE, text)):
        one, two = (
            re.search(r"[^\W\d_]*$", text[:i]).group().lower(),
            re.match(r"[^\W\d_]*", text[i + 1 :]).group().lower(),
        )
        longer = re.search(rf"[{HYPHENS}][^\W\d_]*$", text[:i]) or re.match(rf"[^\W\d_]*[{HYPHENS}]", text[i + 1 :])
        if parted[f"{one}-{two}"] <= whole[one + two] and (whole[one + two] or not longer):
            gone.add(i)
    return "".join("-" if letter == MAYBE else letter for i, letter in enumerate(text) if i not in gone), [
        place for i, place in enumerate(at) if i not in gone
    ]


def footnotes(lines: list[Line], body: float, last: int | None = None) -> tuple[list[Line], list[tuple[str, tuple]]]:
    """A page's lines without its footnotes, and the footnotes, each with its label: lines smaller than the text's at
    the foot of a column, the first of them beginning with a mark. A number in brackets of the file's own begins an
    entry of a list and no footnote, and neither does a number with which a line of a paragraph happens to begin. Beside
    a list, whose entries look much the same, only the footnote after the `last` one counts, or one in smaller letters
    than the list."""
    rest: list[Line] = []
    notes: list[tuple[str, tuple]] = []
    i = 0
    while i < len(lines):
        first = lines[i]
        mark = NOTE.match(first.text)
        if mark and (
            mark[1]
            and first.at[0] != ABOVE
            or last is not None
            and (first.at[0] != ABOVE or mark[1] != str(last + 1) and first.size > 0.95 * lines[1].size)
        ):
            mark = None
        if (
            mark
            and mark[2]
            and i
            and lines[i - 1].text[-1:] not in ENDS
            and abs(lines[i - 1].size - first.size) < 0.05 * first.size
            and abs(lines[i - 1].left - first.left) < 40
        ):
            steps = [
                one.base - two.base
                for one, two in (
                    *zip(lines[i : i + 1], lines[i + 1 : i + 2]),
                    *zip(lines[max(0, i - 2) : i - 1], lines[i - 1 : i]),
                )
            ]
            if 0 < lines[i - 1].base - first.base < 1.3 * next((step for step in steps if step > 0), 0.0):
                # a paragraph in small type goes on: "this takes 12 minutes, about | 6 seconds for every bird"
                mark = None
        j = i + 1
        while j < len(lines) and lines[j].size < 0.95 * body and lines[j].base < lines[j - 1].base + 0.002:
            j += 1
        under = [
            l
            for l in lines[j:]
            if l.base < first.base and l.left < first.right and l.right > first.left and l.size >= 0.95 * body
        ]
        if mark and first.size < 0.95 * body and first.base < 0.5 and not under and len(first.text) > mark.end():
            for line in lines[i:j]:
                mark = NOTE.match(line.text)
                label = next(filter(None, mark.groups()), "") if mark else ""
                if (
                    label
                    and len(line.text) > mark.end()
                    and (
                        line is first
                        or not label.isdecimal()
                        or not notes[-1][0].isdecimal()
                        or int(label) == int(notes[-1][0]) + 1
                    )
                ):
                    notes.append((label, (line.text[mark.end() :], line.at[mark.end() :])))
                else:
                    notes[-1] = (notes[-1][0], joined(notes[-1][1], (line.text, line.at)))
            i = j
        else:
            rest.append(first)
            i += 1
    return rest, notes


def without_lone_numbers(lines: list[Line], height: float) -> list[Line]:
    """The lines of a page without the numbers that stand alone, those of pages and of a margin's lines. A number with
    words to the left of it at its height stays, as the last cell of a table's row, unless it stands in a column that
    counts; and so does one that ends the line above it, "ApJ, 704," and "1387" below, or "10.2308/accr-". The number of
    a page may stand between dashes."""
    lines = [l for l in lines if 0.1 < l.base < 0.9 or not PAGE.fullmatch(l.text)]
    lone = [l for l in lines if re.fullmatch(r"\d{1,5}", l.text)]
    cells = (
        [
            l
            for l in lone
            if 0.1 < l.base < 0.9
            and any(o.right < l.left and abs(o.base - l.base) * height < 0.3 * l.size for o in lines if o not in lone)
        ]
        if lone
        else []
    )
    # by their left edges, or by their right ones
    for side, edge in {(side, round(l[side])) for l in cells for side in (0, 1)}:
        column = sorted((l for l in cells if abs(l[side] - edge) < 2), key=lambda l: -l.base)
        steps = {int(two.text) - int(one.text) for one, two in zip(column, column[1:])}
        if len(column) > 2 and len(steps) == 1 and min(steps) > 0:
            cells = [l for l in cells if l not in column]
    begun = (
        [l for l in lines if l not in lone and re.search(r"[^\W\d_]{4}.*[,\-\u2010-\u2013\u00ad\x02]$", l.text)]
        if lone
        else []
    )

    def ends(l):
        return 0.1 < l.base < 0.9 and any(
            0.9 < (o.base - l.base) * height / l.size < 1.6 and -1 < l.left - o.left < 2 * l.size for o in begun
        )

    return [l for l in lines if l not in lone or l in cells or ends(l)]


def without_running_lines(pages: list[list[Line]], numbers: list[str]) -> list[list[Line]]:
    """The pages without the lines that stand at the top or at the foot of several of them, whatever their numbers: the
    names of the authors on the left pages, and the title on the right ones. `numbers`: those that are printed on them,
    one beside such a line."""

    def edge(l):
        return l.base < EDGE or l.base > 1 - EDGE

    said = Counter(where for lines in pages for where in {re.sub(r"\d+", "#", l.text) for l in lines if edge(l)})
    running = {
        where
        for where, count in said.items()
        if count >= 3
        and (count > len(pages) / 2 or len(re.findall(r"[^\W\d_]", where)) > 5 and count > 0.05 * len(pages))
    }

    def capitals(l, number):
        return (
            bool(number)
            and l.text.upper() == l.text
            and bool(re.fullmatch(rf"{number}\s+(?:[^\W\d_].{{5,}})|[^\W\d_].{{5,}}\s{number}", l.text))
        )

    return without_heads(
        [
            [l for l in lines if not (edge(l) and (re.sub(r"\d+", "#", l.text) in running or capitals(l, number)))]
            for lines, number in zip(pages, numbers)
        ]
    )


def without_heads(pages: list[list[Line]]) -> list[list[Line]]:
    """The pages without the first line, or the last one, where it stands further from the edge than most running lines
    do, and comes again in the same place, its numbers aside: on three pages at least, each with its own number in it,
    or on most of the left pages, of the right ones, or of all. A line below such a one may be another."""
    while True:
        gone = set()
        for end in (max, min):
            ends: dict[str, list[tuple[int, Line]]] = {}
            for n, lines in enumerate(pages):
                line = end(lines, key=lambda l: l.base, default=None)
                if (
                    line
                    and not 0.2 < line.base < 0.8
                    and len(re.findall(r"[^\W\d_]", line.text)) > 2
                    and not CAPTION.match(line.text)
                ):
                    ends.setdefault(re.sub(r"\d+", "#", line.text), []).append((n, line))
            for alike in ends.values():
                sides = {n % 2 for n, _ in alike}
                among = sum(bool(lines) and n % 2 in sides for n, lines in enumerate(pages))
                if len(alike) > 2 and (
                    2 * len(alike) > among
                    or set.intersection(
                        *({int(number) - n for number in re.findall(r"\d+", line.text)} for n, line in alike)
                    )
                ):
                    gone |= {id(line) for _, line in alike}
        if not gone:
            return pages
        pages = [[line for line in lines if id(line) not in gone] for lines in pages]


def printed_numbers(pdf, raw, pages: list[list[Line]], alone: list[set[int]]) -> list[str]:
    """The number printed on each page: the file's own labels, or the numbers at the top or the bottom of the pages that
    grow by one from page to page; "" where neither says."""
    labels = []
    for n in range(len(pages)):
        size = raw.FPDF_GetPageLabel(pdf, n, None, 0)
        buffer = ctypes.create_string_buffer(max(size, 2))
        raw.FPDF_GetPageLabel(pdf, n, buffer, size)
        labels.append(buffer.raw[: max(0, size - 2)].decode("utf-16-le", "replace").strip())
    seen = [
        numbers
        | {
            int(n)
            for line in lines
            if line.base < EDGE + 0.02 or line.base > 0.98 - EDGE
            for n in re.findall(r"\b\d{1,5}\b", line.text)
        }
        for numbers, lines in zip(alone, pages)
    ]
    offsets = Counter(number - n for n, numbers in enumerate(seen) for number in numbers)
    if offsets:
        offset, times = max(offsets.items(), key=lambda pair: (pair[1], -abs(pair[0] - 1)))
        if times >= max(2, 0.6 * len(pages)):
            return [str(n + offset) if n + offset > 0 else "" for n in range(len(pages))]
    return labels if any(label and label != str(n + 1) for n, label in enumerate(labels)) else [""] * len(pages)


def opened(data: bytes):
    """A PDF opened by PDFium, and PDFium's own functions."""
    import pypdfium2
    from pypdfium2 import raw

    try:
        return pypdfium2.PdfDocument(data), raw
    except pypdfium2.PdfiumError as error:
        raise DocumentError(f"not a PDF that can be read: {error}") from None


def pdf_reading(data: bytes) -> Reading:
    """A PDF in its reading order: a paragraph on a line, an entry of the list of references on a line."""
    places: list[tuple] = []
    pages: list[list[Line]] = []
    alone: list[set[int]] = []  # of each page, the numbers that stand on a line of their own
    links, sizes, frames = [], [], []
    with PDFIUM:
        pdf, raw = opened(data)
    try:
        for n in range(len(pdf)):
            # page by page: a long book must not keep the window waiting for the pictures of the manuscript
            with PDFIUM:
                page = pdf[n]
                height = max(page.get_height(), 1.0)
                sizes.append((page.get_width(), height))
                frame, textpage = frame_of(page, raw), page.get_textpage()
                lines = page_lines(textpage, raw, n, frame, height, places)
                alone.append(
                    {int(found[2]) for l in lines if not 0.1 < l.base < 0.9 and (found := PAGE.fullmatch(l.text))}
                )
                pages.append(without_lone_numbers(lines, height))
                frames.append((frame, height))
                links += [(n, where, what) for where, what in page_links(pdf, page, raw, frame)]
                textpage.close()
                page.close()
            time.sleep(0.001)
        pages = without_line_numbers(pages)
        with PDFIUM:
            numbers = printed_numbers(pdf, raw, pages, alone)
    finally:
        with PDFIUM:
            pdf.close()
    pages = without_running_lines(pages, numbers)
    weights = Counter()  # the size of the text: of most of its letters, footnotes at the foot of the pages not counted
    for l in (l for lines in pages for l in lines):
        weights[round(l.size, 1)] += len(l.text) * (10 if l.base > 0.4 else 1)
    body = weights.most_common(1)[0][0] if weights else 0.0
    for k, (n, where, what) in enumerate(links):
        if isinstance(what, tuple):  # where it leads, in shares of the page as it is shown
            to, x, y = what
            frame, height = frames[to]
            left, top, _, _ = frame(x or 0.0, height if y is None else y, x or 0.0, height if y is None else y)
            links[k] = (n, where, (to, None if x is None else left, None if y is None else top))
    return assembled(pages, body, Reading("", places=places, pages=sizes, numbers=numbers), links)


def onto_lines(
    pages: list[list[Line]], reading: Reading, links: list, first: tuple[int, int], begin: bool | None
) -> None:
    """Most files name a place above the line to which a link leads. Others, such as those that pandoc makes, name the
    foot of this line itself, and the one under it would be taken for it. Which of the two a file does its links into
    the list of references tell, whose heading is `first`, a page and a line: "Smith et al., 2018" leads to the entry
    that begins with Smith, "[12]" to the one with this number; where the words do not tell it, the way does in which
    the entries begin. The places at the foot of a line are moved up, onto it."""
    votes, at_foot = 0, {}
    for k, (n, where, what) in enumerate(links):
        if not isinstance(what, tuple) or what[2] is None:
            continue
        to, x, y = what
        width, height = reading.pages[to]
        near = [
            ((1 - l.base - y) * height / l.size, i)
            for i, l in enumerate(pages[to])
            if (to, i) > first and (x is None or abs(l.left / width - x) < 0.12)
        ]
        foot, under = (
            [i for by, i in near if abs(by) <= 0.25],
            min(((by, i) for by, i in near if by > 0.25), default=None),
        )
        if not foot:
            continue
        lines = [pages[to][i] for i in (foot[0], under[1] if under else foot[0])]
        at_foot[k] = 0.5 * lines[0].size / height
        said = covered_by(where, pages[n], reading)
        fits = [begins_with(l.text, said) for l in lines]
        if fits[0] == fits[1] and begin is not None:
            fits = [moved_right(l, pages[to]) is begin for l in lines]
        votes += fits[0] - fits[1]
    for k, up in at_foot.items() if votes > 0 else ():
        n, where, (to, x, y) = links[k]
        links[k] = (n, where, (to, x, y - up))


def covered_by(where: tuple, lines: list[Line], reading: Reading) -> str:
    """The words that a link covers; if they are a year alone, as in "Smith et al. (2018)", with those before them."""
    left, top, right, bottom = where
    out = ""
    for l in (l for l in lines if top - 0.02 < 1 - l.base < bottom + 0.02):
        on = [
            p
            for p, i in enumerate(l.at)
            if i >= 0
            and left <= (reading.places[i][1] + reading.places[i][3]) / 2 <= right
            and top <= (reading.places[i][2] + reading.places[i][4]) / 2 <= bottom
        ]
        if on:
            said = l.text[on[0] : on[-1] + 1]
            out += (
                " "
                + (l.text[max(0, on[0] - 60) : on[0]] if re.fullmatch(r"\W*(?:19|20)\d\d[a-z]?\W*", said) else "")
                + said
            )
    return out


def begins_with(line: str, said: str) -> bool:
    """Whether an entry that begins with this line may be meant by a citation: by its number, or by its first author."""
    number, name = re.match(r"\W*(\d{1,3})\b", line), re.search(r"[^\W\d_]{3,}", line)
    return bool(number and number[1] == said.strip(" ()[],.;") or name and name.group() in said)


def led_to(lines: list[Line], targets: list[tuple], size: tuple[float, float]) -> set[int]:
    """The lines of a page to which links lead, by their numbers: of the lines under the place where a link leads, the
    nearest one, in its column if the link says how far to the right."""
    out = set()
    for x, y in targets:
        under = [
            (1 - l.base - y, i)
            for i, l in enumerate(lines)
            if 1 - l.base - y > 0.25 * l.size / size[1] and (x is None or abs(l.left / size[0] - x) < 0.12)
        ]
        if under and min(under)[0] < 0.06:
            out.add(min(under)[1])
    return out


def right_edges(pages: list[list[Line]], body: float) -> list[float]:
    """Where the lines of a justified text end, a place for each of its columns; none for a ragged one."""
    rights = Counter(round(l.right) for lines in pages for l in lines if abs(l.size - body) < 0.05 * body)
    total, edges = sum(rights.values()), []
    for r, _ in rights.most_common(4):
        if sum(rights[r + d] for d in (-1, 0, 1)) >= 0.15 * total and all(abs(r - e) > 3 for e in edges):
            edges.append(r)
    return sorted(edges) if sum(rights[e + d] for e in edges for d in (-1, 0, 1)) >= 0.5 * total else []


def moved_right(line: Line, lines: list[Line]) -> bool | None:
    """Whether a line stands somewhat to the right of its column's edge; None if it stands in no column."""
    by = line.left - min(
        o.left for o in lines if abs(o.left - line.left) < 40 and abs(o.size - line.size) < 0.1 * line.size
    )
    return True if 5 < by < 45 else False if by <= 5 else None


class Setting(NamedTuple):
    """How a list of references is set: how the number of each entry is written, "[", "(" or "." for "3.", "a" for a
    label, "[Smi20]", or "" if they have none; where entries without a number begin, and whether nearly all of them do
    (`entries_begin`); how far apart they stand (`entries_parted`); the space above which a line is no part of the list
    any more; and the smallest and the largest of its letters."""

    numbered: str
    begin: bool | None
    surely: bool
    parted: float
    far: float
    sizes: tuple[float, float]


def number_of(line: Line, written: str = "") -> int:
    """The number with which an entry begins, if it is written like the others; else 0."""
    entry = ENTRY.match(line.text) if line.at[0] != ABOVE else None
    return int(entry[1] or entry[2]) if entry and written in ("", how_written(line)) else 0


def how_written(line: Line) -> str:
    return first if (first := line.text.lstrip()[0]) in "[(" else "."


def setting_of(pages: list[list[Line]], n: int, i: int) -> Setting:
    """How the list is set that begins on a page under this line: what follows the list, an appendix, say, tells nothing
    of it. A title may be set in slightly larger letters than the names before it."""
    listed: list[tuple[Line, list[Line]]] = []
    number, last, sizes, heads, labels, written, large = 0, 0, [], [], [], "", []
    for lines in (pages[n][i + 1 :], *pages[n + 1 :]):
        for l in lines:
            this = number_of(l, written)
            # the first of them stands at the beginning
            if number < this <= (number + 3 if number else len(listed) < 3):
                number, written, sizes, large = this, how_written(l), [*sizes, *large, l.size], []
                heads.append(len(listed))
            elif not sizes:
                sizes.append(l.size)
            elif (
                HEADING.match(l.text)
                and l.size > 0.9 * pages[n][max(i, 0)].size
                or LEGEND.match(l.text)
                or l.size > 1.2 * max(sizes)
                or len(large) > 3
            ):
                break
            elif l.size > 1.08 * max(sizes):
                large.append(l.size)  # of the list, if a number comes soon
            labels += [len(listed)] * bool(LABELLED.match(l.text) and (labels or not listed))
            if (
                this
                and heads[-1:] == [len(listed)]
                or any(begins.match(l.text) for begins in (LABELLED, NAMED, SAME, AUTHOR))
            ):
                last = len(listed)
            elif len(listed) - last > 15:
                break  # so long is no entry
            listed.append((l, lines))
        else:
            continue
        break
    listed = listed[: min(last + 6, len(listed) - len(large))]
    gaps = {
        k + 1: one.base - other.base
        for k, ((one, lines), (other, others)) in enumerate(zip(listed, listed[1:]))
        if lines is others and abs(one.left - other.left) < 60 and 0 < one.base - other.base < 0.1
    }
    parted, numbered = (
        entries_parted([(gap, listed[k][0].text) for k, gap in gaps.items()]),
        written * (len(heads) >= 3) or "a" * (len(labels) >= 3),
    )
    between = sorted(gap for k, gap in gaps.items() if (k in (heads or labels) if numbered else gap > parted))
    return Setting(
        numbered,
        *entries_begin(listed),
        parted,
        1.6 * between[len(between) // 2] if between else 0.0,
        (min(sizes, default=0.0), max(sizes, default=0.0)),
    )


def entries_begin(listed: list[tuple[Line, list[Line]]]) -> tuple[bool | None, bool]:
    """Where the entries of a list without numbers begin: at the edge, their other lines moved right (False), or moved
    right themselves (True); None where nothing tells. The first line of the list begins an entry, unless the others say
    clearly otherwise. And whether that is sure, for most of the lines that stand so begin with names after an end, and
    few of the others. `listed`: its lines, each with those of its page."""
    seen: dict = {True: [0, 0], False: [0, 0], None: [0, 0]}
    before, first = "", None
    for l, lines in listed:
        moved = moved_right(l, lines)
        first = moved if not sum(seen[k][0] for k in seen) else first
        seen[moved][0] += 1
        seen[moved][1] += (before[-1:] in ".)" or before[-1:].isdecimal()) and bool(AUTHOR.match(l.text))
        before = l.text
    if seen[True][0] < 2 or not seen[False][0]:
        return None, False
    share = {moved: good / whole for moved, (whole, good) in seen.items() if whole}
    begin = first if first is not None and 2 * share[first] >= share[not first] else share[True] > share[False]
    return begin, seen[begin][1] > 2 and share[begin] >= 0.5 and share[not begin] <= 0.5 * share[begin]


def entries_parted(under: list[tuple[float, str]]) -> float:
    """The space between two lines, in shares of the page, above which an entry begins in a list whose entries stand a
    little apart; 0.0 for a list whose lines are all as far from one another. `under`: the space above each line, and
    its words. A difference may be small if the lines under the wider spaces begin with names, and the others do not."""
    gaps = sorted(gap for gap, _ in under)
    usual = gaps[len(gaps) // 5] if gaps else 0.0

    def begins(text):
        return bool(NAMED.match(text) or SAME.match(text) or LABELLED.match(text))

    for least in (1.25, 1.15, 1.08):
        wide, others = (
            [text for gap, text in under if least * usual < gap < 3 * usual],
            [text for gap, text in under if gap <= least * usual],
        )
        if (
            len(wide) >= 3
            and len(wide) > 0.12 * len(gaps)
            and (
                least == 1.25
                or sum(map(begins, wide)) > 0.6 * len(wide)
                and sum(map(begins, others)) < 0.3 * len(others)
            )
        ):
            return (0.4 + 0.6 * least + 0.05 * (least == 1.25)) * usual
    return 0.0


def list_without_heading(pages: list[list[Line]]) -> tuple[int, int] | None:
    """The page and the line where a list of references begins that has no heading, as physicists print it: the first of
    five lines or more that begin with [1], [2], [3], each soon after the last; None if there is a heading."""
    first, number, since, count, best = None, 0, 0, 0, None
    for n, lines in enumerate(pages):
        for i, l in enumerate(lines):
            if HEADING.match(l.text):
                return None
            entry, since = ENTRY.match(l.text), since + 1
            if not entry or not entry[1] or l.at[0] == ABOVE:
                continue
            if entry[1] == "1":
                first, count = (n, i), 1
            elif first and since <= 15 and 0 < int(entry[1]) - number <= 3:
                count += 1
            else:
                continue
            number, since = int(entry[1]), 0
            best = first if count >= 5 else best
    return best


def addresses(lines: list[Line]) -> set[int]:
    """The lines of a page with which the addresses of the authors begin, as mathematicians print them behind the list
    of references: the last one that stands as far to the right as "Email address: ..." below it, or this one itself."""
    return {
        next((k for k in range(i - 1, max(-1, i - 7), -1) if abs(lines[k].left - l.left) < 3), i)
        for i, l in enumerate(lines)
        if MAILED.match(l.text)
    }


def goes_on(lines: list[Line], i: int, number: int, following: int, how: Setting) -> bool:
    """Whether a list of references that a figure or a table has interrupted goes on with a line: with the next number
    or, where its entries have none, with several years and entries set as before, in the letters of the list."""
    low, high = 0.95 * how.sizes[0], 1.05 * how.sizes[1]
    if not low <= lines[i].size <= high:
        return False
    if number or following > 1:
        return (
            number < number_of(lines[i], how.numbered) <= number + 3
            or following > 1
            and bool(bare(lines[i].text, following))
        )
    rest = [l for l in lines[i : i + 15] if low <= l.size <= high]
    heads = [
        l
        for l in rest
        if (LABELLED.match(l.text) or NAMED.match(l.text)) and (how.begin is None or moved_right(l, lines) is how.begin)
    ]
    return (
        rest[0] in heads
        and 3 <= len(heads) < len(rest)
        and (not how.surely or sum(moved_right(l, lines) is (not how.begin) for l in rest) > 1)
        and sum(bool(re.search(r"\b(?:19|20)\d\d", l.text)) for l in rest) >= 3
    )


def word_width(line: Line, reading: Reading, page: int) -> float:
    """How wide the first word of a line is, in points."""
    word = [reading.places[i] for i in line.at[: len(line.text.split(" ", 1)[0])] if i >= 0]
    return (max(p[3] for p in word) - min(p[1] for p in word)) * reading.pages[page][0] if word else 0.0


def wide_gaps(line: Line, reading: Reading, width: float, least: float) -> list[int]:
    """Where the parts of a line begin that may stand apart, as the cells of a table do: 0, and behind each gap that is
    wider than so many letters are high; not inside brackets."""
    out, edge = [0], None
    for i, place in enumerate(line.at):
        if place >= 0:
            _, left, _, right, _ = reading.places[place]
            if (
                edge is not None
                and (left - edge) * width > least * line.size
                and line.text[i] not in ")]"
                and line.text[:i].rstrip()[-1:] not in tuple("([")
            ):
                out.append(i)
            edge = right
    return out


def pieces(line: Line, starts: list[int], reading: Reading, width: float) -> list[Line]:
    """A line cut at these characters, each piece with its own edges and its own foot: what the file gives as one line
    may be cells of several heights, each set in the middle of its row."""
    out = []
    for a, b in zip(starts, [*starts[1:], len(line.text)]):
        text = line.text[a:b].rstrip()
        at = line.at[a : a + len(text)]
        seen = [reading.places[p] for p in at if p >= 0]
        if seen:
            out.append(
                line._replace(
                    left=min(p[1] for p in seen) * width,
                    right=max(p[3] for p in seen) * width,
                    base=1 - statistics.median_low(p[4] for p in seen),
                    text=text,
                    at=at,
                    apart={},
                )
            )
    return out or [line]


def tables_as_rows(lines: list[Line], reading: Reading, n: int) -> list[Line]:
    """The lines of a page with each row of a table as one line of its own (`apart` holds "row", the head of the table).
    A row is cells that begin at one height, or end there, or have their middles there, one to the right of another,
    whether the file has them as one line with wide gaps or each as a small paragraph; a table is two such rows or more,
    one under another, whose cells stand under one another: by their left edges, their right ones or their middles, two
    at least and not only at the edges of the column."""
    width, height = reading.pages[n]
    # a cell may stand hardly further from the one before it than a word does
    gaps = [wide_gaps(l, reading, width, 0.45) for l in lines]
    parts = [pieces(l, starts, reading, width) for l, starts in zip(lines, gaps)]
    apart = [
        part if len(part) < 2 else pieces(l, wide_gaps(l, reading, width, 0.75), reading, width)
        for l, part in zip(lines, parts)
    ]
    spread = [
        any(two.left - one.right > 1.2 * l.size for one, two in zip(part, part[1:])) for l, part in zip(lines, apart)
    ]
    if not any(spread) and not any(
        abs(a.base - c.base) * height < 1 and c.left > a.right
        for i, a in enumerate(lines)
        for c in lines[i + 2 : i + 9]
    ):
        return lines  # nothing stands beside anything

    def begins(i: int, k: int, cell: float) -> bool:
        """Whether a piece of a line begins a cell. It may as well be a word of the cell before it, where a narrow line
        was filled by setting its words wide: then other lines of that cell, which begin at this edge, run through the
        gap. A cell has others near by that begin right there, or stands under them by its right edge or its middle."""
        one, two, size = parts[i][k - 1], parts[i][k], lines[i].size
        gap, near = two.left - one.right, [j for j in range(max(0, i - 15), min(len(lines), i + 16)) if j != i]
        behind = [p for j in near for q, p in zip(apart[j], apart[j][1:]) if p.left - q.right > 1.2 * size]
        edge = min((lines[j].left for j in near), default=0.0)
        begin = [p.left for p in behind] + [lines[j].left for j in near if lines[j].left > edge + size]
        # a line of the text around is no cell
        wide = 0.7 * max((lines[j].right - lines[j].left for j in near), default=0.0)
        table = [j for j in near if spread[j]] or [i]
        through = sum(
            abs(p.left - cell) < 2 and p.right > two.left - 0.8 * size and p.right - p.left < wide
            for j in near
            if table[0] <= j <= table[-1]
            for p in apart[j]
        )
        few, there = 1 if gap > 1.2 * size else 2, sum(abs(left - two.left) < 2 for left in begin)
        under = sum(abs(p.right - two.right) < 2 or abs(p.left + p.right - two.left - two.right) < 4 for p in behind)
        return (
            there >= few and there > through or not through and gap > 0.75 * size and (under >= few or gap > 4 * size)
        )

    cells_of = []
    for i, (l, starts, part) in enumerate(zip(lines, gaps, parts)):
        kept, cell = [0], part[0].left
        for k in range(1, len(part)) if len(part) == len(starts) else ():
            if begins(i, k, cell):
                kept, cell = [*kept, starts[k]], part[k].left
        cells_of.append(pieces(l, kept, reading, width) if len(kept) < len(part) else part)

    def below(cell: list[Line], p: Line) -> bool:  # the next line of a cell
        return 0 < (cell[-1].base - p.base) * height < 1.7 * p.size and abs(p.left - cell[0].left) < 3 * p.size

    def beside(cells: list, p: Line, j: int) -> bool:
        """Whether a further cell of a row begins with this piece of line j: at the height where another one begins, or
        so that it ends where that one ends, or has its middle there."""
        whole = [p]
        for new in cells_of[j + 1 : j + 12]:
            if not below(whole, new[0]):
                break
            whole.append(new[0])
            if len(new) > 1:
                break

        def same(a, b):
            return abs(a - b) * height < 0.3 * p.size

        return p.left > cells[-1][0].left + p.size and any(
            same(cell[0].base, p.base)
            or len(cell) + len(whole) > 2
            and (
                same(cell[-1].base, whole[-1].base)
                or same(cell[0].base + cell[-1].base, whole[0].base + whole[-1].base)
            )
            for cell in cells
        )

    rows, i = [], 0  # of each: its first line, the one after its last, its cells, each a list of lines
    while i < len(lines):
        cells, j = [[p] for p in cells_of[i]], i + 1
        while j < len(lines):
            new = cells_of[j]
            # not the next row of a table set line by line
            alone = len(cells) > 1 or len(new) == 1 or abs(new[0].base - new[1].base) * height > 0.2 * new[0].size
            if alone and below(cells[-1], new[0]):
                cells[-1].append(new[0])
                new = new[1:]
            elif not beside(cells, new[0], j):
                break
            cells += [[p] for p in new]
            j += 1
        rows.append((i, j, cells))
        i = j

    def is_row(cells: list) -> bool:  # and no formula with its number, nor a point of a list behind its mark
        return (
            1 < len(cells)
            and max(map(len, cells)) <= 12
            and not FORMULA_NUMBER.fullmatch(cells[-1][0].text)
            and not (len(cells) == 2 and MARK.fullmatch(cells[0][0].text))
        )

    def stand(cells: list) -> list[tuple]:
        edges = [(min(p.left for p in cell), max(p.right for p in cell)) for cell in cells]
        return [(left, right, (left + right) / 2, k > 0, k < len(edges) - 1) for k, (left, right) in enumerate(edges)]

    def alike(one: list, two: list) -> bool:
        shared = inner = 0
        for left, right, middle, after, before in stand(two):
            for a, b, m, _, _ in stand(one):
                same = (abs(left - a) < 3, abs(right - b) < 3, abs(middle - m) < 3)
                if any(same):
                    shared, inner = (
                        shared + 1,
                        inner + (same[0] and after or same[1] and before or same[2] and (after or before)),
                    )
                    break
        return shared >= 2 and inner >= 1

    def words(cells: list) -> bool:  # two columns of a text, which some files hold line by line
        return len(cells) == 2 and all(len(cell) == 1 and len(cell[0].text.split()) > 5 for cell in cells)

    def clear(cells: list) -> bool:  # its cells stand further apart than the words of a line set to a width ever do
        return any(
            min(p.left for p in two) - max(p.right for p in one) > 1.2 * two[0].size
            for one, two in zip(cells, cells[1:])
        )

    def told(cells: list) -> tuple[str, list]:
        text, at = "", []
        for cell in cells:
            whole = ("", [])
            for p in cell:
                whole = joined(whole, (p.text, p.at))
            text, at = (
                (text + CELLS + whole[0], [*at, *[NOWHERE] * len(CELLS), *whole[1]])
                if text
                else (whole[0], list(whole[1]))
            )
        return text, at

    def under(one: tuple, two: tuple, far: float) -> bool:  # not further than so many letters are high
        return (
            0
            < (min(p.base for cell in one[2] for p in cell) - max(p.base for cell in two[2] for p in cell)) * height
            < far * lines[two[0]].size
        )

    out, k = [], 0
    # the head of the table before, and where its rows end: a line across it may part a table into groups
    before = ("", 0)
    while k < len(rows):
        end = k
        while (
            end < len(rows)
            and is_row(rows[end][2])
            and (end == k or under(rows[end - 1], rows[end], 4.5) and alike(rows[end - 1][2], rows[end][2]))
        ):
            end += 1
        if (
            end - k < 2
            or sum(words(cells) for _, _, cells in rows[k:end]) > 0.6 * (end - k)
            or 2 * sum(clear(cells) for _, _, cells in rows[k:end]) < end - k
        ):
            out += lines[rows[k][0] : rows[k][1]]
            k += 1
            continue
        goes_on = (
            0 < k - before[1] < 3
            and before[1] > 0
            and under(rows[before[1] - 1], rows[k], 9)
            and alike(rows[before[1] - 1][2], rows[k][2])
        )
        first = (
            None
            if goes_on
            else rows[k - 1]
            if k and is_row(rows[k - 1][2]) and under(rows[k - 1], rows[k], 4.5)
            else rows[k]
        )
        # of a head whose cells stand otherwise than the rows, or of the first row
        head = before[0] if goes_on else told(first[2])[0]
        head = "" if re.search(r"\b(?:19|20)\d\d\b|\[\d", head) else head
        for a, _, cells in rows[k:end]:
            text, at = told(cells)
            out.append(
                lines[a]._replace(
                    text=text,
                    at=at,
                    right=max(p.right for cell in cells for p in cell),
                    apart={"row": head if goes_on or cells is not first[2] else ""},
                )
            )
        before, k = (head, end), end
    return out


def closes(before: str, line: str) -> bool:
    """Whether a line closes a round bracket that the text before it left open: "(Smith, Lee, & Roe," and "2000) say
    so"."""
    return before.rfind("(", -300) > before.rfind(")", -300) and bool(re.match(r"[^()]{0,120}\)", line))


def assembled(pages: list[list[Line]], body: float, reading: Reading, links: list) -> Reading:
    """The lines of a PDF's pages as paragraphs, entries and footnotes; and the file's links, on the text they cover."""
    out: list[tuple[str, list]] = []
    notes: list[tuple[str, tuple, int]] = []
    empty = ("", [])
    # whether the list has begun, the next number of one whose numbers stand bare, and whether it has none
    references, following, plain = False, 1, False
    title = 0.0  # the size of the letters of its heading
    before = None  # the line before: (left, whether it ran to the right edge of its column, size, right)
    # a paragraph of the text that a figure or a table interrupted; and the one that goes on after it
    unfinished = on = None
    held, aside, number = None, [], 0  # a list interrupted so, its lines; what stood inside it; its last number

    def whole():
        return [*held, empty, *aside, *out] if held is not None else [*out, empty, *aside] if aside else out

    edges, bare_list = right_edges(pages, body), list_without_heading(pages)
    first = next(
        (
            (n, i)
            for n, lines in enumerate(pages)
            for i, l in enumerate(lines)
            if HEADING.match(l.text) or (n, i) == bare_list
        ),
        None,
    )
    how = setting_of(pages, *first) if first else Setting("", None, False, 0.0, 0.0, (0.0, 0.0))
    onto_lines(pages, reading, links, first or (len(pages), 0), how.begin)
    for n, lines in enumerate(pages):
        heading = (
            0
            if references
            else next((i for i, l in enumerate(lines) if HEADING.match(l.text) or (n, i) == bare_list), len(lines))
        )
        kept, found = footnotes(lines[:heading], body)
        kept = tables_as_rows(kept, reading, n)
        listed, later = footnotes(
            lines[heading:], body, max((int(label) for label, *_ in [*notes, *found] if label.isdecimal()), default=0)
        )
        begins = len(kept) if (n, heading) == bare_list else -1
        lines = kept + listed
        notes += [(label, text, n) for label, text in found + later]
        linked = led_to(
            lines,
            [(x, y) for _, _, (to, x, y) in (k for k in links if isinstance(k[2], tuple)) if to == n and y is not None],
            reading.pages[n],
        )
        above, signed = None, addresses(lines)  # the height of the line before, if it is on this page
        for i, l in enumerate(lines):
            # this line's column, by the lines of its size that begin near it; a title may run across columns
            column = [
                (o.left, o.right)
                for o in lines
                if abs(o.left - l.left) < 40
                and abs(o.size - l.size) < 0.1 * l.size
                and ("row" not in o.apart or o is l)
            ]
            longest = sorted(r for _, r in column)[-max(1, len(column) // 3) :]
            edge, margin = longest[len(longest) // 2], min(left for left, _ in column)
            full = len(column) >= 3 and 0.8 * (edge - l.left) < l.right - l.left < 1.1 * (edge - l.left)
            own = next((e for e in edges if e > l.left + 0.1 * reading.pages[n][0]), None)
            # in a justified text only the last line of a paragraph ends short
            if own is not None and l.right < own + 3:
                full = l.right > own - 3
            near = before is not None and abs(l.left - before[0]) < 60  # the same column as the line before
            if (
                near
                and before[1]
                and before[3] + word_width(l, reading, n) + 0.4 * l.size < max(r for _, r in column)
                and before[3] > l.left
            ):
                # the first word of this line had room on the line before: that one was the last
                before = (before[0], False, *before[2:])
            line = (l.text, l.at)
            if references and i == 0 and l.size < 0.9 * title and HEADING.match(re.sub(r"^\d+\s+|\s+\d+$", "", l.text)):
                continue  # "74 References", at the top of the list's second page
            top = i == 0 or l.base > lines[i - 1].base + 0.1  # of a page, or of a column
            gap = above - l.base if above is not None and near else 0.0
            if (
                references
                and out[-1][0]
                and (
                    i in signed
                    or (
                        l.size > 1.08 * how.sizes[1]
                        or LEGEND.match(l.text)
                        or APPENDED.match(l.text)
                        and l.left - margin < 5
                        or how.far
                        and gap > how.far
                    )
                    and (before is None or not before[1] or top)
                    and not number < number_of(l, how.numbered) <= number + 3
                    or top
                    and l.size < 0.8 * how.sizes[0]
                )
                and not (
                    how.sizes[0] <= l.size <= how.sizes[1]
                    and not LEGEND.match(l.text)
                    and goes_on(lines, i, number, following, how)
                )
            ):
                # a figure, or the text again
                held, out, references, before, unfinished, on = out, [], False, None, None, None
            elif held is not None and goes_on(lines, i, number, following, how):
                if (
                    before is not None
                    and 0.95 * how.sizes[0] < before[2] < 1.05 * how.sizes[1]
                    and out
                    and out[-1][0]
                    and not LEGEND.match(out[-1][0])
                ):
                    held[-1] = joined(held[-1], out.pop())  # the end of an entry that was parted
                aside, out, held, references, before, unfinished, on = aside + out, held, None, True, None, None, None
            if HEADING.match(l.text) or i == begins:
                title, how = (
                    l.size,
                    setting_of(
                        pages, n, next((k for k, other in enumerate(pages[n]) if other is l), i) - (i == begins)
                    ),
                )
                out, held, aside, references, following, number, before, unfinished, on = (
                    whole(),
                    None,
                    [],
                    True,
                    1,
                    0,
                    None,
                    None,
                    None,
                )
                out += [empty, line, empty] if i != begins else [empty]
                if i != begins:
                    continue
            last = on if on is not None else next((i for i in range(len(out) - 1, -1, -1) if out[i][0]), None)
            # it goes with nothing before it or after it; the paragraph that the table interrupts goes on below
            if "row" in l.apart:
                if (
                    last is not None
                    and before is not None
                    and abs(before[2] - body) < 0.05 * body
                    and out[last][0][-1] not in ENDS
                    and (before[1] or unfinished is None and not CAPTION.match(out[last][0]))
                ):
                    unfinished = last
                mark = ROW + l.apart["row"] + ROW
                out += [empty, (mark + l.text, [NOWHERE] * len(mark) + l.at), empty]
                before = on = None
                continue
            # an entry begins with its number or its label; or where the others begin; or under a wider space; or at
            if references:
                # the left edge after a line that ended short or stood further right, or with an author after a full
                # stop. A line
                # moved right from the edge goes on with its entry, and so does one after a dash
                dash = out[-1][0][-1:] in "-\u2013" and bool(out[-1][0])
                entry, unmarked = ENTRY.match(l.text) or LABELLED.match(l.text), bare(l.text, following)
                plain = not (ENTRY.match(l.text) or unmarked) if before is None and not number else plain
                if plain and entry and ENTRY.match(l.text) and (entry[1] or entry[2]) != "1":
                    entry = None  # "239. doi:10.1000/a": the page on which the work stands
                following = following + 1 if unmarked else 0 if entry and following == 1 else following
                moved = moved_right(l, lines)
                if how.numbered == "a":
                    starts = before is None or bool(LABELLED.match(l.text))
                elif how.numbered:  # and one without a number after them, at their edge
                    starts = (
                        before is None
                        and not number
                        or number < number_of(l, how.numbered) <= number + 3
                        or (
                            before is not None
                            and l.left - margin < 5
                            and out[-1][0][-1:] == "."
                            and bool(AUTHOR.match(l.text))
                            and (not before[1] or bool(FAMILY.match(l.text)))
                        )
                    )
                # a line may be drawn for the authors of the one before
                elif how.surely and following == 1 and moved is not None and before is not None:
                    starts = (
                        moved is how.begin
                        and not dash
                        or bool(SAME.match(l.text))
                        or bool(DRAWN.match(l.text))
                        and gap > how.parted > 0
                    )
                elif how.parted and gap > 0 and following == 1 and i not in linked:
                    starts = gap > how.parted
                else:
                    starts = (
                        before is None
                        or i in linked
                        or ((entry or unmarked) and not dash)
                        or bool(SAME.match(l.text))
                        or (how.begin is not None and following == 1 and not dash and moved is how.begin)
                        or (
                            how.begin is not True
                            and l.left - margin < 5
                            and not dash
                            and (
                                not before[1]
                                or (near and l.left < before[0] - 5)
                                or (out[-1][0][-1:] == "." and AUTHOR.match(l.text))
                            )
                        )
                    )
                if starts:
                    out.append(line)
                    number = int(entry[1] or entry[2]) if entry and ENTRY.match(l.text) else number
                else:
                    out[-1] = joined(out[-1], line)
            elif (
                last is not None
                and before is not None
                and abs(l.size - before[2]) < 0.1 * l.size
                and not CAPTION.match(l.text)
                and not BULLET.match(l.text)
                and (
                    before[1]
                    or (
                        out[last][0][-1] not in ENDS
                        and (l.text[:1].islower() or out[last][0][-1] in HYPHENS and out[last][0][-2:-1].isalpha())
                    )
                )
            ):
                out[last] = joined(out[last], line)  # the paragraph goes on, here or in the next column or page;
                # a line of another size, such as a heading, is no part of it
            elif (
                unfinished is not None
                and (l.text[:1].islower() or closes(out[unfinished][0], l.text))
                and abs(l.size - body) < 0.05 * body
            ):
                out[unfinished], on, unfinished = joined(out[unfinished], line), unfinished, None
            else:
                if (
                    last is not None
                    and before is not None
                    and before[1]
                    and abs(before[2] - body) < 0.05 * body
                    and out[last][0][-1] not in ENDS
                ):
                    unfinished = last
                out, on = [*out, empty, line], None
            before, above = (l.left, full, l.size, l.right), l.base
    out = whole()
    while out and not out[0][0]:
        out.pop(0)
    while out and not out[-1][0]:
        out.pop()
    inside = " ".join(l.text for lines in pages for l in lines).lower()
    said = Counter(re.findall(r"[^\W\d_]+-[^\W\d_]+", inside)), Counter(re.findall(r"[^\W\d_]+", inside))
    text, at = [], []
    for paragraph, where in out:
        paragraph, where = settled(paragraph, where, *said)
        if paragraph[:1] == ROW:
            _, head, paragraph = paragraph.split(ROW, 2)
            where = where[len(where) - len(paragraph) :]
            reading.rows[len(at)] = (len(at) + len(paragraph), head)
        text.append(paragraph)
        at += where + [NOWHERE]
    reading.text = "\n".join(text).replace("\x02", "-")
    reading.end = len(reading.text)
    for label, (paragraph, where), page in notes:
        paragraph, where = settled(paragraph, where, *said)
        start = len(reading.text) + 1
        reading.notes.append((start, start + len(paragraph), label, page))
        reading.text += "\n" + paragraph
        at += where + [NOWHERE]
    reading.at = at[: len(reading.text)]
    reading.raised = [
        (m.start(), m.end()) for m in re.finditer(r"\[[^\]\n]*\]", reading.text) if reading.at[m.start()] == ABOVE
    ]
    by_page: dict[tuple[int, str], int] = {(page, label): k for k, (_, _, label, page) in enumerate(reading.notes)}
    reading.marks = [
        (a, b, by_page[reading.page_of(a), reading.text[a + 1 : b - 1]])
        for a, b in reading.raised
        if a < reading.end and (reading.page_of(a), reading.text[a + 1 : b - 1]) in by_page
    ]
    reading.links = covered(reading, links)
    return reading


def covered(reading: Reading, links: list) -> list[tuple]:
    """The links as pieces of the text: the characters whose middle is inside a link's rectangle, or close to one with
    none."""
    standing: dict[int, list[tuple]] = {}  # of each page with links, its characters
    pages = {page for page, _, _ in links}
    for position, i in enumerate(reading.at):
        if i >= 0 and reading.places[i][0] in pages:
            _, left, top, right, bottom = reading.places[i]
            standing.setdefault(reading.places[i][0], []).append(((left + right) / 2, (top + bottom) / 2, position))
    out = []
    for page, (left, top, right, bottom), what in links:
        beside = [
            (v, p) for u, v, p in standing.get(page, ()) if left <= u <= right and top - 0.002 <= v <= bottom + 0.002
        ]
        # not the lowered 1 of "T1", a line above
        inside = sorted(p for v, p in beside if top <= v <= bottom) or sorted(p for _, p in beside)
        for piece in runs(inside):
            out.append((piece[0], piece[-1] + 1, what))
    return sorted(out, key=lambda one: one[:2])


def runs(positions: list[int]) -> list[list[int]]:
    """Positions in the text that follow one another, spaces between them allowed."""
    out: list[list[int]] = []
    for p in positions:
        if out and p - out[-1][-1] <= 2:
            out[-1].append(p)
        else:
            out.append([p])
    return out


def bare(line: str, following: int) -> re.Match | None:
    """An entry of a list whose numbers stand bare, "3 Roe A ...": only the list's next number begins one."""
    entry = BARE.match(line)
    return entry if entry and int(entry[1]) == following else None


def picture(data: bytes, number: int, width: int) -> bytes:
    """A page of a PDF, from 0, as a PNG so many pixels wide."""
    import struct
    import zlib

    with PDFIUM:
        pdf, _ = opened(data)
        try:
            if not 0 <= number < len(pdf):
                raise ValueError("no such page")
            page = pdf[number]
            bitmap = page.render(scale=width / max(page.get_width(), 1.0), rev_byteorder=True, prefer_bgrx=False)
            channels, stride, size = bitmap.n_channels, bitmap.stride, (bitmap.width, bitmap.height)
            pixels = bytes(bitmap.buffer)
            page.close()
        finally:
            pdf.close()
    if channels == 4:  # the fourth is empty
        rows = []
        for r in range(size[1]):
            row = pixels[r * stride : r * stride + 4 * size[0]]
            three = bytearray(3 * size[0])
            three[0::3], three[1::3], three[2::3] = row[0::4], row[1::4], row[2::4]
            rows.append(b"\0" + bytes(three))
    else:
        rows = [b"\0" + pixels[r * stride : r * stride + channels * size[0]] for r in range(size[1])]

    def chunk(name: bytes, body: bytes) -> bytes:
        return struct.pack(">I", len(body)) + name + body + struct.pack(">I", zlib.crc32(name + body))

    header = struct.pack(">IIBBBBB", *size, 8, 0 if channels == 1 else 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(b"".join(rows), 3))
        + chunk(b"IEND", b"")
    )


# ---- DOCX ----------------------------------------------------------------------------------------------------------

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
RELATION = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
# what stands there stands in the text already
TWICE = "{http://schemas.openxmlformats.org/markup-compatibility/2006}Fallback"
LEFT_OUT = {W + "del", W + "moveFrom", W + "pPr", W + "rPr", TWICE}


class Word:
    """The text of a DOCX, a paragraph a line; with what its fields, its links and its notes say of it."""

    def __init__(self, archive: zipfile.ZipFile):
        self.archive = archive
        self.reading = Reading("")
        self.parts: list[str] = []
        self.length = 0
        self.fields: list[dict] = []  # the fields that are open, one inside another
        # Word on the web names its parts document2.xml, footnotes2.xml: each part says where the next one is
        self.main = next(
            (
                r.get("Target", "").lstrip("/")
                for r in self._part("_rels/.rels")
                if r.get("Type", "").endswith("/officeDocument")
            ),
            "word/document.xml",
        )
        folder, _, name = self.main.rpartition("/")
        related = list(self._part(f"{folder}/_rels/{name}.rels".lstrip("/")))
        self.links = {r.get("Id"): r.get("Target", "") for r in related}
        self.names = {
            r.get("Type", "").rsplit("/", 1)[-1]: r.get("Target", "").lstrip("/")
            if r.get("Target", "")[:1] == "/"
            else f"{folder}/{r.get('Target', '')}"
            for r in related
            if r.get("TargetMode") != "External"
        }
        self.starts, self.styles = self._lists()
        # (kind, id) of a note -> its mark in the text, its label
        self.found: dict[tuple[str, str], tuple[int, int, str]] = {}
        self.counted: Counter = Counter()

    def _part(self, name: str):
        if name not in self.archive.namelist() or self.archive.getinfo(name).file_size > 4 * MAX_TEXT:
            return ElementTree.Element("none")
        return ElementTree.fromstring(self.archive.read(name))

    def _lists(self) -> tuple[dict[str, int], dict[str, str]]:
        """The lists that Word numbers in digits, each with its first number, and the list of each style of paragraphs."""
        numbering, starts, styles = self._part(self.names.get("numbering", "word/numbering.xml")), {}, {}
        levels = {a.get(W + "abstractNumId"): a.find(W + "lvl") for a in numbering.iter(W + "abstractNum")}
        for num in numbering.iter(W + "num"):
            kind = num.find(W + "abstractNumId")
            level = levels.get(kind.get(W + "val")) if kind is not None else None
            if level is not None:
                form, start = level.find(W + "numFmt"), level.find(W + "start")
                if form is None or form.get(W + "val") == "decimal":
                    first = start.get(W + "val", "") if start is not None else ""
                    starts[num.get(W + "numId")] = int(first) if first.isdecimal() else 1
        for style in self._part(self.names.get("styles", "word/styles.xml")).iter(W + "style"):
            number = style.find(f"{W}pPr/{W}numPr/{W}numId")
            if number is not None:
                styles[style.get(W + "styleId")] = number.get(W + "val")
        return starts, styles

    def add(self, text: str) -> None:
        self.parts.append(text)
        self.length += len(text)

    def read(self) -> Reading:
        root = self._part(self.main)
        if root.tag == "none":
            raise DocumentError("not a DOCX that can be read: it holds no document")
        self.paragraphs(root)
        reading = self.reading
        reading.end = self.length
        for kind in ("footnote", "endnote"):
            for note in self._part(self.names.get(f"{kind}s", f"word/{kind}s.xml")):
                mark = self.found.get((kind, note.get(W + "id", "")))
                if mark is not None:
                    self.add("\n")
                    start = self.length
                    self.paragraphs(note, " ")
                    reading.marks.append((mark[0], mark[1], len(reading.notes)))
                    reading.notes.append((start, self.length, mark[2], -1))
        reading.marks.sort()
        reading.text = "".join(self.parts)
        return reading

    def _rows(self, root) -> dict[int, tuple]:
        """The paragraphs that stand in a table: each -> what parts it from the one before, and, for the first of a row,
        the paragraphs of the row and those of the table's first row, its head."""
        out: dict[int, tuple] = {}
        for table in root.iter(W + "tbl"):
            rows = [[list(cell.iter(W + "p")) for cell in row.findall(W + "tc")] for row in table.findall(W + "tr")]
            head = [id(p) for cell in rows[0] for p in cell] if rows and len(rows[0]) > 1 else []
            # a table of one column is a frame around text
            for row in rows if any(len(row) > 1 for row in rows) else ():
                whole = [id(p) for cell in row for p in cell]
                for cell in row:
                    for k, p in enumerate(cell):
                        out[id(p)] = (
                            "\n" if id(p) == whole[0] else " " if k else CELLS,
                            whole if id(p) == whole[0] else None,
                            head,
                        )
        return out

    def paragraphs(self, root, between: str = "\n") -> None:
        twice = {id(p) for box in root.iter(TWICE) for p in box.iter(W + "p")}
        tables, texts, rows = self._rows(root) if between == "\n" else {}, {}, []
        listed = {
            id(p)
            for box in root.iter(W + "sdt")
            if self._tag(box).startswith("MENDELEY_BIBLIOGRAPHY")
            for p in box.iter(W + "p")
        }
        references, first = False, True
        for paragraph in root.iter(W + "p"):
            if id(paragraph) in twice:
                continue
            parted, row, head = tables.get(id(paragraph), (between, None, []))
            if not first:
                self.add(parted)
            first = False
            start, part = self.length, len(self.parts)
            if row:
                rows.append((start, row, head))
            if between == "\n" and (references or id(paragraph) in listed or any(f.get("list") for f in self.fields)):
                number = self._number(paragraph)
                if number is not None and any((t.text or "").strip() for t in paragraph.iter(W + "t")):
                    self.add(f"{number}. ")
            self.walk(paragraph)
            texts[id(paragraph)] = (self.length, "".join(self.parts[part:]))
            references = references or bool(HEADING.match("".join(self.parts[part:])))
            if id(paragraph) in listed:
                self.reading.listed = ((self.reading.listed or (start,))[0], self.length)
        for start, row, head in rows:
            self.reading.rows[start] = (
                max(texts[p][0] for p in row if p in texts),
                CELLS.join(texts[p][1] for p in head if p in texts and texts[p][1]) if row != head else "",
            )

    @staticmethod
    def _tag(box) -> str:
        tag = box.find(f"{W}sdtPr/{W}tag")
        return tag.get(W + "val", "") if tag is not None else ""

    def _number(self, paragraph) -> int | None:
        """The number that Word itself counts for a paragraph of the list of references: it is nowhere in the text."""
        own, style = paragraph.find(f"{W}pPr/{W}numPr/{W}numId"), paragraph.find(f"{W}pPr/{W}pStyle")
        which = (
            own.get(W + "val")
            if own is not None
            else self.styles.get(style.get(W + "val"), "")
            if style is not None
            else ""
        )
        if which not in self.starts:
            return None
        self.counted[which] += 1
        return self.starts[which] + self.counted[which] - 1

    def walk(self, node) -> None:
        for child in node:
            if child.tag in LEFT_OUT:
                continue
            if child.tag == W + "r":
                self.run(child)
            elif child.tag == W + "hyperlink":
                start = self.length
                self.walk(child)
                address = self.links.get(child.get(RELATION, ""), "")
                if address.startswith(("http://", "https://")) and self.length > start:
                    self.reading.links.append((start, self.length, address))
            elif child.tag == W + "fldSimple":
                self.fields.append({"start": self.length, "says": child.get(W + "instr", "")})
                self.walk(child)
                self.end_field()
            elif child.tag == W + "sdt":
                self.fields.append({"start": self.length, "says": self._tag(child)})
                self.walk(child)
                self.end_field()
            elif child.tag != W + "p":  # a paragraph inside another, in a box, is read in its turn
                self.walk(child)

    def run(self, run) -> None:
        parts = []
        for node in run:
            if node.tag == W + "t":
                parts.append(
                    unicodedata.normalize("NFKC", node.text or "")
                    if not set(node.text or "") & set(RAISED)
                    else node.text
                )
            elif node.tag in (W + "tab", W + "br", W + "cr"):
                parts.append("\t" if node.tag == W + "tab" else " ")
            elif node.tag == W + "noBreakHyphen":
                parts.append("-")
            elif node.tag == W + "instrText" and self.fields:
                self.fields[-1]["says"] += node.text or ""
            elif node.tag == W + "fldChar":
                kind = node.get(W + "fldCharType")
                if kind == "begin":
                    data = node.find(W + "fldData")
                    self.fields.append(
                        {"start": self.length, "says": "", "data": (data.text or "") if data is not None else ""}
                    )
                elif kind == "separate" and self.fields:
                    self.fields[-1]["start"] = self.length
                    self.fields[-1]["list"] = bool(
                        re.search(r"ZOTERO_BIBL|CSL_BIBLIOGRAPHY|EN\.REFLIST", self.fields[-1]["says"])
                    )
                elif kind == "end" and self.fields:
                    self.end_field()
            elif node.tag in (W + "footnoteReference", W + "endnoteReference"):
                kind = "footnote" if node.tag == W + "footnoteReference" else "endnote"
                label = str(1 + sum(1 for k, _ in self.found if k == kind))
                self.add(f"[{label}]")
                self.found[kind, node.get(W + "id", "")] = (self.length - len(label) - 2, self.length, label)
                self.reading.raised.append((self.length - len(label) - 2, self.length))
        text = "".join(parts)
        above, higher = run.find(f"{W}rPr/{W}vertAlign"), run.find(f"{W}rPr/{W}position")  # LibreOffice says how high
        lifted = (
            above is not None
            and above.get(W + "val") == "superscript"
            or higher is not None
            and higher.get(W + "val", "").isdecimal()
            and higher.get(W + "val") != "0"
        )
        if not text:
            return
        for piece in [text] if lifted else re.split(f"([{RAISED}]+(?:[,\u2013\u2014-][{RAISED}]+)*)", text):
            if piece.strip() and (lifted or piece[0] in RAISED):
                digits = unicodedata.normalize("NFKC", piece.strip())
                mark = raised("".join(self.parts[-3:]), digits)
                if mark.startswith("[") and not digits.startswith("["):
                    self.reading.raised.append((self.length, self.length + len(mark)))
                piece = mark if mark != digits else unicodedata.normalize("NFKC", piece)
            if piece:
                self.add(piece)

    def end_field(self) -> None:
        """A field ends: a citation of a reference manager gives its sources, and its list of references its place."""
        done = self.fields.pop()
        if done.get("list"):
            self.reading.listed = (done["start"], self.length)
        elif done["start"] < self.length:
            sources = sources_of_field(done["says"], done.get("data", ""))
            if sources:
                self.reading.links.append((done["start"], self.length, sources))
        elif self.fields and not self.fields[-1]["says"].strip():
            self.fields[-1]["says"] = done["says"]
        if self.fields and done.get("data") and not self.fields[-1].get("data"):
            self.fields[-1]["data"] = done["data"]  # EndNote keeps the data in a field inside its citation


def docx_reading(data: bytes) -> Reading:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            # a small file that unpacks into a huge one
            if any(part.file_size > 4 * MAX_TEXT for part in archive.infolist() if part.filename.endswith(".xml")):
                raise DocumentError("the DOCX unpacks into more than a document can be")
            return Word(archive).read()
    except (KeyError, zipfile.BadZipFile, ElementTree.ParseError) as error:
        raise DocumentError(f"not a DOCX that can be read: {error}") from None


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
