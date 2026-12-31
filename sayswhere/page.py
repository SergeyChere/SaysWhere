# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""A web page as text: its title, its paragraphs, and its signals against text and data mining. Only the standard library
parses it.

In the text a GAP stands where something was left out, such as the raised number of a reference or a long formula, and around
what is written otherwise than on the page, a short formula or a power: the browser finds words on the page only where
nothing between them is missing. What says nothing of the subject is left out: menus, what is nothing but links, and the
page's own list of references."""

from __future__ import annotations

import re
from html.parser import HTMLParser

from .documents import HEADING, raised
from .sentences import GAP, REF

# what stands for a formula that is longer than TYPED characters, or has no plain way to be typed
FORMULA = GAP + "\u2026" + GAP
TYPED = 40
SIGNS = {
    "leq": "\u2264",
    "le": "\u2264",
    "leqslant": "\u2264",
    "geq": "\u2265",
    "ge": "\u2265",
    "geqslant": "\u2265",
    "neq": "\u2260",
    "ne": "\u2260",
    "approx": "\u2248",
    "times": "\u00d7",
    "cdot": "\u00b7",
    "pm": "\u00b1",
    "sim": "\u223c",
    "to": "\u2192",
    "rightarrow": "\u2192",
    "infty": "\u221e",
    "in": "\u2208",
    "ldots": "\u2026",
    "dots": "\u2026",
    "cdots": "\u2026",
    "alpha": "α",
    "beta": "β",
    "gamma": "γ",
    "delta": "δ",
    "epsilon": "ε",
    "varepsilon": "ε",
    "lambda": "λ",
    "mu": "μ",
    "pi": "π",
    "rho": "ρ",
    "sigma": "σ",
    "tau": "τ",
    "chi": "χ",
    "omega": "ω",
    "theta": "θ",
    "phi": "φ",
    "varphi": "φ",
    "Delta": "Δ",
    "Omega": "Ω",
    "Theta": "Θ",
    "degree": "\u00b0",
    "circ": "\u00b0",
    "sqrt": "\u221a",
    "sum": "\u2211",
    "prod": "\u220f",
    "int": "\u222b",
}
# What a page marks as no text of its own: its list of references, by LaTeXML (arXiv) or in DPUB-ARIA, and a command of
# LaTeX
# that the conversion did not know.
APART = {"ltx_bibliography", "ltx_ERROR", "doc-bibliography"}
# the role of a part that is what the tags aside, nav, header and footer are: PubMed Central has its disclaimer so
BESIDE = {"complementary", "navigation", "banner", "contentinfo", "search"}
# a block of fewer words, more of whose letters are links to other pages, is a menu (Kohlschuetter and others, 2010)
LINKED, FEW = 0.6, 25
# Content that is never part of a page's text.
_SKIP = {
    "script",
    "style",
    "noscript",
    "template",
    "svg",
    "head",
    "nav",
    "header",
    "footer",
    "aside",
    "form",
    "button",
    "select",
    "iframe",
    "math",
}
_BLOCK = {
    "p",
    "div",
    "section",
    "article",
    "main",
    "li",
    "ul",
    "ol",
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
    "tr",
    "table",
    "blockquote",
    "pre",
    "hr",
    "dd",
    "dt",
    "figcaption",
    "caption",
}


def typed(tex: str) -> str:
    """A short formula of LaTeX as a person would type it, "0.5n", "n^2", "p\u22640.05", with a gap on either side;
    FORMULA for another."""
    tex = re.sub(
        r"\\(?:(?:display|text|script)style\b|(?:left|right|big[lr]?|Big[lr]?)(?![A-Za-z])|(?:quad|qquad)\b|[,;:! ])",
        " ",
        tex,
    )
    tex = re.sub(
        r"\\(?:math(?:rm|bf|it|sf|tt|cal|bb|frak|scr)|text(?:rm|it|bf)?|operatorname\*?|mbox|boldsymbol"
        r"|bm)\s*\{([^{}]*)\}",
        r"\1",
        tex,
    )
    tex = re.sub(r"([_^])\s*\{\s*(-?\w+)\s*\}", r"\1\2", tex)
    tex = re.sub(r"\\[tdc]?frac\s*\{([^{}]*)\}\s*\{([^{}]*)\}", r"\1/\2", tex)
    tex = re.sub(
        r"\\([A-Za-z]+)",
        lambda m: (
            SIGNS.get(m[1])
            or (f" {m[1]} " if m[1] in ("log", "ln", "exp", "min", "max", "sin", "cos", "tan", "Pr", "mod") else "\0")
        ),
        tex,
    )
    tex = re.sub(r"([_^])\{([^{}]*)\}", r"\1(\2)", tex.replace("\\%", "%").replace("\\{", "(").replace("\\}", ")"))
    return in_a_line(re.sub(r"[{}$]|~", " ", tex).replace("^(\u00b0)", "\u00b0").replace("^\u00b0", "\u00b0"))


def in_a_line(said: str) -> str:
    """A formula that was typed, its spaces put right, with a gap on either side; FORMULA for one that is long, or has a
    part that no line holds: "\\0", or what is left of LaTeX."""
    said = re.sub(
        r"\s*([=<>+\u2260\u2264\u2265\u2248\u223c\u00d7\u00b1/^_-])\s*|(?<=[(\[])\s+|\s+(?=[)\],])",
        r"\1",
        " ".join(said.split()),
    )
    return GAP + said + GAP if 0 < len(said) <= TYPED and not re.search(r"[\\\0&]", said) else FORMULA


