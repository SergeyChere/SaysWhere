# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The citations of a piece of the text, in all the ways of writing them."""

from __future__ import annotations

import re
from collections.abc import Iterator

from ...text import STOPS, plainly, trimmed
from ..describing import describes
from ..links import Links
from ..names import names_before
from ..patterns import (
    A_WORK,
    DASH,
    ET_AL,
    GLUED,
    GROUP,
    IBID,
    NUMBERED,
    PLACE,
    PROSE,
    QUOTED,
    UP,
    URL,
    YEAR,
)
from ..sources import Sources
from ..text import Manuscript
from .addresses import is_no_source
from .authors import Authors
from .brackets import Brackets
from .marks import Item, Mark, mark
from .numbers import LONGEST_RANGE, Numbers
from .repeats import shortened

NEAR = 60  # characters between a title and the citation that it belongs to
BESIDE = 40  # characters between a link and the brackets around it
FEWEST_WORDS, FEWEST_ALONE = 3, 4  # of a title in quotation marks: of an entry, and of a source that no list has


class Citations:
    """`cites`: the citations found before; `ends`: the notes at the end of the text, the label of each and where it
    stands; `known`: the names of the list that are words of the language as well."""

    def __init__(
        self,
        manuscript: Manuscript,
        sources: Sources,
        links: Links,
        ends: dict[str, tuple[int, int]],
        known: set[str],
        cites: list[dict],
    ):
        self.reading, self.text = manuscript.reading, manuscript.text
        self.sources, self.links, self.known = sources, links, known
        self.numbers = Numbers(manuscript, sources, links)
        self.authors = Authors(sources, links, known, cites)
        self.brackets = Brackets(self.numbers, self.authors, ends, self.note)
        self.of_note: dict = {}  # a note -> what it cites
        self.last: list[int] = []  # the source cited last, for "ibid."

    def between(self, start: int, end: int, in_note: bool = False) -> list[Mark]:
        """The citations between two places of the text, in their order."""
        search = _Search(self, start, end, in_note)
        marks = _joined(search.marks, self.text, self.numbers)
        for item in (item for one in marks for item in one.items):  # in the order of the text
            if item["found"] == "ibid":
                item["found"] = self.last or []
            if len(item["found"]) == 1:
                self.last = item["found"]
        return marks

    def note(self, key, place: tuple[int, int]) -> list[Item]:
        """What a footnote or a note at the end cites; nothing for a remark. "Ibid." means the source of the note
        before."""
        if key not in self.of_note:
            found = self._read_note(*place)
            self.of_note[key] = [{k: item[k] for k in ("found", "page", "unsure") if k in item} for item in found]
            if found and len(found[-1]["found"]) == 1:
                self.last = found[-1]["found"]
        return self.of_note[key]

    def _read_note(self, start: int, end: int) -> list[Item]:
        text = self.text[start:end]
        if ibid := IBID.match(text):
            place = re.search(PLACE + r"|^\s*,\s*(?P<plain>\d{1,4})\b", text[ibid.end() :], re.I)
            return [{"found": self.last, "page": (place["page"] or place["plain"] or "") if place else ""}]
        found = [item for one in self.between(start, end, in_note=True) for item in one.items]
        if any(item["found"] and item["found"][0] < len(self.sources.entries) for item in found):
            return found
        described = [{"found": [self.sources.add(one)]} for one in _pieces_of(text) if describes(one, whole=True)]
        return described or [item for item in found if item["found"]] or self._named_before(text) or found

    def _named_before(self, text: str) -> list[Item]:
        """A note that names a source of an earlier note again."""
        of_notes = (item["found"] for items in self.of_note.values() for item in items)
        before = dict.fromkeys(found[0] for found in of_notes if len(found) == 1)
        return shortened(text, {n: self.sources.all[n]["text"] for n in before})


def _pieces_of(note: str) -> list[str]:
    """The sources of a note that names several, each with its year."""
    pieces = [piece.strip() for piece in re.split(r";\s+(?=[" + UP + r"])", note)]
    return pieces if len(pieces) > 1 and all(map(YEAR.search, pieces)) else [note.strip()]


def _joined(marks: list[Mark], text: str, numbers: Numbers) -> list[Mark]:
    """The marks in the order of the text; "[7]-[9]" is a range as well."""
    marks = sorted(marks, key=lambda one: one.span)
    for one, two in reversed([*zip(marks, marks[1:])]):
        if not one.how == two.how == "number" or not re.fullmatch(DASH, text[one.span[1] : two.span[0]]):
            continue
        first = int(re.findall(r"\d+", text[slice(*one.span)])[-1])
        last = int(re.findall(r"\d+", text[slice(*two.span)])[0])
        if 0 < last - first <= LONGEST_RANGE:
            one.span = one.span[0], two.span[1]
            between = [{"found": numbers.numbered(n), "at": one.span} for n in range(first + 1, last)]
            one.items = [*one.items, *between, *two.items]
            marks.remove(two)
    return marks


