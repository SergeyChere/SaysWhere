# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The lines of a page, out of its letters."""

from __future__ import annotations

import ctypes
import math
import re
import unicodedata
from collections import Counter
from typing import NamedTuple

from ..powers import RAISED, raised
from ..reading import ABOVE, NOWHERE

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


def closes(before: str, line: str) -> bool:
    """Whether a line closes a round bracket that the text before it left open: "(Smith, Lee, & Roe," and "2000) say
    so"."""
    return before.rfind("(", -300) > before.rfind(")", -300) and bool(re.match(r"[^()]{0,120}\)", line))
