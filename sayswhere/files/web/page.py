# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""A page of the web as text."""

from __future__ import annotations

import re

from ...text import GAP, REF
from .parser import Parser


class Page:
    """A page, read: its title, its text, a paragraph between empty lines, and what its meta tags say."""

    def __init__(self, title: str, text: str, meta: dict[str, str]):
        self.title, self.text, self.meta = title, text, meta

    @property
    def tdm_reservation(self) -> int | None:
        """The page's own TDMRep value from its meta tag: 1, 0 or unset."""
        value = self.meta.get("tdm-reservation", "").strip()
        return int(value) if value in ("0", "1") else None


def tidied(text: str) -> str:
    """One gap where several things were left out side by side, no space before a full stop or a comma, and no brackets
    around nothing."""

    def one(m):
        return REF if REF in m.group() else GAP

    text = re.sub(rf"[(\[](?=[^)\]]*[{GAP}{REF}])[\s{GAP}{REF},;\u2013-]*[)\]]", one, text)
    text = re.sub(
        rf"[ {GAP}{REF}]*[{GAP}{REF}][ {GAP}{REF}]*", lambda m: one(m) + (" " if " " in m.group() else ""), text
    )
    return re.sub(rf"([{GAP}{REF}]) (?=[.,;:)\]])", r"\1", text)


def parse_html(html: str) -> Page:
    parser = Parser()
    parser.feed(html)
    parser.close()
    text = tidied(re.sub(f"\n[{GAP}{REF} ]+|[{GAP} ]+\n", "\n", "".join(parser.blocks.parts)))
    lines = [re.sub(r"[ \t\r\f\v\u00a0]+", " ", line).strip() for line in text.split("\n")]
    blocks = [" ".join(block.split("\n")) for block in re.split(r"\n{2,}", "\n".join(lines).strip("\n")) if block]
    title = " ".join(parser.title.split()) or parser.meta.get("og:title", "").strip()
    return Page(title, "\n\n".join(blocks), parser.meta)


def parse_text(text: str) -> Page:
    text = text.replace("\r\n", "\n").strip()
    return Page(text.split("\n", 1)[0][:200], text, {})


def is_html(name: str, data: bytes) -> bool:
    """Whether a file is a page that a person saved, by its name or by how it begins."""
    return name.lower().endswith((".html", ".htm", ".xhtml")) or bool(
        re.match(
            rb"(?:\xef\xbb\xbf)?\s*(?:<\?xml[^>]*>\s*|<!--.*?-->\s*)*<(?:!doctype\s+html|html)\b",
            data[:4096],
            re.I | re.S,
        )
    )


def decoded(data: bytes, charset: str = "") -> str:
    """The bytes of a page as text, in the encoding that its server or the page itself names."""
    named = re.search(rb"<meta[^>]+charset=[\"']?([A-Za-z0-9_\-]+)", data[:4096], re.I)
    try:
        return data.decode(charset or (named[1].decode("ascii") if named else "utf-8"), "replace")
    except LookupError:
        return data.decode("utf-8", "replace")
