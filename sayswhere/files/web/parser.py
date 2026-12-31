# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""A page of HTML, tag by tag."""

from __future__ import annotations

from html.parser import HTMLParser

from ...text import GAP, REF
from ..listing import HEADING
from ..powers import raised
from .blocks import Blocks
from .formulas import NO_LINE, in_a_line, typed
from .tags import BLOCK, HEADS, SKIP, STACKED, is_apart


class Formula:
    """A formula that is open: as its author typed it, and the letters by which MathML shows it."""

    def __init__(self, said: str):
        self.tex, self.letters = said, ""
        self.said = bool(said)
        self.into = "letters"

    def begin(self, tag: str, attributes: dict[str, str]) -> None:
        if tag == "annotation" and "tex" in attributes.get("encoding", ""):
            self.into = "tex"
        else:
            self.into = "" if tag in ("annotation", "annotation-xml") else "letters"
        self.letters += NO_LINE * (tag in STACKED)

    def add(self, data: str) -> None:
        if self.into == "letters":
            self.letters += data
        elif self.into == "tex" and not self.said:
            self.tex += data

    def text(self) -> str:
        return typed(self.tex) if self.tex else in_a_line(self.letters)


class Parser(HTMLParser):
    """Gives the text to `blocks`, and leaves out what is none: scripts, menus, the list of references."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.title, self.meta = "", {}
        self.blocks = Blocks()
        self._skipped = 0  # how many tags are open whose content is never text
        self._in_title = False
        self._in_link = False  # to another page
        self._raised: int | None = None  # where the raised text that is open began
        self._away, self._of = 0, ""  # how deep in a part that is no text of the page, and the tag of that part
        self._formula: Formula | None = None

    def close(self) -> None:
        super().close()
        self.blocks.end()
        self.blocks.end_list()

    def handle_starttag(self, tag, attrs):
        attributes = {name.lower(): (value or "") for name, value in attrs}
        if self._away:
            self._away += tag == self._of
        elif is_apart(tag, attributes):
            self._away, self._of = 1, tag
            self.blocks.add(GAP)
        elif tag == "meta":
            self._note(attributes)
        else:
            self._begin(tag, attributes)

    def handle_endtag(self, tag):
        if self._away:
            self._away -= tag == self._of
            return
        if tag == "title":
            self._in_title = False
        if tag in SKIP and self._skipped:
            self._end_skipped(tag)
        elif tag == "a":
            self._in_link = False
        elif tag == "sup" and self._raised is not None:
            self._end_raised()
        elif tag in BLOCK:
            self._end_block(tag in HEADS)

    def handle_data(self, data):
        if self._away:
            return
        if self._in_title:
            self.title += data
        if self._formula:
            self._formula.add(data)
        if not self._skipped:
            self.blocks.add(data, self._in_link)

    def _note(self, attributes: dict[str, str]) -> None:
        name = (attributes.get("name") or attributes.get("property") or attributes.get("http-equiv") or "").lower()
        if name and "content" in attributes:
            self.meta.setdefault(name, attributes["content"])

    def _begin(self, tag: str, attributes: dict[str, str]) -> None:
        if tag == "body":
            self._skipped = 0  # whatever the head left open, the body is content
        elif tag == "title":
            self._in_title = not self.title
        if self._formula:
            self._formula.begin(tag, attributes)
        if tag in SKIP:
            self._formula = Formula(attributes.get("alttext", "")) if tag == "math" else self._formula
            self.blocks.add(GAP)
            self._skipped += 1
        else:
            self._begin_text(tag, attributes)

    def _begin_text(self, tag: str, attributes: dict[str, str]) -> None:
        if tag in HEADS:
            self.blocks.end_list()
        if tag in BLOCK:
            self.blocks.end()
        elif tag == "a":
            self._in_link = bool(attributes.get("href")) and not attributes["href"].startswith("#")
        elif tag == "sup" and not self._skipped:
            self._raised = len(self.blocks.parts)
        elif tag == "br":
            self.blocks.add("\n")
        elif tag in ("td", "th"):
            self.blocks.add(GAP + " ")

    def _end_skipped(self, tag: str) -> None:
        self._skipped -= 1
        if tag == "math" and self._formula:
            formula, self._formula = self._formula, None
            if not self._skipped:
                self.blocks.add(formula.text())

    def _end_raised(self) -> None:
        """A power stays, the number of a reference goes."""
        parts, start = self.blocks.parts, self._raised
        above = "".join(parts[start:]).strip().strip("[]()")
        mark = raised("".join(parts[max(0, start - 3) : start]), above)
        if mark != above:
            parts[start:] = [GAP + mark + GAP if mark.startswith("^") else REF]
        self._raised = None

    def _end_block(self, is_heading: bool) -> None:
        said = self.blocks.end(is_heading)
        if is_heading and HEADING.match(" ".join(said.split())):
            self.blocks.begin_list()
