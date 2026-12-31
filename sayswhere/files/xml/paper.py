# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The text of a paper in JATS, the format of PubMed Central, or in TEI, which GROBID makes of a PDF."""

from __future__ import annotations

import re
from collections.abc import Iterator

from ...text import GAP, REF
from ..powers import raised
from ..web import tidied
from .elements import Element, name_of, parsed_xml
from .formulas import formula

OTHERS = {"sub-article", "response"}  # what is printed with a paper: reviews, say, and letters
# the names of TEI for what JATS calls so
TEI = {
    "head": "title",
    "ref": "xref",
    "listbibl": "ref-list",
    "figure": "fig",
    "note": "fn-group",
    "title": "article-title",
    "formula": "disp-formula",
}
# what is no text of a paper, by the names of JATS
SKIP = frozenset(
    "xref table-wrap fig table ref-list supplementary-material disp-formula inline-formula tex-math label object-id "
    "journal-meta contrib-group aff author-notes history permissions funding-group back fn-group ack glossary "
    "app-group".split()
)
# stands, until a paper is cut into paragraphs, where one that is inside another begins and where it ends
INSIDE = "\ue003"


def paper_text(xml: bytes) -> tuple[str, str]:
    """The title and the paragraphs of a paper: the abstract and the body, a gap where a number of a reference, a table,
    a figure or a long formula stood."""
    return Paper(parsed_xml(xml)).read()


class Paper:
    def __init__(self, root: Element):
        tei = next((element for element in root.iter() if name_of(element) == "tei"), None)
        self.is_tei = tei is not None
        self.root = tei if self.is_tei else root
        self.is_marked = any(map(self._cites, self.root.iter()))  # whether its references are

    def read(self) -> tuple[str, str]:
        title, paragraphs = "", []
        for element in self._parts(self.root):
            name = self._name(element)
            if name == "article-title" and not title:
                title = " ".join(re.sub(f"[{GAP}{REF}]", "", self._text(element)).split())
            elif name in ("abstract", "body"):
                paragraphs += self._paragraphs(element)
        return title, "\n\n".join(paragraphs)

    def _name(self, element: Element) -> str:
        name = name_of(element)
        return TEI.get(name, name) if self.is_tei else name

    def _cites(self, element: Element) -> bool:
        return self._name(element) == "xref" and (element.get("ref-type") or element.get("type")) == "bibr"

    def _parts(self, element: Element) -> Iterator[Element]:
        """All elements of the paper, without what is printed with it."""
        yield element
        for child in element:
            if self._name(child) not in OTHERS:
                yield from self._parts(child)

    def _paragraphs(self, element: Element) -> list[str]:
        """Headings and paragraphs; those inside a paragraph, of a box or a list, stand apart from it."""
        out: list[str] = []
        for child in element:
            name = self._name(child)
            if name in ("p", "title"):
                lines = (tidied(" ".join(part.split())) for part in self._text(child).split(INSIDE))
                out += filter(None, (line.strip(" " + GAP).lstrip(REF + " ") for line in lines))
            elif name not in SKIP and name not in OTHERS:
                out += self._paragraphs(child)
        return out

    def _text(self, element: Element) -> str:
        said = element.text or ""
        for child in element:
            said += self._said(child, said)
            # GROBID marks the sentences, and leaves out the space between them
            said += " " * (self.is_tei and self._name(child) == "s") + (child.tail or "")
        return said

    def _said(self, child: Element, before: str) -> str:
        """The text of an element inside a paragraph, or what stands for it."""
        name = self._name(child)
        if name == "sup" and (above := self._text(child).strip()):
            mark = raised(before[-60:], above)
            if mark != above:  # 10^5; or the number of a reference or a note
                return GAP + mark + GAP if mark.startswith("^") else GAP if self.is_marked else REF
        if "formula" in name or name == "math":
            return formula(child)
        mark = REF * self._cites(child)
        if name in SKIP and not self._is_in_words(child, name):
            return mark or GAP
        said = self._text(child) + mark
        return INSIDE + said + INSIDE if name in ("p", "title") else said

    def _is_in_words(self, child: Element, name: str) -> bool:
        """Whether a reference is part of its sentence: "Table 2", "Smith et al."."""
        said = self._text(child) if name == "xref" else ""
        return bool(re.search(r"[^\W\d_]{2}", said)) or self.is_tei and bool(said) and not self._cites(child)
