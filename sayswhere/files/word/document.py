# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Word files."""

from __future__ import annotations

import io
import re
import unicodedata
import xml.etree.ElementTree as ElementTree
import zipfile

from ..listing import HEADING
from ..powers import RAISED, raised
from ..reading import CELLS, MAX_TEXT, DocumentError, Reading
from .fields import Fields
from .names import LEFT_OUT, RELATION, TWICE, W
from .numbers import Numbers
from .parts import Parts
from .tables import Cell, cells_of

SPACES = {W + "tab": "\t", W + "br": " ", W + "cr": " ", W + "noBreakHyphen": "-"}
NOTES = {W + "footnoteReference": "footnote", W + "endnoteReference": "endnote"}


def docx_reading(data: bytes) -> Reading:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            # a small file that unpacks into a huge one
            if any(part.file_size > 4 * MAX_TEXT for part in archive.infolist() if part.filename.endswith(".xml")):
                raise DocumentError("the DOCX unpacks into more than a document can be")
            return WordReader(archive).read()
    except (KeyError, zipfile.BadZipFile, ElementTree.ParseError) as error:
        raise DocumentError(f"not a DOCX that can be read: {error}") from None


class WordReader:
    """The text of a DOCX, a paragraph a line; with what its fields, its links and its notes say of it."""

    def __init__(self, archive: zipfile.ZipFile):
        self.parts, self.reading = Parts(archive), Reading("")
        self.numbers, self.fields = Numbers(self.parts), Fields(self.reading)
        self.written: list[str] = []
        self.length = 0
        self.in_list = False  # whether the heading of the list of references was read
        # (kind, id) of a note -> its mark in the text, and its label
        self.marks: dict[tuple[str, str], tuple[int, int, str]] = {}

    def read(self) -> Reading:
        if self.parts.main.tag == "none":
            raise DocumentError("not a DOCX that can be read: it holds no document")
        self._paragraphs(self.parts.main)
        self.reading.end = self.length
        for kind in ("footnote", "endnote"):
            for note in self.parts.part(f"{kind}s"):
                self._note(note, self.marks.get((kind, note.get(W + "id", ""))))
        self.reading.marks.sort()
        self.reading.text = "".join(self.written)
        return self.reading

    def _add(self, text: str) -> None:
        self.written.append(text)
        self.length += len(text)

    def _note(self, note, mark: tuple[int, int, str] | None) -> None:
        if mark is None:
            return
        self._add("\n")
        start = self.length
        self._paragraphs(note, " ")
        self.reading.marks.append((mark[0], mark[1], len(self.reading.notes)))
        self.reading.notes.append((start, self.length, mark[2], -1))

    # ---- paragraphs --------------------------------------------------------------------------------------------------

    def _paragraphs(self, root, between: str = "\n") -> None:
        """`between`: what parts two paragraphs; those of a note are one line."""
        twice = {id(p) for box in root.iter(TWICE) for p in box.iter(W + "p")}
        cells, listed = cells_of(root) if between == "\n" else {}, self._listed(root)
        said: dict[int, tuple[int, str]] = {}  # of each paragraph, where it ends and what it says
        rows: list[tuple[int, Cell]] = []
        for n, paragraph in enumerate(p for p in root.iter(W + "p") if id(p) not in twice):
            cell, own = cells.get(id(paragraph), Cell(between)), id(paragraph) in listed
            if n:
                self._add(cell.parted)
            start, part = self.length, len(self.written)
            if cell.row:
                rows.append((start, cell))
            if between == "\n" and (self.in_list or own or self.fields.is_in_a_list()):
                self._add_number(paragraph)
            self._walk(paragraph)
            said[id(paragraph)] = (self.length, text := "".join(self.written[part:]))
            self.in_list = self.in_list or bool(HEADING.match(text))
            if own:
                self.reading.listed = ((self.reading.listed or (start,))[0], self.length)
        for start, cell in rows:
            self.reading.rows[start] = self._row(cell, said)

    @staticmethod
    def _row(cell: Cell, said: dict[int, tuple[int, str]]) -> tuple[int, str]:
        """Where a row of a table ends, and what the head of the table says; "" for the head itself."""
        head = [said[p][1] for p in cell.head if p in said and said[p][1]] if cell.row != cell.head else []
        return max(said[p][0] for p in cell.row if p in said), CELLS.join(head)

    def _listed(self, root) -> set[int]:
        """The paragraphs of the list of references that Mendeley has made."""
        boxes = [box for box in root.iter(W + "sdt") if _tag(box).startswith("MENDELEY_BIBLIOGRAPHY")]
        return {id(p) for box in boxes for p in box.iter(W + "p")}

    def _add_number(self, paragraph) -> None:
        number = self.numbers.of(paragraph)
        if number is not None and any((t.text or "").strip() for t in paragraph.iter(W + "t")):
            self._add(f"{number}. ")

    # ---- what stands in a paragraph ----------------------------------------------------------------------------------

    def _walk(self, node) -> None:
        for child in node:
            if child.tag in LEFT_OUT:
                continue
            if child.tag == W + "r":
                self._run(child)
            elif child.tag == W + "hyperlink":
                self._link(child)
            elif child.tag in (W + "fldSimple", W + "sdt"):
                says = child.get(W + "instr", "") if child.tag == W + "fldSimple" else _tag(child)
                self.fields.begin(self.length, says)
                self._walk(child)
                self.fields.end(self.length)
            elif child.tag != W + "p":  # a paragraph inside another, in a box, is read in its turn
                self._walk(child)

    def _link(self, node) -> None:
        start = self.length
        self._walk(node)
        address = self.parts.links.get(node.get(RELATION, ""), "")
        if address.startswith(("http://", "https://")) and self.length > start:
            self.reading.links.append((start, self.length, address))

    def _run(self, run) -> None:
        """A piece of text that is set in one way."""
        text = "".join([self._said(node) for node in run])
        lifted = _is_lifted(run)
        for piece in [text] if lifted else re.split(f"([{RAISED}]+(?:[,\u2013\u2014-][{RAISED}]+)*)", text):
            if piece:
                is_raised = piece.strip() and (lifted or piece[0] in RAISED)
                self._add(self._raised(piece) if is_raised else piece)

    def _said(self, node) -> str:
        """The text of a node; the mark of a note is written at once, and what stands in a field is kept."""
        if node.tag == W + "t":
            text = node.text or ""
            return text if set(text) & set(RAISED) else unicodedata.normalize("NFKC", text)
        if node.tag == W + "instrText":
            self.fields.add(node.text or "")
        elif node.tag == W + "fldChar":
            self._field(node)
        elif node.tag in NOTES:
            self._mark(NOTES[node.tag], node.get(W + "id", ""))
        return SPACES.get(node.tag, "")

    def _field(self, node) -> None:
        kind = node.get(W + "fldCharType")
        if kind == "begin":
            data = node.find(W + "fldData")
            self.fields.begin(self.length, data=(data.text or "") if data is not None else "")
        elif kind == "separate":
            self.fields.separate(self.length)
        elif kind == "end":
            self.fields.end(self.length)

    def _mark(self, kind: str, number: str) -> None:
        label = str(1 + sum(one == kind for one, _ in self.marks))
        self._add(f"[{label}]")
        start = self.length - len(label) - 2
        self.marks[kind, number] = (start, self.length, label)
        self.reading.raised.append((start, self.length))

    def _raised(self, piece: str) -> str:
        """Raised digits as the numbers of sources, "[12]", or as a power, "^2"."""
        digits = unicodedata.normalize("NFKC", piece.strip())
        mark = raised("".join(self.written[-3:]), digits)
        if mark.startswith("[") and not digits.startswith("["):
            self.reading.raised.append((self.length, self.length + len(mark)))
        return mark if mark != digits else unicodedata.normalize("NFKC", piece)


def _tag(box) -> str:
    """The name that a program has given to a box of text."""
    tag = box.find(f"{W}sdtPr/{W}tag")
    return tag.get(W + "val", "") if tag is not None else ""


def _is_lifted(run) -> bool:
    above, higher = run.find(f"{W}rPr/{W}vertAlign"), run.find(f"{W}rPr/{W}position")  # LibreOffice says how high
    if above is not None and above.get(W + "val") == "superscript":
        return True
    return higher is not None and higher.get(W + "val", "").isdecimal() and higher.get(W + "val") != "0"
