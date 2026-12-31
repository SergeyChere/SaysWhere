# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""A paper in XML: in JATS, the format of PubMed Central, or in TEI, which GROBID makes of a PDF.

    paper_text(xml)     # its title and its paragraphs
    listed(xml)         # its list of references, each entry as a record of the work

Only the standard library parses it."""

from __future__ import annotations

import html
import re
import xml.etree.ElementTree as ElementTree
from xml.sax.saxutils import escape

from .documents import raised
from .page import in_a_line, tidied, typed
from .sentences import GAP, REF

# What a paper's text is not: the numbers of references, tables, figures and long formulas; and what is printed with it,
# reviews,
# say, and letters. The names are those of JATS; TEI has others for the same things.
OTHERS = {"sub-article", "response"}
TEI = {
    "head": "title",
    "ref": "xref",
    "listbibl": "ref-list",
    "figure": "fig",
    "note": "fn-group",
    "title": "article-title",
    "formula": "disp-formula",
}
PAPER_SKIP = {
    "xref",
    "table-wrap",
    "fig",
    "table",
    "ref-list",
    "supplementary-material",
    "disp-formula",
    "inline-formula",
    "tex-math",
    "label",
    "object-id",
    "journal-meta",
    "contrib-group",
    "aff",
    "author-notes",
    "history",
    "permissions",
    "funding-group",
    "back",
    "fn-group",
    "ack",
    "glossary",
    "app-group",
}
# stands, until a paper is cut into paragraphs, where one that is inside another begins and where it ends
INSIDE = "\ue003"


def parsed_xml(data: bytes):
    try:
        return ElementTree.fromstring(data)
    # a document type with named characters, such as &nbsp;, which XML alone does not know
    except ElementTree.ParseError:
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
        one, two = (
            part if re.fullmatch(r"[-\u2212]?\w+|\(.*\)|\S", part) else f"({part})" for part in map(str.strip, inside)
        )
        return one + {"msup": "^", "msub": "_", "mfrac": "/"}[name] + two
    if name == "mspace":
        return " "
    return (
        "".join(inside)
        if name in ("math", "mrow", "mstyle", "mpadded", "semantics")
        else f"\u221a({''.join(inside)})"
        if name == "msqrt"
        else "\0"
    )


def formula(element) -> str:
    """A formula of a paper in XML, if it is short: as its author typed it, or as MathML has it, or in plain letters."""
    inside = {name_of(child): child for child in reversed(list(element.iter()))}
    if "tex-math" in inside:
        said = "".join(inside["tex-math"].itertext())
        return typed(re.sub(r"\\[()\[\]]", " ", said.split("\\begin{document}")[-1].split("\\end{document}")[0]))
    return in_a_line(mathml(inside["math"]) if "math" in inside else "".join(element.itertext()))


def paper_text(xml: bytes) -> tuple[str, str]:
    """The title and the paragraphs of a paper in JATS, the format of PubMed Central, or in TEI, which GROBID makes of a
    PDF: the abstract and the body, without the numbers of references, tables, figures and long formulas, a gap where
    each of them stood, and without the reviews and the letters that are printed with it. Headings and paragraphs inside
    a paragraph, those of a box or a list, stand apart from it."""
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
            # 10^5; or the number of a reference or a note
            if above and (mark := raised("".join(parts)[-60:], above)) != above:
                parts.append(GAP + mark + GAP if mark.startswith("^") else GAP if marked else REF)
            elif "formula" in local(child) or local(child) == "math":
                parts.append(formula(child))
            # "Table 2", "Smith et al." are words
            elif (
                local(child) not in PAPER_SKIP
                or re.search(r"[^\W\d_]{2}", inside)
                or tei is not None
                and inside
                and not cites(child)
            ):
                said = (inside or text_of(child)) + REF * cites(child)
                parts.append(INSIDE + said + INSIDE if local(child) in ("p", "title") else said)
            else:
                parts.append(REF if cites(child) else GAP)
            # GROBID marks the sentences, and leaves out the space between them
            parts.append(" " * (tei is not None and local(child) == "s") + (child.tail or ""))
        return "".join(parts)

    def paragraphs(element, out: list[str]) -> None:
        for child in element:
            name = local(child)
            if name in PAPER_SKIP | OTHERS:
                continue
            if name in ("p", "title"):  # a box or a list inside it has paragraphs of its own
                lines = [
                    tidied(" ".join(part.split())).strip(" " + GAP).lstrip(REF + " ")
                    for part in text_of(child).split(INSIDE)
                ]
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


# ---- its list of references
# ----------------------------------------------------------------------------------------------


def listed(xml: bytes) -> list[dict]:
    """The list of references of a paper: each as a record of the work, "title", "people", "year", "journal", "volume",
    "pages" and "ids", as far as they are marked there, and "said", its words. What is not marked has to be read out of
    the words."""
    of = {"ref": of_jats, "biblstruct": of_tei}
    lists = [place for place in parsed_xml(xml).iter() if name_of(place) in ("ref-list", "listbibl")]
    return [
        record for place in lists for one in place if name_of(one) in of and (record := of[name_of(one)](one))["said"]
    ]


def of_jats(entry) -> dict:
    def said(*names):
        return next((text for name in names for one in inside(entry, name) if (text := plain(one))), "")

    editors = {
        who for one in inside(entry, "person-group") if one.get("person-group-type") == "editor" for who in one.iter()
    }
    people = [
        signed(who, "surname", "given-names")
        for who in entry.iter()
        if name_of(who) in ("name", "string-name") and who not in editors
    ]
    title, journal = said("article-title", "chapter-title"), said("source")
    if not title:  # a book
        title, journal = journal, ""
    numbers = {one.get("pub-id-type", ""): plain(one) for one in inside(entry, "pub-id")}
    pages = "-".join(filter(None, (said("fpage", "elocation-id"), said("lpage"))))
    return record_of(
        title,
        people,
        said("year"),
        journal,
        said("volume"),
        pages,
        numbers,
        said("mixed-citation", "citation", "nlm-citation"),
    )


def of_tei(entry) -> dict:
    # of the article, the book ("m") or the journal
    titles = {one.get("level", ""): plain(one) for one in reversed(inside(entry, "title"))}
    title = next((titles[level] for level in ("a", "m", "") if titles.get(level)), "")
    journal = next((titles[level] for level in ("j", "m") if titles.get(level, title) != title), "")
    scope = {one.get("unit", ""): one.get("from") or plain(one) for one in reversed(inside(entry, "biblscope"))}
    people = [signed(who, "surname", "forename") for who in inside(entry, "persname")]
    year = next((one.get("when", "") for one in inside(entry, "date") if one.get("when")), "")
    numbers = {one.get("type", "").lower(): plain(one) for one in inside(entry, "idno")}
    words = next((plain(one) for one in inside(entry, "note") if one.get("type") == "raw_reference"), "")
    return record_of(title, people, year, journal, scope.get("volume", ""), scope.get("page", ""), numbers, words)


def record_of(
    title: str, people: list[str], year: str, journal: str, volume: str, pages: str, numbers: dict, words: str
) -> dict:
    known = {
        "title": title.rstrip(" ."),
        "people": [*dict.fromkeys(filter(None, people))],
        "year": int(year[:4]) if year[:4].isdecimal() else None,
        "journal": journal.rstrip(" ."),
        "volume": volume,
        "pages": pages,
        "ids": {kind: numbers[kind] for kind in ("doi", "pmid", "pmcid", "arxiv") if numbers.get(kind)},
    }
    return {**known, "said": words or written(known)}


def written(one: dict) -> str:
    """A record as a reference is written: "Smith J, Lee B. Title. Journal. 2010;12:3-9"."""
    people = []
    for family, _, given in (who.partition(", ") for who in one["people"]):
        initials = "".join(name[0] for name in re.findall(r"[^\W\d_]+", given))
        people.append(f"{family} {initials}".strip())
    place = str(one["year"] or "") + f";{one['volume']}" * bool(one["volume"]) + f":{one['pages']}" * bool(one["pages"])
    return " ".join(f"{part}." for part in (", ".join(people), one["title"], one["journal"], place) if part)


def inside(element, name: str) -> list:
    return [one for one in element.iter() if name_of(one) == name]


def plain(element) -> str:
    return " ".join("".join(element.itertext()).split())


def signed(who, family: str, given: str) -> str:
    """A name as "Family, Given"."""
    return ", ".join(filter(None, (" ".join(map(plain, inside(who, part))) for part in (family, given))))
