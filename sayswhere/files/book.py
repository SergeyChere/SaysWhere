# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 SergeyChere
"""Books as EPUB files: a zip of pages of the web, with a list that says in which order they come, and often another one
that says where each page of the printed book begins."""

from __future__ import annotations

import io
import posixpath
import re
import xml.etree.ElementTree as ElementTree
import zipfile
from collections import defaultdict
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from urllib.parse import unquote

from ..text import Worded
from .plain import decoded
from .reading import MAX_TEXT, DocumentError
from .web import parse_html

CONTAINER, LOCKS = "META-INF/container.xml", "META-INF/encryption.xml"
LOCKED = Worded("the book is protected, so only the program of the shop that sold it can open it")
KIND = "{http://www.idpf.org/2007/ops}type"
TURN, TURNED = "\ue010", "\ue011"  # around the number of a printed page, where it begins
AT_TURN = re.compile(f"{TURN}([^{TURNED}]*){TURNED}")
WITH_ID = re.compile(r"(<\w[^>]*?\sid\s*=\s*([\"'])(.+?)\2[^>]*>)(\s*[\w.]+\s*(?=</))?")


@dataclass
class Book:
    text: str
    pages: list[int] = field(default_factory=list)  # of each letter: which of `numbers`, -1 before the first
    numbers: list[str] = field(default_factory=list)  # that the printed book has on its pages, one after another


def is_book(data: bytes) -> bool:
    return data[:4] == b"PK\x03\x04" and CONTAINER.encode() in data


def read_book(data: bytes) -> Book:
    with _opened(data) as package:
        return _with_pages("\n\n".join(package.chapters()))


def about(data: bytes) -> tuple[str, str]:
    """What an EPUB says of itself: as a reference would, "Ann Roe, Bo Lee. Boats of paper. 2011"; and its numbers, a
    DOI or an ISBN."""
    with _opened(data) as package:
        return package.about()


@contextmanager
def _opened(data: bytes) -> Iterator[Package]:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            yield Package(archive)
    except (AttributeError, KeyError, zipfile.BadZipFile, ElementTree.ParseError) as error:
        raise DocumentError(Worded("not an EPUB that can be read: {0}", error)) from None


class Package:
    """What an EPUB says of its parts. They are named by their paths in the zip."""

    def __init__(self, archive: zipfile.ZipFile):
        self.archive = archive
        path = self._xml(CONTAINER).find(".//{*}rootfile").get("full-path")
        self.root, self.folder = self._xml(path), posixpath.dirname(path)
        self.items = {one.get("id"): one for one in self.root.iterfind(".//{*}item")}

    def about(self) -> tuple[str, str]:
        creators, titles, dates, numbers = map(self._said, ("creator", "title", "date", "identifier"))
        years = [one[:4] for one in dates if one[:4].isdecimal()]
        said = [", ".join(creators), *titles[:1], *years[:1]]
        return ". ".join(one.rstrip(".") for one in said if one), " ".join(numbers)

    def _said(self, name: str) -> list[str]:
        """What the description of the book has under a name."""
        return [" ".join(one.text.split()) for one in self.root.iterfind(f".//{{*}}{name}") if one.text]

    def chapters(self) -> list[str]:
        order = [self.items.get(one.get("idref")) for one in self.root.iterfind(".//{*}itemref")]
        names = [self._path(one.get("href", "")) for one in order if one is not None and _is_page(one)]
        if self._locked() & {*names}:
            raise DocumentError(LOCKED)
        if sum(self.archive.getinfo(name).file_size for name in names) > 4 * MAX_TEXT:
            raise DocumentError("the EPUB unpacks into more than a book can be")
        turns = self._turns()
        return [parse_html(_turned(decoded(self.archive.read(name)), turns.get(name, {}))).text for name in names]

    def _turns(self) -> dict[str, dict[str, str]]:
        """Of each part, the ids at which a page of the printed book begins, and the number of that page."""
        out: dict[str, dict[str, str]] = defaultdict(dict)
        for item in self.items.values():
            if "nav" in item.get("properties", "").split() or item.get("media-type") == "application/x-dtbncx+xml":
                path = self._path(item.get("href", ""))
                for address, number in _listed(self.archive.read(path)):
                    part, _, place = unquote(address).partition("#")
                    out[posixpath.normpath(posixpath.join(posixpath.dirname(path), part))][place] = number
        return out

    def _locked(self) -> set[str]:
        """The parts that are encrypted. In many a book that anybody can read these are its fonts."""
        if LOCKS not in self.archive.namelist():
            return set()
        return {unquote(one.get("URI", "")) for one in self._xml(LOCKS).iterfind(".//{*}CipherReference")}

    def _path(self, address: str) -> str:
        return posixpath.normpath(posixpath.join(self.folder, unquote(address)))

    def _xml(self, path: str) -> ElementTree.Element:
        return ElementTree.fromstring(self.archive.read(path))


def _is_page(item: ElementTree.Element) -> bool:
    return "html" in item.get("media-type", "")


def _listed(data: bytes) -> list[tuple[str, str]]:
    """Where the pages of the printed book begin: an address in the EPUB, and the number of the page. An older EPUB has
    the list in a file of another kind."""
    try:
        root = ElementTree.fromstring(data)
    except ElementTree.ParseError:
        return []  # a book without page numbers is a book all the same
    lists = [one for one in root.iterfind(".//{*}nav") if "page-list" in one.get(KIND, "").split()]
    found = [(one.get("href", ""), one) for nav in lists for one in nav.iterfind(".//{*}a")]
    for one in root.iterfind(".//{*}pageTarget"):
        found += [(place.get("src", ""), one) for place in one.iterfind("{*}content")]
    return [(address, said[-1]) for address, one in found if (said := "".join(one.itertext()).split())]


def _turned(page: str, turns: dict[str, str]) -> str:
    """A part of the book with a sign where each page of the printed one begins. Its number may stand there as well."""

    def begun(m: re.Match) -> str:
        number, said = turns.get(m[3]), m[4] or ""
        if number is None:
            return m[0]
        return f"{TURN}{number}{TURNED}{m[1]}{'' if said.strip() == number else said}"

    return WITH_ID.sub(begun, page) if turns else page


def _with_pages(text: str) -> Book:
    """The signs are taken out again."""
    pieces = AT_TURN.split(text)  # what stands before the first one, its number, what stands behind it, ...
    pages = [n for n, piece in enumerate(pieces[::2], -1) for _ in piece]
    return Book("".join(pieces[::2]), pages if len(pieces) > 1 else [], pieces[1::2])