class _Search:
    """One way of writing citations after another; what one has found is not read by the next."""

    def __init__(self, citations: Citations, start: int, end: int, in_note: bool):
        self.all, self.start, self.end, self.in_note = citations, start, end, in_note
        self.text, self.reading, self.sources = citations.text, citations.reading, citations.sources
        self.marks: list[Mark] = []
        ways = (
            self._by_manager,
            self._footnotes,
            self._in_brackets,
            self._glued,
            self._in_words,
            self._addresses,
            self._hidden_addresses,
            self._by_name,
            self._by_title,
            self._links,
        )
        for way in ways:
            for found in way():
                self.marks.append(found)

    def _is_free(self, a: int, b: int) -> bool:
        return not any(a < one.span[1] and one.span[0] < b for one in self.marks)

    def _find(self, pattern: re.Pattern) -> Iterator[re.Match]:
        return (m for m in pattern.finditer(self.text, self.start, self.end) if self._is_free(*m.span()))

    def _links_of(self, kind: type) -> Iterator[tuple[int, int, object]]:
        """What the file itself says of a piece of the text."""
        for a, b, what in self.reading.links:
            if self.start <= a < self.end and isinstance(what, kind) and self._is_free(a, b):
                yield a, b, what

    def _by_manager(self) -> Iterator[Mark]:
        """What a reference manager wrote."""
        for a, b, what in self._links_of(list):
            items = [{"found": [self.sources.of_field(one)], "page": one.get("page", "")} for one in what]
            yield from mark((a, b), "field", items, closed=True)

    def _footnotes(self) -> Iterator[Mark]:
        """In a PDF a raised number may be the list's as well as a footnote's; in a DOCX the file itself tells them
        apart."""
        may_be_listed = bool(self.reading.pages) and self.all.numbers.style == "raised"
        for a, b, k in self.reading.marks if not self.in_note else ():
            if not self.start <= a < self.end or not self._is_free(a, b):
                continue
            if may_be_listed and self.text[a + 1 : b - 1] in self.sources.labels:
                continue
            place = tuple(self.reading.notes[k][:2])
            items = [{**item, "at": (a, b), "note": [*place]} for item in self.all.note(k, place)]
            yield from mark((a, b), "note", items, closed=True)

    def _in_brackets(self) -> Iterator[Mark]:
        for m in self._find(GROUP):
            yield from self.all.brackets.read(m, self.start, self.in_note)

    def _glued(self) -> Iterator[Mark]:
        """ "state.3 Next": raised numbers that came out of a file glued to the text."""
        numbers = self.all.numbers
        for m in self._find(GLUED) if numbers.style == "glued" else ():
            n = 1 if m[1] else 2
            if numbers.are_listed(m[n]):
                yield from mark(m.span(n), "number", numbers.read(m[n], m.start(n)) or [], closed=True)

    def _in_words(self) -> Iterator[Mark]:
        """ "see references 3 and 5"."""
        for m in self._find(PROSE) if self.sources.labels or self.sources.are_listed else ():
            yield from mark(m.span(), "number", self.all.numbers.read(m[1], m.start(1)) or [], closed=True)

    def _addresses(self) -> Iterator[Mark]:
        found = (m for pattern in (URL, NUMBERED) for m in pattern.finditer(self.text, self.start, self.end))
        for m in sorted(found, key=lambda m: m.start()):
            address = trimmed(m.group(), STOPS + "_\\")
            span = m.start(), m.start() + len(address)
            if self._is_free(*span) and not is_no_source(self.reading, address, m.start()):
                yield Mark(span, "address", [{"found": [self.sources.at_address(address)]}])

    def _hidden_addresses(self) -> Iterator[Mark]:
        """An address behind the words."""
        for a, b, what in self._links_of(str):
            if self.text[a:b].strip() and not is_no_source(self.reading, what, a):
                yield Mark((a, b), "address", [{"found": [self.sources.at_address(what)]}])

    def _by_name(self) -> Iterator[Mark]:
        """ "Smith and Lee 2018", "Smith's 2020 trial": only what the list has."""
        for m in self._find(YEAR):
            names = names_before(self.text, m.start(), self.start, self.all.known)
            if not names or re.search(r"[(\[]", self.text[names[-1][2] : m.start()]):
                continue
            is_word = len(names) == 1 and names[0][0] in self.all.known
            if is_word and not re.search(ET_AL, self.text[names[0][2] : m.start()]):
                continue  # "Will 2018 be better", "In May 2016"
            item = self.all.authors.by_name(names, m[1], m[2] or "")
            if item["found"] and self._is_free(item["from"], m.end()):
                yield Mark((item["from"], m.end()), "named", [item])

    def _by_title(self) -> Iterator[Mark]:
        for m in self._find(QUOTED):
            n = self._titled(m)
            near = (one for one in self.marks if one.span[0] - m.end() < NEAR and m.start() - one.span[1] < NEAR)
            if n is not None and not any(item["found"] == [n] for one in near for item in one.items):
                yield Mark(m.span(), "title", [{"found": [n]}])

    def _titled(self, m: re.Match) -> int | None:
        """A title in quotation marks: of an entry of the list, or of a source that the text calls a paper, a book and
        the like; anything else in quotation marks is the manuscript's own and is left alone."""
        size = len(re.findall(r"\w+", plainly(m[1])))
        if size < FEWEST_WORDS:
            return None
        found = self.sources.with_title(m[1])
        before = self.text[max(self.start, m.start() - 60) : m.start()]
        if found is None and size >= FEWEST_ALONE and m[1][:1].isupper() and A_WORK.search(before):
            return self.sources.add(m[1].rstrip(",."), titled=True)
        return found

    def _links(self) -> Iterator[Mark]:
        """A link to an entry where the text was not seen to cite."""
        for a, b, n in self.all.links.all:
            if self.start <= a < self.end and self._is_free(a, b):
                span = self._brackets_around(a, b)
                yield Mark(span, "link", [{"found": [n], "at": (a, b)}], closed=span[0] != a)

    def _brackets_around(self, a: int, b: int) -> tuple[int, int]:
        """Where the square brackets stand that hold a link, or the link itself."""
        before = self.text.rfind("[", max(self.start, a - BESIDE), a)
        after = self.text.find("]", b, min(self.end, b + BESIDE))
        if before < 0 or after < 0 or "]" in self.text[before:a] or not self._is_free(before, after + 1):
            return a, b
        return before, after + 1
