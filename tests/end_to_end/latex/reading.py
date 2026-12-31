# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""What SaysWhere reads in the PDFs, beside what stands in the manuscript."""

from __future__ import annotations

import ctypes
import re
import unicodedata
from pathlib import Path

from sayswhere import files, manuscript
from sayswhere.files.pdf.document import PDFIUM, opened

from .setting import source, table, typeset
from .works import PHRASES, ROWS, TABLES, WORKS

TITLES = {work[0]: work[2] for work in WORKS}


class Layout:
    """The manuscript in one layout: how many of its citations are `found`, of how many in the `whole`."""

    def __init__(self, name: str, how: dict, folder: Path):
        self.data = typeset(source(how), folder, name)
        self.reading = files.read(name + ".pdf", self.data)
        self.parsed = manuscript.parse(self.reading)
        self.found = self.whole = 0
        self.faults: list[str] = []
        for phrase, keys in PHRASES:
            self._check(" ".join(max(re.sub(r"\{.*?\}", "\0", phrase).split("\0"), key=len).split()[:6]), keys)

    def _check(self, words: str, keys: list[str]) -> None:
        """A phrase that has these words, and the works that it cites."""
        self.whole += len(keys)
        mine = [p for p in self.parsed["phrases"] if words in " ".join(self.reading.text[slice(*p["at"])].split())]
        if len(mine) != 1:
            self.faults.append(f'the phrase "{words}" was found {len(mine)} times')
            return
        cites = [self.parsed["cites"][c] for c in mine[0]["cites"]]
        entries = [self.parsed["sources"][c["found"][0]]["text"] for c in cites if len(c["found"]) == 1]
        missing = [key for key in keys if sum(TITLES[key] in entry for entry in entries) != 1]
        self.found += len(keys) - len(missing)
        said = f"it cites {[e[:30] for e in entries]}, written {[c['written'] for c in cites]}"
        self.faults += [f'"{words}": {key} was not found; {said}' for key in missing]
        if len(entries) > len(keys):
            self.faults.append(f'"{words}": {len(entries)} entries for {len(keys)} citations')
        self._check_highlight(words, *mine[0]["at"])

    def _check_highlight(self, words: str, start: int, end: int) -> None:
        seen = _bare(_inside(self.data, self.reading.rectangles(start, end)))
        want = _bare(self.reading.text[start:end])
        if seen != want and abs(len(seen) - len(want)) > 3:
            self.faults.append(
                f'the highlight of "{words}" covers "{seen[:60]}..." ({len(seen)} letters), '
                f'not "{want[:60]}..." ({len(want)})'
            )


def _inside(data: bytes, rectangles: list) -> str:
    """The text that PDFium finds inside the rectangles of a phrase."""
    out = []
    with PDFIUM:
        pdf, raw = opened(data)
        for number, *corners in rectangles:
            page = pdf[int(number)]
            out.append(_text_in(raw, page, corners))
            page.close()
        pdf.close()
    return " ".join(out)


def _text_in(raw, page, corners: list[float]) -> str:
    (left, top, right, bottom), (width, height), textpage = corners, page.get_size(), page.get_textpage()
    sides = (left * width - 0.5, (1 - top) * height, right * width + 0.5, (1 - bottom) * height)
    box = [ctypes.c_double(side) for side in sides]
    size = raw.FPDFText_GetBoundedText(textpage, *box, None, 0)
    buffer = (ctypes.c_ushort * (size + 1))()
    raw.FPDFText_GetBoundedText(textpage, *box, buffer, size)
    textpage.close()
    return bytes(buffer).decode("utf-16-le").rstrip("\0")


def _bare(text: str) -> str:
    return re.sub(r"[\W_]+", "", unicodedata.normalize("NFKD", text)).lower()


class Table:
    """How many rows of a table are phrases of their own, each with its source alone, and with the cells beside it."""

    def __init__(self, name: str, style: str, columns: int, folder: Path):
        self.row = TABLES[name][2]
        data = typeset(table(TABLES[name], style, columns), folder, f"table {name} {style} {columns}")
        reading = files.read(name, data)
        parsed = manuscript.parse(reading)
        self.said = [
            (" ".join(reading.text[slice(*p["at"])].split()), "head" in p, _works_of(p, parsed))
            for p in parsed["phrases"]
            if p["cites"]
        ]
        self.good = sum(self._is_a_phrase(cells) for cells in ROWS)
        self.around = self._has("The text before the table", "fox") and self._has(
            "The text after the table", "virtanen"
        )

    def _is_a_phrase(self, cells: tuple) -> bool:
        key = cells[0]
        shown = [cells[n].split(" of ")[0].split(",")[0] for n in (1, 2, 3) if f"{{{n}}}" in self.row]
        alone = [keys for _, _, keys in self.said if key in keys] == [{key}]
        return alone and any(
            is_row and keys == {key} and all(cell in text for cell in shown) for text, is_row, keys in self.said
        )

    def _has(self, beginning: str, key: str) -> bool:
        return any(text.startswith(beginning) and keys == {key} for text, _, keys in self.said)


def _works_of(phrase: dict, parsed: dict) -> set[str]:
    entries = [parsed["sources"][n]["text"] for c in phrase["cites"] for n in parsed["cites"][c]["found"]]
    return {key for key, title in TITLES.items() if any(title in entry for entry in entries)}