class _Parser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title, self.meta = "", {}
        self.parts: list[str] = []
        self._skip = 0
        self._in_title = False
        self._sup: int | None = None  # where the raised text that is open began
        self._away, self._of = 0, ""  # how deep in a part that is no text of the page, and the tag of that part
        self._math: dict | None = None  # the formula that is open: "tex", as its author typed it, and its "letters"
        # in a link to another page; of the open block, the letters in links, and where it began
        self._link, self._linked, self._from = False, 0, 0
        self._list: int | None = None  # where the part under a heading "References" began

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v or "") for k, v in attrs}
        if self._away:
            self._away += tag == self._of
            return
        if (
            APART & {*a.get("class", "").split(), a.get("role", "")}
            and tag not in _EMPTY
            or a.get("role") in BESIDE
            and tag in ("div", "section")
        ):
            self._away, self._of = 1, tag
            self.parts.append(GAP)
            return
        if tag == "meta":
            name = (a.get("name") or a.get("property") or a.get("http-equiv") or "").lower()
            if name and "content" in a:
                self.meta.setdefault(name, a["content"])
            return
        if tag == "body":
            self._skip = 0  # whatever the head left open, the body is content
        if tag == "title":
            self._in_title = not self.title
        if self._math:
            self._math["into"] = (
                ""
                if tag == "annotation-xml" or tag == "annotation" and "tex" not in a.get("encoding", "")
                else "tex"
                if tag == "annotation"
                else "letters"
            )
            self._math["letters"] += "\0" * (tag in _STACKED)
        if tag in _SKIP:
            if tag == "math":
                self._math = {"tex": "", "letters": "", "into": "letters", "said": a.get("alttext", "")}
            self.parts.append(GAP)
            self._skip += 1
            return
        if tag in _HEADS:
            self._no_list()
        if tag == "a":
            self._link = bool(a.get("href")) and not a["href"].startswith("#")
        if tag == "sup" and not self._skip:
            self._sup = len(self.parts)
        if tag in _BLOCK:
            self._end_block()
        elif tag == "br":
            self.parts.append("\n")
        elif tag in ("td", "th"):
            self.parts.append(GAP + " ")

    def handle_endtag(self, tag):
        if self._away:
            self._away -= tag == self._of
            return
        if tag == "title":
            self._in_title = False
        if tag in _SKIP and self._skip:
            self._skip -= 1
            if tag == "math" and self._math:
                tex, letters, self._math = self._math["said"] or self._math["tex"], self._math["letters"], None
                if not self._skip:
                    self.parts.append(typed(tex) if tex else in_a_line(letters))
            return
        if tag == "a":
            self._link = False
        if tag == "sup" and self._sup is not None:
            above = "".join(self.parts[self._sup :]).strip().strip("[]()")
            mark = raised("".join(self.parts[max(0, self._sup - 3) : self._sup]), above)
            if mark != above:  # a power stays, the number of a reference goes
                self.parts[self._sup :] = [GAP + mark + GAP if mark.startswith("^") else REF]
            self._sup = None
        if tag in _BLOCK:
            heading = "".join(self.parts[self._from :]) if tag in _HEADS else ""
            self._end_block(tag in _HEADS)
            if HEADING.match(" ".join(heading.split())):
                self._list = len(self.parts)

    def _end_block(self, heading: bool = False) -> None:
        """A block ends: a menu goes, with every other short one that is hardly more than links."""
        said = "".join(self.parts[self._from :])
        letters = len(re.sub(r"\s", "", said))
        if letters and not heading and self._linked > LINKED * letters and len(said.split()) < FEW:
            del self.parts[self._from :]
        self.parts.append("\n\n")
        self._linked, self._from = 0, len(self.parts)

    def _no_list(self) -> None:
        """What stood under a heading "References" goes when the next heading comes, or the end, if it is a list: most
        of its pieces give a year, a DOI or an address. An appendix behind it stays."""
        if self._list is not None:
            pieces = [
                piece for piece in "".join(self.parts[self._list :]).split("\n\n") if piece.strip(f" \n{GAP}{REF}")
            ]
            if 2 * sum(
                bool(re.search(r"\b(?:1[89]|20)\d\d\b|\b10\.\d{4,}/|https?://", piece)) for piece in pieces
            ) > len(pieces):
                del self.parts[self._list :]
                self._from = len(self.parts)
        self._list = None

    def close(self) -> None:
        super().close()
        self._end_block()
        self._no_list()

    def handle_data(self, data):
        if self._away:
            return
        if self._in_title:
            self.title += data
        if self._math and self._math["into"]:
            self._math[self._math["into"]] += data
        if not self._skip:
            self.parts.append(data)
            self._linked += len(re.sub(r"\s", "", data)) * self._link


_HEADS = {"h1", "h2", "h3", "h4", "h5", "h6"}
# tags that nothing closes
_EMPTY = {"img", "br", "hr", "input", "link", "source", "wbr", "col", "area", "embed", "track", "base", "meta"}
# what is not written in one line
_STACKED = {"msup", "msub", "msubsup", "mfrac", "msqrt", "mroot", "munder", "mover", "munderover", "mtable"}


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
