# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""A paper in XML: in JATS, the format of PubMed Central, or in TEI, which GROBID makes of a PDF.

    paper_text(xml)     # its title and its paragraphs

Only the standard library parses it."""

from __future__ import annotations

import html
import re
import xml.etree.ElementTree as ElementTree
from xml.sax.saxutils import escape

from .documents import raised
from .page import in_a_line, tidied, typed
from .sentences import GAP, REF

# What a paper's text is not: the numbers of references, tables, figures and long formulas; and what is printed with it, reviews,
# say, and letters. The names are those of JATS; TEI has others for the same things.
OTHERS = {"sub-article", "response"}
TEI = {"head": "title", "ref": "xref", "listbibl": "ref-list", "figure": "fig", "note": "fn-group", "title": "article-title", "formula": "disp-formula"}
PAPER_SKIP = {"xref", "table-wrap", "fig", "table", "ref-list", "supplementary-material", "disp-formula", "inline-formula", "tex-math", "label",
             "object-id", "journal-meta", "contrib-group", "aff", "author-notes", "history", "permissions", "funding-group", "back",
             "fn-group", "ack", "glossary", "app-group"}
INSIDE = "\ue003"  # stands, until a paper is cut into paragraphs, where one that is inside another begins and where it ends


def parsed_xml(data: bytes):
    try:
        return ElementTree.fromstring(data)
    except ElementTree.ParseError:  # a document type with named characters, such as &nbsp;, which XML alone does not know
        text = re.sub(r"<!DOCTYPE[^>\[]*(?:\[[^\]]*\])?[^>]*>", "", data.decode("utf-8", "replace"), count=1)

        def named(found) -> str:
            if found[1] in ("amp", "lt", "gt", "quot", "apos"):
                return found[0]
            character = html.unescape(found[0])
            return escape(character) if character != found[0] else " "

        return ElementTree.fromstring(re.sub(r"&([A-Za-z][A-Za-z0-9]*);", named, text).encode("utf-8"))


def name_of(element) -> str:
    """The name of an element of XML without its namespace, in small letters; "" of a comment."""
    return element.tag.rsplit("}", 1)[-1].lower() if isinstance(element.tag, str) else ""


def mathml(element) -> str:
    """A formula of MathML as a person would type it; "\\0" for a part of it that no line holds."""
    name = name_of(element)
    if name in ("mi", "mn", "mo", "mtext", "ms"):
        said = " ".join("".join(element.itertext()).translate(dict.fromkeys((0x2061, 0x2062, 0x2063))).split())
        return f" {said} " if len(said) > 1 and said.isalpha() else said
    inside = [mathml(child) for child in element if name_of(child) not in ("annotation", "annotation-xml")]
    if name in ("msup", "msub", "mfrac") and len(inside) == 2:
        one, two = (part if re.fullmatch(r"[-\u2212]?\w+|\(.*\)|\S", part) else f"({part})" for part in map(str.strip, inside))
        return one + {"msup": "^", "msub": "_", "mfrac": "/"}[name] + two
    if name == "mspace":
        return " "
    return "".join(inside) if name in ("math", "mrow", "mstyle", "mpadded", "semantics") else f"\u221a({''.join(inside)})" if name == "msqrt" else "\0"


def formula(element) -> str:
    """A formula of a paper in XML, if it is short: as its author typed it, or as MathML has it, or in plain letters."""
    inside = {name_of(child): child for child in reversed(list(element.iter()))}
    if "tex-math" in inside:
        said = "".join(inside["tex-math"].itertext())
        return typed(re.sub(r"\\[()\[\]]", " ", said.split("\\begin{document}")[-1].split("\\end{document}")[0]))
    return in_a_line(mathml(inside["math"]) if "math" in inside else "".join(element.itertext()))


def paper_text(xml: bytes) -> tuple[str, str]:
    """The title and the paragraphs of a paper in JATS, the format of PubMed Central, or in TEI, which GROBID makes of a PDF: the
    abstract and the body, without the numbers of references, tables, figures and long formulas, a gap where each of them
    stood, and without the reviews and the letters that are printed with it. Headings and paragraphs inside a paragraph, those of
    a box or a list, stand apart from it."""
    root = parsed_xml(xml)
    tei = next((element for element in root.iter() if name_of(element) == "tei"), None)
    root = root if tei is None else tei

    def local(element) -> str:
        name = name_of(element)
        return name if tei is None else TEI.get(name, name)

    def inside_it(element):
        yield element
        for child in element:
            if local(child) not in OTHERS:
                yield from inside_it(child)

    def cites(element) -> bool:
        return local(element) == "xref" and (element.get("ref-type") or element.get("type")) == "bibr"

    marked = any(map(cites, root.iter()))

    def text_of(element) -> str:
        parts = [element.text or ""]
        for child in element:
            inside = text_of(child) if local(child) == "xref" else ""
            above = text_of(child).strip() if local(child) == "sup" else ""
            if above and (mark := raised("".join(parts)[-60:], above)) != above:  # 10^5; or the number of a reference or a note
                parts.append(GAP + mark + GAP if mark.startswith("^") else GAP if marked else REF)
            elif "formula" in local(child) or local(child) == "math":
                parts.append(formula(child))
            elif local(child) not in PAPER_SKIP or re.search(r"[^\W\d_]{2}", inside) or tei is not None and inside and not cites(child):  # "Table 2", "Smith et al." are words
                said = (inside or text_of(child)) + REF * cites(child)
                parts.append(INSIDE + said + INSIDE if local(child) in ("p", "title") else said)
            else:
                parts.append(REF if cites(child) else GAP)
            parts.append(" " * (tei is not None and local(child) == "s") + (child.tail or ""))  # GROBID marks the sentences, and leaves out the space between them
        return "".join(parts)

    def paragraphs(element, out: list[str]) -> None:
        for child in element:
            name = local(child)
            if name in PAPER_SKIP | OTHERS:
                continue
            if name in ("p", "title"):  # a box or a list inside it has paragraphs of its own
                lines = [tidied(" ".join(part.split())).strip(" " + GAP).lstrip(REF + " ") for part in text_of(child).split(INSIDE)]
                out += filter(None, lines)
            else:
                paragraphs(child, out)

    title, out = "", []
    for element in inside_it(root):
        name = local(element)
        if name == "article-title" and not title:
            title = " ".join(re.sub(f"[{GAP}{REF}]", "", text_of(element)).split())
        elif name in ("abstract", "body"):
            paragraphs(element, out)
    return title, "\n\n".join(out)


def listed(xml: bytes) -> list[dict]:
    """The list of references of a paper: each as a record of the work, "title", "people", "year", "journal", "volume", "pages" and "ids",
    as far as they are marked there, and "said", its words. What is not marked has to be read out of the words."""
    root, out = parsed_xml(xml), []
    for place in root.iter():
        if name_of(place) in ("ref-list", "listbibl"):
            for one in place:
                if name_of(one) in ("ref", "biblstruct") and (record := cited(one))["said"]:
                    out.append(record)
    return out


def cited(entry) -> dict:
    """One entry of such a list."""
    is_tei = name_of(entry) == "biblstruct"
    inside = lambda name: [one for one in entry.iter() if name_of(one) == name]  # noqa: E731
    said = lambda *names: next((text for name in names for one in inside(name) if (text := plain(one))), "")  # noqa: E731
    if is_tei:
        titles = {one.get("level", ""): plain(one) for one in reversed(inside("title"))}
        scope = {one.get("unit", ""): one.get("from") or plain(one) for one in reversed(inside("biblscope"))}
        people = [signed(who, "surname", "forename") for who in inside("persname")]
        title = next((titles[level] for level in ("a", "m", "") if titles.get(level)), "")
        journal = next((titles[level] for level in ("j", "m") if titles.get(level, title) != title), "")
        year, volume, pages = next((one.get("when", "") for one in inside("date") if one.get("when")), ""), scope.get("volume", ""), scope.get("page", "")
        numbers = {one.get("type", "").lower(): plain(one) for one in inside("idno")}
        words = next((plain(one) for one in inside("note") if one.get("type") == "raw_reference"), "")
    else:
        editors = {who for one in inside("person-group") if one.get("person-group-type") == "editor" for who in one.iter()}
        people = [signed(who, "surname", "given-names") for who in entry.iter() if name_of(who) in ("name", "string-name") and who not in editors]
        title, journal = said("article-title", "chapter-title"), said("source")
        title, journal = (title, journal) if title else (journal, "")  # a book
        year, volume, pages = said("year"), said("volume"), "-".join(filter(None, (said("fpage", "elocation-id"), said("lpage"))))
        numbers = {one.get("pub-id-type", ""): plain(one) for one in inside("pub-id")}
        words = said("mixed-citation", "citation", "nlm-citation")
    known = {"title": title.rstrip(" ."), "people": [*dict.fromkeys(filter(None, people))], "year": int(year[:4]) if year[:4].isdecimal() else None, "journal": journal.rstrip(" ."),
             "volume": volume, "pages": pages, "ids": {kind: numbers[kind] for kind in ("doi", "pmid", "pmcid", "arxiv") if numbers.get(kind)}}
    return {**known, "said": words or written(known)}


def plain(element) -> str:
    return " ".join("".join(element.itertext()).split())


def signed(who, family: str, given: str) -> str:
    """A name as "Family, Given"."""
    return ", ".join(filter(None, (" ".join(plain(one) for one in who.iter() if name_of(one) == part) for part in (family, given))))


def written(one: dict) -> str:
    """A record as a reference is written: "Smith J, Lee B. Title. Journal. 2010;12:3-9"."""
    people = ", ".join(" ".join((family, "".join(name[0] for name in re.findall(r"[^\W\d_]+", given)))).strip() for family, _, given in (who.partition(", ") for who in one["people"]))
    place = "".join((str(one["year"] or ""), f";{one['volume']}" if one["volume"] else "", f":{one['pages']}" if one["pages"] else ""))
    return " ".join(f"{part}." for part in (people, one["title"], one["journal"], place) if part)
