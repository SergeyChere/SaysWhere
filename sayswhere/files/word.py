# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Word files."""

from __future__ import annotations

import io
import re
import unicodedata
import zipfile
from collections import Counter
from xml.etree import ElementTree

from .listing import HEADING
from .managers import sources_of_field
from .powers import RAISED, raised
from .reading import CELLS, MAX_TEXT, DocumentError, Reading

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
