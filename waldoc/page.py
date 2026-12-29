# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""A web page as text: its title, its paragraphs, and its signals against text and data mining. Only the standard library
parses it.

In the text a GAP stands where something was left out, such as the raised number of a reference or a formula: the browser
finds words on the page only where nothing between them is missing."""

from __future__ import annotations

import re
from html.parser import HTMLParser

from .documents import raised
from .sentences import GAP, REF

FORMULA = GAP + "\u2026" + GAP  # what stands for a formula
# Content that is never part of a page's text.
_SKIP = {"script", "style", "noscript", "template", "svg", "head", "nav", "header", "footer", "aside", "form", "button", "select",
         "iframe", "math"}
_BLOCK = {"p", "div", "section", "article", "main", "li", "ul", "ol", "h1", "h2", "h3", "h4", "h5", "h6", "tr", "table",
          "blockquote", "pre", "hr", "dd", "dt", "figcaption", "caption"}


class _Parser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title, self.meta = "", {}
        self.parts: list[str] = []
        self._skip = 0
        self._in_title = False
        self._sup: int | None = None  # where the raised text that is open began

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v or "") for k, v in attrs}
        if tag == "meta":
            name = (a.get("name") or a.get("property") or a.get("http-equiv") or "").lower()
            if name and "content" in a:
                self.meta.setdefault(name, a["content"])
            return
        if tag == "body":
            self._skip = 0  # whatever the head left open, the body is content
        if tag == "title":
            self._in_title = not self.title
        if tag in _SKIP:
            self.parts.append(FORMULA if tag == "math" else GAP)
            self._skip += 1
            return
        if tag == "sup" and not self._skip:
            self._sup = len(self.parts)
        if tag in _BLOCK:
            self.parts.append("\n\n")
        elif tag == "br":
            self.parts.append("\n")
        elif tag in ("td", "th"):
            self.parts.append(GAP + " ")

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False
        if tag in _SKIP and self._skip:
            self._skip -= 1
            return
        if tag == "sup" and self._sup is not None:
            above = "".join(self.parts[self._sup:]).strip().strip("[]()")
            mark = raised("".join(self.parts[:self._sup][-3:]), above)
            if mark != above:  # a power stays, the number of a reference goes
                self.parts[self._sup:] = [GAP + mark + GAP if mark.startswith("^") else REF]
            self._sup = None
        if tag in _BLOCK:
            self.parts.append("\n\n")

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        if not self._skip:
            self.parts.append(data)


class Page:
    """A page, read: its title, its text, a paragraph between empty lines, and what its meta tags say."""

    def __init__(self, title: str, text: str, meta: dict[str, str]):
        self.title, self.text, self.meta = title, text, meta

    @property
    def tdm_reservation(self) -> int | None:
        """The page's own TDMRep value from its meta tag: 1, 0 or unset."""
        value = self.meta.get("tdm-reservation", "").strip()
        return int(value) if value in ("0", "1") else None

    @property
    def robots(self) -> set[str]:
        return {w.strip().lower() for w in self.meta.get("robots", "").split(",") if w.strip()}


def tidied(text: str) -> str:
    """One gap where several things were left out side by side, no space before a full stop or a comma, and no brackets
    around nothing."""
    one = lambda m: REF if REF in m.group() else GAP  # noqa: E731
    text = re.sub(rf"[(\[](?=[^)\]]*[{GAP}{REF}])[\s{GAP}{REF},;\u2013-]*[)\]]", one, text)
    text = re.sub(rf"[ {GAP}{REF}]*[{GAP}{REF}][ {GAP}{REF}]*", lambda m: one(m) + (" " if " " in m.group() else ""), text)
    return re.sub(rf"([{GAP}{REF}]) (?=[.,;:)\]])", r"\1", text)


def parse_html(html: str) -> Page:
    parser = _Parser()
    parser.feed(html)
    parser.close()
    text = tidied(re.sub(f"\n[{GAP}{REF} ]+|[{GAP} ]+\n", "\n", "".join(parser.parts)))
    lines = [re.sub(r"[ \t\r\f\v\u00a0]+", " ", line).strip() for line in text.split("\n")]
    blocks = [" ".join(block.split("\n")) for block in re.split(r"\n{2,}", "\n".join(lines).strip("\n")) if block]
    title = " ".join(parser.title.split()) or parser.meta.get("og:title", "").strip()
    return Page(title, "\n\n".join(blocks), parser.meta)


def parse_text(text: str) -> Page:
    text = text.replace("\r\n", "\n").strip()
    return Page(text.split("\n", 1)[0][:200], text, {})


def sniff_charset(head: bytes) -> str | None:
    m = re.search(rb"<meta[^>]+charset=[\"']?([A-Za-z0-9_\-]+)", head[:4096], re.I)
    return m.group(1).decode("ascii", "replace") if m else None
