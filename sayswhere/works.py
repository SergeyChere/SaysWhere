# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""A cited work: whether it exists, whether it is the one that the reference describes, whether it was retracted, and its
text if it is open.

A reference is brought to its identifiers (a DOI, a PubMed or PubMed Central number, an arXiv number); one without any is
looked up at Crossref by its title, or, where it gives no title, by its first author, journal, year, volume and first page,
all of them together. One that Crossref does not have is looked for by its title at arXiv, at OpenAlex, with the person's key,
at Europe PMC, which has what PubMed has, and at Open Library, which has books. That none of them has a work says little of a
report or a web site; of a paper in a journal it says a lot. Then:

- a DOI that Crossref does not know is asked for at doi.org, which knows the DOIs of every agency: one that is nowhere is
  "no such DOI"; one that leads to another work than the reference describes is said to;
- its notices come from Crossref, which carries the Retraction Watch database;
- its text is the full text from Europe PMC, which serves PubMed Central's open-access papers to programs; else arXiv's
  page; else the page of an open copy that OpenAlex knows (it needs a free key), or what OpenAlex has read out of a PDF of the
  paper; else, and this is said, only the abstract.

What is sent out is the reference: an identifier or its own words (sent). Which references may be looked up is decided by
who asks (reader.Reader.look). Every service is asked at the pace it allows, whoever is needed soonest first, with a
User-Agent that names the program and the person's e-mail."""

from __future__ import annotations

import html
import itertools
import json
import re
import threading
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ElementTree
import zlib
from urllib.parse import quote, unquote, urlencode

from .compare import (
    HOW,
    JOINING,
    NEAR,
    NUMBERED,
    SAME,
    closest,
    compare,
    differs,
    elsewhere,
    fits,
    heavy,
    is_misspelt,
    may_be_one,
    pages_of,
    people_of,
    same_hands,
    same_signers,
    same_year,
)
from .documents import raised
from .entries import (
    ABBREVIATED,
    LOST,
    NO_DOI,
    PARTICLES,
    families,
    in_full,
    is_bare,
    is_paper,
    journal_in,
    never_listed,
    people_end,
    people_in,
    place_alone,
    place_in,
    signer,
    signers,
    spelt_out,
    title_at,
    title_in,
    unspoilt,
    whole,
    year_in,
    years_in,
)
from .fetch import Gate, agent
from .paper import listed, paper_text
from .sentences import GAP, REF, plainly

# the old ones of Wiley hold a "<857::AID-SIM777>", others "129<0569:CAALSH>"
DOI = re.compile(
    r"\b(10\.\d{4,9}/(?:\(SICI\)\S+?;2-[\w#@+]"
    r"|\d{4}-\d{3}[\dx]\([^\s()]*\)[\w:-]{1,20}[<\[]\S+?[>\]]\d\.\d\.[a-z]{2};2(?:-[\w#@+])?"
    r"|[^\s\"<>\u201d\u00bb]+))",
    re.I,
)
# which a DOI has none of but the plain one, and a file may
DASHES = dict.fromkeys([*range(0x2010, 0x2016), 0x2212], "-")
# as LaTeX prints them
ANGLES = {
    code: mark for mark, codes in (("<", (0x27E8, 0x2329, 0x3008)), (">", (0x27E9, 0x232A, 0x3009))) for code in codes
}
# what stands behind a DOI without a space, or in the address of a page: "/abstract", "?download=true", ".Epub",
# "PMID:33782057", "v1.full.pdf"
BEHIND_DOI = re.compile(
    r"\?[a-z]\w*=.*$|(?<!;2-)#\w+$|/(?:abstract|summary|full|full-?text|pdf|epdf|pdfdirect|meta|references|html"
    r"|epub)$|[.,;:\[(]+(?:epub|accessed|retrieved|available|e?-?issn|isbn)\b.*$"
    r"|[.,;:\[(]*pmc?id(?:\W.*)?$|(?<=\d)v\d+(?:\.(?:full|abstract|article-info))?(?:\.pdf|\.full-text)?$",
    re.I,
)
PMID = re.compile(r"(?:\bPMID:?\s*|pubmed\.ncbi\.nlm\.nih\.gov/|ncbi\.nlm\.nih\.gov/pubmed/)(\d{4,9})\b", re.I)
PMCID = re.compile(r"\bPMC\s?(\d{4,9})\b", re.I)
# a line's end may leave a space inside a number
ARXIV = re.compile(
    r"(?:\b(?:arXiv|CoRR)\b(?:\s+(?:preprint|e-?print))?\s*[:,]?\s*(?:abs/\s?)?|arxiv\.org/\s?(?:abs|pdf"
    r"|html)/\s?|10\.48550/arXiv\.\s?)(\d{4}\.\s?\d{4,5}|[a-z-]+(?:\.[A-Z]{2})?/\s?\d{7})",
    re.I,
)
# and as particle physicists write it, with nothing before it: "[1511.05967]", "[hep-ph/0603188]", or at the very end
BARE_ARXIV = re.compile(
    r"\[(\d{2}(?:0[1-9]|1[0-2])\.\d{4,5})(?:v\d+)?\]|(?<![\w/.-])((?:hep-(?:ph|th|ex|lat)|astro-ph|cond-mat|gr-qc"
    r"|nucl-(?:th|ex)|quant-ph|math-ph|math|physics|nlin|q-bio|cs)(?:\.[A-Z]{2})?/\d{7})(?!\d)"
    r"|(?<=,\s)(\d{2}(?:0[1-9]|1[0-2])\.\d{4,5})(?:v\d+)?\.?\s*$|(?<=[\s,])(?<!:\s)(\d{2}(?:0[1-9]"
    r"|1[0-2])\.\d{4,5})(?:v\d+)?\s*\[[a-z.-]+(?:[A-Z]{2})?\]"
)
# what names a work and says nothing of it: an address, a number, and the day when somebody looked
NAMES_ONLY = re.compile(
    r"https?://\S+|\b(?:doi:?\s*)?10\.\d{4,9}/\S+|\barXiv:\s*\S+|\bPMID:?\s*\d+|\bPMC\s?\d+|\b(?:available"
    r"|accessed|retrieved|viewed|visited|online)\b[^.;()\[\]]*",
    re.I,
)
PHYSICAL = re.compile(
    r"\b(?:(?:Phys(?:\.|ical\b)?\s*Rev(?:\.|iew\b)?,?\s*(?P<letter>Lett|[A-EX](?![a-z])|Res|Appl|Mater"
    r"|Fluids)?[a-z]*|PR(?P<short>[A-EXL]))|(?P<modern>Rev(?:\.|iews\b)\s*(?:of\s*)?Mod(?:\."
    r"|ern\b)\s*Phys(?:ics)?)|(?P<quantum>PRX\s*Quantum))"
    r"(?::?\s*Condens\. Matter Mater\. Phys)?[.,]*\s*(?:\(?(?:19|20)\d\d\)?[,;]?\s+)?(?:vol(?:ume"
    r"|\.)?\s*)?(?P<volume>\d{1,3})(?!\d)\s*(?:\([^()]{1,8}\)\s*){0,2}[,:]?\s*(?:no\.\s*\d{1,2}\s*[,:]?\s*)?(?:pp"
    r"?\.\s*)?(?P<page>[ABLR]?\d{1,6})\b(?!\s*\))"
)
RETRACTS = {"retraction", "withdrawal", "removal"}
MAX_ANSWER = 20_000_000  # bytes of one answer of a service
WORD = re.compile(r"\w+")
# "(Revised 2nd Edition)", "(Student Abstract)", "Boats / by Ann Roe"; not "of spin 1 / 2 particles"
PRINT = re.compile(
    r"\s*[\[(][^()\[\]]*\b(?:editions?|ed|vol(?:ume)?|abstract|reprint|paperback|hardcover|revised"
    r"|translated)\b[^()\[\]]*[\])]\s*$|\s+/\s+(?!\d)[^/]{3,80}$",
    re.I,
)
# "Chapter 7. Proof complexity", "7. Proof complexity", as Crossref has the titles of chapters
PART = re.compile(r"^(?:(?:chapter|section|part|kapitel|chapitre|глава)\s+[\dIVXLC]+\W+|\d{1,2}\.\s+)(?=\w)", re.I)
IN_LATEX = "log ln exp sin cos tan max min sup inf lim dim ker det deg mod gcd"  # words that a title may have
OF_SIGNS = {
    **dict(
        zip(
            "alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu nu xi omicron pi rho".split(),
            map(chr, range(0x3B1, 0x3C2)),
        )
    ),
    **dict(zip("sigma tau upsilon phi chi psi omega".split(), map(chr, range(0x3C3, 0x3CA)))),
    "ell": "\u2113",
    "infty": "\u221e",
}
SIGNS = re.compile(rf"\\(?:var|up)?({'|'.join(OF_SIGNS)})(?![a-z])", re.I)  # "\gamma" and "\upgamma" are one letter
# of LaTeX, and names of HTML that nobody knows, "&thinspace;"
LEFT_OVER = re.compile(
    rf"\\(?=(?:{IN_LATEX.replace(' ', '|')})(?![a-z]))|\\[a-zA-Z]+|\\[,;:! ()\[\]]|[${{}}]|&[a-zA-Z]{{2,10}};", re.I
)
# "Invited Paper: ", as Crossref has the titles of a conference
INVITED = re.compile(r"^\W*invited (?:paper|talk)\W+(?=\w)", re.I)
ATOM = "{http://www.w3.org/2005/Atom}"
GROUP = re.compile(r"\b(?:collaborat|consorti|investigators\b|group\b|team\b)", re.IGNORECASE)
# papers of a journal and a year: so many at least say that a service has all of them, and so many at most come in one
# answer
MANY, MOST = 10, 1000
PRINTS = "type:journal-article,type:proceedings-article,type:book-chapter"  # what a journal prints, or a series
# what Crossref has beside a paper, often with the same title and the same people
NO_PAPER = {"peer-review", "component", "grant", "journal-issue"}
ABOUT_IT = re.compile(
    r"\W*(?:(?:publisher|author|editorial)\W+)?(correction|corrigendum|corrigenda|erratum|errata|addendum"
    r"|retraction|expression of concern|faculty opinions|comments?(?= on\b)|commentary(?= on\b)|reply(?= to\b)"
    r"|response(?= to\b| for\b)|review(?= of\b| for\b))\b",
    re.I,
)
SELECT = "DOI,type,title,subtitle,author,issued,container-title,short-container-title,volume,page,article-number"


def identifiers(text: str) -> dict:
    """The identifiers in a reference or an address: doi, pmid, pmcid, arxiv."""
    ids: dict[str, str] = {}
    found = ARXIV.search(text)
    if found:
        ids["arxiv"] = re.sub(r"\s", "", found[1])
    elif not DOI.search(text) and (found := BARE_ARXIV.search(text)):
        ids["arxiv"] = next(filter(None, found.groups()))
    found = DOI.search(re.sub(r"(\b10\.\d{4,9})%2F", r"\1/", html.unescape(text).translate(ANGLES), flags=re.I))
    if found:
        doi = re.sub(r"[\u00ad\u200b-\u200f\u2060\ufeff]", "", unquote(found[1])).translate(DASHES)
        while True:
            before = doi
            doi = doi.rstrip(".,;:!?'\"*")
            doi = shorter if "/" in (shorter := BEHIND_DOI.sub("", doi)) else doi  # "10.1000/pdf" is one
            for opening, closing in ("()", "[]"):
                if doi.endswith(closing) and doi.count(closing) > doi.count(opening):
                    doi = doi[:-1]
            if doi == before:
                break
        if not doi.lower().startswith("10.48550/arxiv"):
            ids["doi"] = doi.lower()
    found = PMCID.search(text)
    if found:
        ids["pmcid"] = "PMC" + found[1]
    found = PMID.search(text)
    if found:
        ids["pmid"] = found[1]
    return ids


def mended(entry: str, doi: str) -> str:
    """A DOI with what stands after it in the reference, behind a space: a line of the file may have ended inside it,
    and a reader has to take such a space out (RFC 3986, appendix C). "" where nothing there may belong to it."""
    at = entry.lower().find(doi.lower())
    more = (
        re.match(r"([^\s\w]{0,2})\s+(\w[^\s\"<>\u201d\u00bb]*\d[^\s\"<>\u201d\u00bb]*)", entry[at + len(doi) :])
        if at >= 0
        else None
    )
    longer = identifiers(f"doi:{doi}{more[1]}{more[2]}").get("doi", "") if more else ""
    return longer if longer != doi.lower() else ""


def else_meant(doi: str) -> list[str]:
    """What may be meant by a DOI that nobody has: the one with a single dash, where somebody has written two for LaTeX,
    and those without what an address may have behind it, the longer first: "10.1000/1.35/1397/file" is "10.1000/1.35"
    and a file."""
    parts = doi.split("/")
    return [re.sub("--+", "-", doi)] * ("--" in doi) + ["/".join(parts[:n]) for n in range(len(parts) - 1, 1, -1)]


def of_physics(entry: str) -> str:
    """The DOI of a paper of the American Physical Society by its journal, volume and page, of which it is made: "Phys.
    Rev. Mater. 6, 063403"; Crossref does not find such a paper by them. "" where a reference names none."""
    found = next(iter([*PHYSICAL.finditer(entry)][-1:]), None)
    if not found:
        return ""
    letter = found["letter"] or ("Lett" if found["short"] == "L" else found["short"] or "")
    name = (
        "RevModPhys"
        if found["modern"]
        else "PRXQuantum"
        if found["quantum"]
        else "PhysRev"
        + next(
            (
                whole
                for whole in ("Lett", "Research", "Applied", "Materials", "Fluids")
                if len(letter) > 1 and whole.startswith(letter[:3])
            ),
            letter,
        )
    )
    return f"10.1103/{name}.{found['volume']}.{found['page']}".lower()


def link_of(ids: dict) -> str:
    """Where a person reads the work."""
    if ids.get("doi"):
        return "https://doi.org/" + quote(ids["doi"], safe="/:;()")
    if ids.get("pmcid"):
        return f"https://pmc.ncbi.nlm.nih.gov/articles/{ids['pmcid']}/"
    if ids.get("arxiv"):
        return f"https://arxiv.org/abs/{ids['arxiv']}"
    if ids.get("pmid"):
        return f"https://pubmed.ncbi.nlm.nih.gov/{ids['pmid']}/"
    return ""


def sent(entry: str) -> str:
    """The words of a reference that go out when it is looked up: 400 characters; of one that begins with a long list of
    authors, the first of them and what stands behind the list. The letters of a journal of astronomy, "A&A", go out as
    its name."""
    said = " ".join(in_full(entry).split())
    if len(said) > 400 and (place := whole(title_in(said), said)) and place[0] > 100:
        said = said[:100].rsplit(" ", 1)[0] + " \u2026 " + said[place[0] :]
    return said[:400]


def phrases(title: str) -> list[str]:
    """A title as the phrases by which it is searched for: the whole, and its two halves, for a word of it may be wrong
    in the reference, and then the other half is still right. A word such as "Let's" parts it, for every service has it
    in its own way."""
    runs = [WORD.findall(part) for part in re.split(r"\w+['\u2019\u02bc]\w+", title)]
    said = max(runs, key=len)
    half = (len(said) + 1) // 2
    return [" ".join(said), *([" ".join(said[:half]), " ".join(said[half:])] if len(said) > 5 else [])]


def words(text: str) -> set[str]:
    return {w for w in WORD.findall(spelt_out(text)) if len(w) > 2}


def without_tags(text: str) -> str:
    """An abstract as a service gives it, with tags of HTML or JATS, as paragraphs."""
    text = re.sub(r"<(?:jats:)?(?:title|h\d)>\s*Abstract\s*</[^>]+>", "", text, flags=re.I)
    text = re.sub(r"</?(?:jats:)?(?:p|title|sec|h\d)\b[^>]*>", "\n\n", text)
    text = re.sub(
        r"<((?:jats:)?sup)\b[^>]*>([^<]*)</\1>",
        lambda m: (
            GAP + mark + GAP
            if (mark := raised(m.string[max(0, m.start() - 60) : m.start()], m[2].strip())).startswith("^")
            else m[2]
        ),
        text,
    )
    return "\n\n".join(
        " ".join(html.unescape(part).split()) for part in re.sub(r"<[^>]+>", "", text).split("\n\n") if part.strip()
    )


def with_lost_letters(name: str) -> str:
    """A name in which a space that is none marks where the publisher's file has lost a letter, "Mu oz" for "Muñoz";
    such a space is right in "van der Berg"."""
    return re.sub(r"([^\W\d_]+)\u00a0(?=[a-z])", lambda m: m[0] if m[1].lower() in PARTICLES else m[1] + LOST, name)


def in_one_script(name: str) -> str:
    """A name without the Chinese, Japanese or Korean letters that stand beside the Latin ones, "LU \u8def, Xingqiang
    \u5174\u5f3a"."""
    latin = re.sub(r"\s*[\u2e80-\u9fff\uac00-\ud7af]+", "", name)
    return latin if re.search(r"[A-Za-z]{2}", latin) else name


def in_words(title: str) -> str:
    """The title of a record without the marks of HTML, MathML or LaTeX that are left in it, also those that were
    escaped twice: "&lt;title&gt;Ponds&lt;/title&gt;", "$\\mathcal{O}$-boats"."""
    while (plain := html.unescape(title)) != title:
        title = plain
    title = re.sub(r"</?[a-zA-Z][^<>]*>", " ", re.sub(r"</?(?:\w+:)?su[bp]\b[^<>]*>", "", title))
    title = SIGNS.sub(lambda m: OF_SIGNS[m[1].lower()].upper() if m[1][0].isupper() else OF_SIGNS[m[1].lower()], title)
    title = re.sub(r"(?<=\w)[_^]\{?(?=[\w\\])", "", title) if "\\" in title or "$" in title else title  # "u_t"
    for found in reversed([*re.finditer(r"\$\$?([^$]+)\$\$?", title)]):  # Springer has a formula twice, "$$pp$$ pp"
        said = r"[\W_]*".join(re.escape(letter) for letter in LEFT_OVER.sub(" ", found[1]) if letter.isalnum())
        if said and (
            re.match(rf"[\W_]*{said}(?!\w)", title[found.end() :])
            or re.search(rf"(?<!\w){said}[\W_]*$", title[: found.start()])
        ):
            title = title[: found.start()] + " " + title[found.end() :]
    return " ".join(LEFT_OVER.sub(" ", title).split())


# ---- is it the work that the reference describes ---------------------------------------------------------------------


def about(item: dict) -> dict:
    """What Crossref says of a work, plainly: its title, its authors, its year, its journal, its volume and page."""
    people = [
        with_lost_letters(
            in_one_script(
                html.unescape(
                    f"{a['family']}, {a.get('given') or ''}".strip() if a.get("family") else a.get("name") or ""
                )
            )
        )
        for a in item.get("author") or []
    ]
    first, second = ([one.split(",")[0] for one in people] + ["", ""])[:2]
    year = (((item.get("issued") or {}).get("date-parts") or [[None]])[0] or [None])[0]
    names = [*(item.get("container-title") or []), *(item.get("short-container-title") or [])]
    # "127_45001"
    page, kind = (
        str(item.get("page") or item.get("article-number") or "").removeprefix(f"{item.get('volume')}_"),
        str(item.get("type") or ""),
    )
    title, more = (PRINT.sub("", in_words(" ".join(item.get(name) or []))) for name in ("title", "subtitle"))
    title += f": {more}" if words(more) - words(title) else ""  # "BLEU", "a method for ..."
    title = INVITED.sub("", PART.sub("", title) if "chapter" in kind else title)
    return {
        "title": title,
        "author": first,
        "second": second,
        "people": people,
        "year": year,
        "journal": html.unescape(" | ".join(names)),
        "volume": str(item.get("volume") or ""),
        "page": re.split(r"[-\u2013,]", page)[0].strip(),
        "pages": page,
        "ids": {"doi": str(item.get("DOI") or "").lower()},
        "kind": "book"
        if "book" in kind and "chapter" not in kind or kind == "monograph"
        else "preprint"
        if kind == "posted-content" or "SSRN Electronic Journal" in names
        else "article"
        if kind == "journal-article"
        else "",
        "anew": "book" in kind or kind == "monograph",
    }  # its year may be that of a reprint, or of the file


def of_arxiv(entry) -> dict:
    """What arXiv says of a paper, in the same form."""

    def text(name):
        return " ".join((entry.findtext(f"{ATOM}{name}") or "").split())

    people = [" ".join((one.findtext(f"{ATOM}name") or "").split()) for one in entry.iterfind(f"{ATOM}author")]
    number = re.sub(r"v\d+$", "", text("id").rsplit("/abs/", 1)[-1])
    return {
        "title": in_words(text("title")),
        "author": people[0].split()[-1] if people and people[0] else "",
        "people": people,
        "year": int(text("published")[:4]) if text("published")[:4].isdecimal() else None,
        "kind": "preprint",
        "ids": {"arxiv": number},
        "abstract": text("summary"),
    }


def of_datacite(item: dict) -> dict:
    """What DataCite says of a paper of arXiv."""
    said = item.get("attributes") or {}
    title = in_words(str((said.get("titles") or [{}])[0].get("title") or ""))
    abstract = next(
        (
            " ".join(str(one.get("description") or "").split())
            for one in said.get("descriptions") or []
            if one.get("descriptionType") == "Abstract"
        ),
        "",
    )
    people = [
        f"{one['familyName']}, {one.get('givenName') or ''}".strip()
        if one.get("familyName")
        else str(one.get("name") or "")
        for one in said.get("creators") or []
    ]
    return {
        "title": title,
        "author": people[0].split(",")[0] if people else "",
        "people": people,
        "year": int(said["publicationYear"]) if str(said.get("publicationYear") or "").isdecimal() else None,
        "kind": "preprint",
        "ids": {"arxiv": str(said.get("doi") or "").lower().partition("/arxiv.")[2]},
        "abstract": abstract,
    }


def of_openalex(item: dict) -> dict:
    people = [
        " ".join(str((one.get("author") or {}).get("display_name") or "").split())
        for one in item.get("authorships") or []
    ]
    page = str((item.get("primary_location") or {}).get("landing_page_url") or "")
    ids = {**identifiers(page), **identifiers(str((item.get("ids") or {}).get("pmid") or ""))}
    if not item.get("doi"):
        ids.pop("doi", None)
    return {
        "title": in_words(str(item.get("title") or "")),
        "author": people[0].split()[-1] if people and people[0] else "",
        "people": people,
        "year": item.get("publication_year"),
        "kind": {"book": "book", "preprint": "preprint"}.get(str(item.get("type") or ""), ""),
        "ids": {**ids, **identifiers(str(item.get("doi") or ""))},
        "openalex": str(item.get("id") or "").rsplit("/", 1)[-1],
        "link": page,
    }


def of_pmc(item: dict) -> dict:
    """What Europe PMC says of a paper: it writes "Smith JA, Roe B."."""
    people = [
        re.sub(r"\s+([A-Z]{1,4})$", r", \1", one.strip())
        for one in str(item.get("authorString") or "").rstrip(". ").split(",")
        if one.strip()
    ]
    ids = {
        key: str(item[key]).lower() if key == "doi" else str(item[key])
        for key in ("doi", "pmid", "pmcid")
        if item.get(key)
    }
    return {
        "title": in_words(str(item.get("title") or "")),
        "author": people[0].split(",")[0] if people else "",
        "people": people,
        "year": int(item["pubYear"]) if str(item.get("pubYear") or "").isdecimal() else None,
        "kind": "preprint" if item.get("source") == "PPR" else "",
        "ids": ids,
        "journal": str(item.get("journalTitle") or ""),
        "volume": str(item.get("journalVolume") or ""),
        "pages": str(item.get("pageInfo") or ""),
    }


def of_openlibrary(item: dict) -> dict:
    """What Open Library says of a book: of all its editions at once, the first of them first."""
    people = [str(one) for one in item.get("author_name") or []]
    return {
        "title": PRINT.sub("", str(item.get("title") or "")),
        "author": people[0].split()[-1] if people and people[0] else "",
        "people": people,
        "year": item.get("first_publish_year"),
        # the first of the editions that it knows
        "kind": "book",
        "anew": True,
        "ids": {},
        "link": f"https://openlibrary.org{item.get('key') or ''}",
    }


def as_work(record: dict) -> dict:
    """An entry of another paper's list as a record of the work, with what is not marked there read out of its words;
    "cut": whether it names only the first of the authors."""
    said, at = record["said"], title_at(record["said"])
    people, more = people_in(said[: at[0]]) if at else ([], False)
    return {
        **record,
        "title": record["title"] or (said[slice(*at)] if at else ""),
        "people": record["people"] or [one.said for one in people],
        "year": record["year"] or year_in(said) or None,
        "cut": more or bool(re.search(r"\bet al\b", said)),
    }


def names(entry: str, author: str) -> bool:
    return bool(re.search(r"(?<!\w)" + re.escape(plainly(author)) + r"(?!\w)", plainly(entry)))


def in_its_place(papers: list[dict], entry: str) -> dict:
    """What a journal has where a reference says that its paper stands: another one on that page; or no such volume in
    that year."""
    volume, page = place_in(entry)
    volumes = sorted({one["volume"] for one in papers if one["volume"]}, key=lambda said: (len(said), said))
    if not volume or volume not in volumes:
        return {"volume": volume, "volumes": volumes} if volume and 0 < len(volumes) < 4 else {}
    there = [
        one
        for one in papers
        if one["volume"] == volume and 0 < (pages := pages_of(one["pages"]))[0] <= page <= pages[1]
    ]
    one = max(there, key=lambda one: pages_of(one["pages"])[0], default=None)
    return (
        {
            "volume": volume,
            "page": page,
            "title": one["title"].rstrip("."),
            "people": one["people"][:3],
            "more": max(0, len(one["people"]) - 3),
        }
        if one
        else {}
    )


def stands_there(work: dict, entry: str) -> bool:
    """Whether a work stands where a reference says that its own does: in that journal, in that volume and about that
    year, and from that page on. On page 1 there are many; and "L44" and "44" are two papers."""
    (name, _), (volume, page) = journal_in(entry), place_in(entry)
    if not title_in(entry):
        name, _, volume, page = place_alone(entry)

    def letters(said):
        return {one.lower().strip("e") for one in re.findall(rf"\b([A-Za-z]{{0,2}})0*{page}\b", said)}

    return (
        bool(name)
        and page > 1
        and work["volume"] == volume
        and pages_of(work["pages"])[0] == page
        and bool(letters(work["pages"]) & letters(entry))
        and (not work["year"] or any(abs(work["year"] - year) < 3 for year in years_in(entry) or [work["year"]]))
        and any(may_be_one(name, other, sure=True) for other in work["journal"].split(" | ") if other)
    )


def in_that_place(records: list[dict], entry: str, title: str) -> dict | None:
    """The work of a reference among some, by its first author, its year and its place; or if it gives no title, the
    only one of which it has but the page otherwise."""
    there = [one for one in records if same_people(one, entry) and same_place(one, entry)]
    one = (
        there[0]
        if there
        else meant[0]
        if len(meant := [] if title else [one for one in records if is_meant(one, entry)]) == 1
        else None
    )
    first, last = pages_of(one["pages"]) if one else (0, 0)
    given = page_behind(entry, one["volume"]) if one else 0
    # some give the number of the paper, and some its page
    page = (
        {}
        if there or first < 2 or given < 2 or first <= given <= last or (first < NUMBERED) != (given < NUMBERED)
        else {"page": one["pages"]}
    )
    return {**one, "by": "place", "differs": {**compare(one, entry), **page}} if one else None


def page_behind(entry: str, volume: str) -> int:
    """The number that a reference without a title has behind the volume, which is its page; 0 if there is none."""
    behind = re.split(rf"\b{re.escape(volume)}\b", entry[people_end(entry, 0) :], maxsplit=1)[1:]
    said = re.sub(r"\([^()]*\)|\b(?:doi|https?|arXiv)\b.*", " ", behind[0]) if behind else ""
    return next((int(one) for one in re.findall(r"\d+", said) if int(one) not in years_in(entry)), 0)


def another(records: list[dict], entry: str, other) -> dict:
    """What is told of the first of the works that stand in the place of a reference, and are `other` ones (`is_other`,
    `is_unlike`); and if the reference gives no title, fewer than half of the people whom it names have signed that
    work, however they are spelt."""
    named = [] if title_in(entry) else people_in(entry[: people_end(entry, 0)])[0] or signers(entry, "")

    def signed(work):
        return 2 * sum(any(fits(who, author) for author in people_of(work)) for who in named) >= max(1, len(named))

    # signed by nobody are "Contents", "Issue information"
    one = next((one for one in records if one["people"] and other(one, entry) and not signed(one)), None)
    return (
        {
            "volume": one["volume"],
            "page": pages_of(one["pages"])[0],
            "title": one["title"].rstrip("."),
            "people": one["people"][:3],
            "more": max(0, len(one["people"]) - 3),
        }
        if one
        else {}
    )


def is_unlike(work: dict, entry: str) -> bool:
    """Whether a work that stands in the place of a reference which nobody has is another one: another title, though of
    the same thing, and another first author."""
    return (
        is_other(work, entry)
        or same_people(work, entry) is False
        and not whole(work["title"], entry)
        and closest(work["title"], entry)[0] < NEAR
    )


def same_people(work: dict, entry: str) -> bool | None:
    """Whether a reference names the first author of a work, or of a book any of them, and its year; None if no author
    is known."""
    people = [
        work["author"],
        *(
            (one.split(",")[0] if "," in one else one.split()[-1])
            for one in work.get("people") or ()
            if work.get("kind") == "book" and one.split()
        ),
    ]
    return of_that_year(work, entry) and any(names(entry, one) for one in people if one) if work["author"] else None


def of_that_year(work: dict, entry: str) -> bool:
    """Whether a reference may give the year of a work; or it is a book, or a chapter, of which the record may know a
    later print alone, and the reference names those who wrote it, and nobody else."""
    told = work.get("differs") or {}
    return same_year(work, entry) or bool(work.get("anew")) and same_hands(told) and not heavy(told)


def nearness(work: dict, entry: str) -> float:
    """How near a work is that is not the one of a reference: the share of its title that the reference has, and more
    where the reference names its authors as well; 0 for one that says nothing. A title of a few words is that of many
    works, unless two of the authors at least are the same, or the only one; and if they are, a preprint may have been
    given another title. The least near is one of the same people, whatever its title: somebody may have written that in
    his own words."""
    if work.get("signed"):
        return work["signed"] / 100
    told, misspelt = work["differs"], is_misspelt(work["title"], entry)
    share, known = (
        1.0 if (very := whole(work["title"], entry)) or misspelt else closest(work["title"], entry)[0],
        same_hands(told),
    )
    if misspelt and not very and told.get("of") and not known and told.get("year"):
        return 0.0  # of another year, by others, and with another title: "t-SNE", and "GTSNE"
    least = 0.85 if not known else 0.4 if told["met"] > 1 and work.get("kind") == "preprint" else 0.6
    common = sum(len(w) > 3 for w in words(work["title"]) if misspelt or w in words(title_in(entry) or entry))
    enough = common >= (
        2
        if known
        and (
            share >= SAME
            and (told["met"] > 1 or misspelt and told["met"] == len(work["people"]))
            or told["met"] == told["of"] > 2
        )
        else 4
    )
    return (
        share + 0.3 * known
        if share >= least and enough and (known or told.get("of") or misspelt and not work["people"])
        else 0.0
    )


def same_hand(work: dict, entry: str, title: str, named: list) -> float:
    """How likely one of the works of the same people is that of a reference which gives it another title: by who has
    signed it, by the name of its journal, by the words that both titles have, and by the very year; 0 where it may be
    any other work of theirs."""
    share, have, begins = (
        same_signers(work, named),
        words(entry),
        lambda text: {word[:5] for word in words(text) if len(word) > 3},
    )
    if share:
        share += (
            any(len(name & have) >= 0.8 * len(name) > 0 for name in map(words, work.get("journal", "").split(" | ")))
            + min(4, len(begins(work["title"]) & begins(title))) / 2
        )
    return share + (work["year"] == year_in(entry)) / 2 if share >= 3 else 0.0


def on_that_page(work: dict, entry: str) -> bool:
    """Whether a work begins on the page that a reference gives: two papers of one name in one volume are told apart by
    it."""
    page = place_in(entry)[1]
    return page > 0 and pages_of(work.get("pages") or "")[0] == page


def same_place(work: dict, entry: str, known: bool = False) -> bool:
    """Whether a reference gives a work's volume and first page and names its journal. In a journal whose every paper
    begins at page 1 the page says little, and the second author has to stand there too, unless the work is `known` by
    its DOI."""
    if not (
        has_number(entry, work["volume"])
        and any(
            has_number(entry, page)
            for page in {work["page"], work["page"].lstrip("e"), work["page"].rstrip("abcdefgh")}
        )
    ):
        return False
    return (work["page"] != "1" or known or bool(work["second"] and names(entry, work["second"]))) and names_journal(
        entry, work["journal"]
    )


def has_number(entry: str, number: str) -> bool:
    return bool(number) and number.lower() in re.findall(r"\w*\d\w*", entry.lower())


def names_journal(entry: str, journal: str) -> bool:
    """Whether a reference names a journal, each word of its short name beginning a word of the long one: "N Engl J
    Med", or by its first letters, "MNRAS". `journal`: its names, " | " between them."""
    whole = [w for w in WORD.findall(plainly(journal)) if len(w) > 2]
    written = [w for w in WORD.findall(plainly(in_full(entry))) if w.isalpha()]
    called = [name for name in journal.split(" | ") if name]
    # "MNRAS", "ARA&A", and "ApJL" for what is "ApJ" there
    marks = {re.sub(r"[^a-z]", "", mark.lower()) for mark in re.findall(r"\b[A-Z][\w&.]*[A-Z]\b", entry)}
    return (
        any(w == name or (len(w) > 2 and name.startswith(w)) for w in written for name in whole)
        or any(names(entry, name) for name in called)
        or any(
            len(mark) > 2 and (mark == first_letters(name) or len(name) > 2 and mark.startswith(plainly(name)))
            for mark in marks
            for name in called
        )
    )


def is_meant(work: dict, entry: str) -> bool:
    """Whether a reference that gives no title is that of a work though its page is another one, or missing: all those
    whom it names have signed the work, two at least, and the year, the journal and the volume are the same."""
    named, people = people_in(entry[: people_end(entry, 0)])[0], people_of(work)
    return (
        len(named) > 1
        and all(any(fits(one, other) in HOW[2:] for other in people) for one in named)
        and bool(same_people(work, entry))
        and has_number(entry, work["volume"])
        and names_journal(entry, work["journal"])
    )


def is_in_another_journal(work: dict, entry: str) -> bool:
    """Whether a work has the first author, the year, the volume and the first page of a reference, and stands in a
    journal that it does not name. There may be another such work, so it is offered, and not taken for that of the
    reference."""
    return (
        bool(same_people(work, entry))
        and has_number(entry, work["volume"])
        and len(work["page"]) > 1
        and has_number(entry, work["page"])
        and not names_journal(entry, work["journal"])
    )


def first_letters(name: str) -> str:
    """The name of a journal as some sciences shorten it: "mnras" of "Monthly Notices of the Royal Astronomical
    Society"."""
    return "".join(word[0] for word in WORD.findall(plainly(name)) if word not in JOINING)


def is_titled(work: dict, entry: str) -> bool:
    """Whether a reference gives a title of a word or two as a title: by its form, or with a stop, a comma or a colon
    before it, and one of them or a dash behind it, "Matter, vol. 12: Thermal expansion\u2014metals"."""
    title = WORD.findall(plainly(work["title"]))
    said = r"\W+".join(map(re.escape, title))
    return len(said) > 3 and (
        title == WORD.findall(plainly(title_in(entry)))
        or bool(re.search(rf"[.,:)\"\u201c]\s*{said}\s*[.,:?!\"\u201d\u2013\u2014]", plainly(entry)))
    )


def in_latin(text: str) -> bool:
    letters = [c for c in text if c.isalpha()]
    return 2 * sum(c < "\u0250" for c in letters) >= len(letters)


def is_other(work: dict, entry: str) -> bool:
    """Whether a reference describes another work: neither the title nor the first author stands in it. A work whose
    title is kept in another alphabet than the reference cannot be told, nor one that a group signs without giving its
    title, "ATLAS Collaboration, Phys. Lett. B 716 (2012) 1": the record names a person. A number that stands alone
    describes none."""
    want, have, people = words(work["title"]), words(entry), same_people(work, entry)
    if (
        GROUP.search(entry)
        and sum(w.isalpha() and len(w) > 4 for w in have - want - words(work.get("journal", ""))) < 5
    ):
        return False
    return (
        len(have) >= 5
        and sum(w.isalpha() for w in words(NAMES_ONLY.sub(" ", entry))) >= 2
        and people is not True
        and len(want & have) < 0.5 * len(want)
        and (people is False or len(want) >= 3)
        and in_latin(entry) == in_latin(work["title"])
    )


def is_its_title(title: str, entry: str) -> bool:
    """Whether a title is the one that a reference gives, or the part of it before the colon: not a few words out of it,
    nor the name of the conference, whose proceedings are a work as well, nor that of the author."""
    at = title_at(entry)
    said = entry[slice(*at)] if at else ""
    return not said or any(
        len(one & words(title)) >= 0.7 * len(one)
        for one in (words(said), words(said.split(": ")[0]))
        if len(one) > 2 or one == words(said)
    )


def is_it(work: dict, entry: str, titled: bool) -> bool:
    """Whether a work that a service has found is the one of a reference: nearly all the words of its title stand there,
    and its first author, or half of those named, and its year, or else its volume and page; if the service names no
    author, or the reference none, the title stands there as the title, and is a long one in the second case. A
    correction of a paper is another work, and so is a comment on it. `titled`: the reference is a title and no more."""
    have, want = words(entry), words(PART.sub("", work["title"]))
    if len(want) < 3:
        return bool(not titled and same_people(work, entry) and is_titled(work, entry))
    if (about := ABOUT_IT.match(work["title"])) and plainly(about[1]) not in plainly(entry):
        return False
    signed = same_people(work, entry)
    if (
        (len(want & have) < 0.85 * len(want) or signed is None and not titled)
        and not whole(work["title"], entry)
        and closest(work["title"], entry)[0] < SAME
    ):
        # a word may be torn in two there, or two be one; and where no author is known, the words have to stand in their
        # order
        return False
    if titled:
        return len(want & have) >= 0.9 * len(have)
    known = same_hands(told := work.get("differs") or {})
    return (
        bool(signed)
        or of_that_year(work, entry)
        and is_its_title(work["title"], entry)
        and (signed is None or known or told.get("unsigned", False) and len(want) > 4)
        or known
        and bool(work.get("volume") and work.get("page"))
        and same_place(work, entry)
    )


class Service:
    """One service, asked politely: a few requests at a time, a pause between them, the contact in the User-Agent. One
    that failed three times in a row is left alone for a minute, and for two, four and eight if it goes on so."""

    def __init__(
        self,
        name: str,
        contact: str,
        pause: float,
        at_once: int = 1,
        proxies: dict | None = None,
        timeout: float = 30.0,
    ):
        self.name, self.agent, self.gate, self.timeout = name, agent(contact), Gate(pause, at_once), timeout
        self.state, self.failed, self.until = threading.local(), 0, 0.0
        self.opener = urllib.request.build_opener(
            *([urllib.request.ProxyHandler(proxies)] if proxies is not None else [])
        )

    @property
    def trouble(self) -> str:
        """Why this thread's last request got no answer. "There is no such thing" is an answer; an error is none."""
        return getattr(self.state, "trouble", "")

    def _ended(self, status: int, trouble: str = "", body: bytes = b"") -> tuple[int, bytes]:
        self.state.trouble = f"{self.name} {trouble}" if trouble else ""
        self.failed = self.failed + 1 if trouble else 0
        self.until = time.monotonic() + (60.0 * 2 ** min(3, max(0, self.failed // 3 - 1)) if self.gate.pause else 0.0)
        return status, body

    def get(self, url: str, accept: str = "application/json", none: tuple = (404,)) -> tuple[int, bytes]:
        """The status and the body of an answer; 0 when nothing came. `none`: what says that there is no such thing."""

        def alone():
            return self.failed >= 3 and time.monotonic() < self.until

        request = urllib.request.Request(url, headers={"User-Agent": self.agent, "Accept": accept})
        for left in (2, 1, 0) if not alone() else ():
            with self.gate():
                if alone():  # it fell silent while this one waited for its turn
                    break
                try:
                    with self.opener.open(request, timeout=self.timeout) as answer:
                        return self._ended(answer.status, body=answer.read(MAX_ANSWER))
                except urllib.error.HTTPError as error:
                    # it asks for patience, or has stumbled
                    if (
                        left
                        and error.code not in none
                        and (error.code in (429, 503) or error.code >= 500 and left == 2)
                    ):
                        asked = error.headers.get("Retry-After") or ""
                        self.gate.hold(
                            min(30.0, float(asked)) if asked.isdecimal() else 5.0 if self.gate.pause else 0.0
                        )
                        continue
                    return self._ended(
                        error.code, "" if error.code in none else f"answered with an error ({error.code})"
                    )
                except (urllib.error.URLError, OSError, ValueError):
                    return self._ended(0, "did not answer")
        self.state.trouble = f"{self.name} did not answer"
        return 0, b""

    def json(self, url: str, key: str) -> tuple[int, dict]:
        """The status and an answer in JSON, {} for none; what does not hold `key` is no answer."""
        status, body = self.get(url)
        try:
            data = json.loads(body) if status == 200 else {}
        except ValueError:
            data = {}
        if status == 200 and not (isinstance(data, dict) and key in data):
            self._ended(status, "gave an answer that cannot be read")
            data = {}
        return status, data


class Works:
    """Cited works, by their identifiers or their references: what they are, their notices, and their text when it is
    open."""

    def __init__(
        self,
        contact: str,
        openalex_key: str = "",
        crossref: str = "https://api.crossref.org",
        europepmc: str = "https://www.ebi.ac.uk/europepmc/webservices/rest",
        arxiv: str = "https://export.arxiv.org/api/query",
        openalex: str = "https://api.openalex.org",
        handles: str = "https://doi.org/api/handles",
        content: str = "https://content.openalex.org",
        openlibrary: str = "https://openlibrary.org",
        datacite: str = "https://api.datacite.org",
        ncbi: str = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils",
        pause: float = 0.12,
        proxies: dict | None = None,
    ):
        self.crossref, self.europepmc, self.arxiv, self.openalex, self.handles, self.content = (
            crossref,
            europepmc,
            arxiv,
            openalex,
            handles,
            content,
        )
        self.openlibrary, self.datacite, self.ncbi = openlibrary, datacite, ncbi
        self.openalex_key, self.mail = openalex_key, contact if "@" in contact and "://" not in contact else ""
        # Crossref lets one who names an e-mail ask for ten works a second and three searches, three at once; arXiv asks
        # for
        # three seconds between requests, one at a time.
        self.at_crossref, self.at_europepmc, self.texts, self.at_openalex, self.at_doi, self.at_content = (
            Service(name, contact, pause, 3, proxies)
            for name in ("Crossref", "Europe PMC", "Europe PMC", "OpenAlex", "doi.org", "OpenAlex")
        )
        self.at_datacite = Service("DataCite", contact, pause, 3, proxies, 60.0)  # it takes its time over a title
        self.at_ncbi = Service("PubMed Central", contact, 3 * pause, 1, proxies)
        self.spent = 0.0  # until when the free allowance of texts is taken to be used up
        self.searches, self.at_arxiv, self.at_openlibrary = (
            Service(name, contact, times * pause, 1, proxies)
            for name, times in (("Crossref", 3), ("arXiv", 25), ("Open Library", 9))
        )

    # ---- what a work is ---------------------------------------------------------------------------------------------

    def wake(self, spent: bool = True) -> None:
        """Another try: a service that failed is asked again at once; and with `spent`, when the person wants it, also
        the one whose free allowance is used up."""
        self.spent = 0.0 if spent else self.spent
        for one in (
            self.at_crossref,
            self.searches,
            self.at_doi,
            self.at_europepmc,
            self.texts,
            self.at_arxiv,
            self.at_openalex,
            self.at_openlibrary,
            self.at_datacite,
            self.at_ncbi,
            self.at_content,
        ):
            one.failed = 0

    def resolve(self, ids: dict, entry: str = "", titled: bool = False) -> dict:
        """A work: its identifiers, its title, its notices and whether it was retracted. "found" is False for a
        reference that matched nothing, and for a DOI that does not exist ("why"); "other" says that the reference
        describes another work than its DOI; "unreached" which service did not answer. `titled`: the reference is a
        title and no more."""
        work = {
            "ids": dict(ids),
            "title": "",
            "notices": [],
            "retracted": False,
            "found": True,
            "open": False,
            "abstract": "",
            "unreached": "",
        }
        ids = work["ids"]
        if not ids:
            self._look_up(work, entry, titled)
        if ids.get("doi"):
            self._crossref(work, entry, titled)
            work["unreached"] = self.at_crossref.trouble
            if work.get("crossref") == 404:  # not at Crossref: at another agency (DataCite, say), or nowhere
                status, data = self.at_doi.json(f"{self.handles}/{quote(ids['doi'], safe='/')}", "responseCode")
                work["unreached"] = self.at_doi.trouble
                if status == 404 or data.get("responseCode") == 100:
                    work["found"], work["why"] = False, "no such DOI"
            longer = mended(entry, ids["doi"]) if not work["found"] or work.get("other") else ""
            # before anything is said against it
            for doi in [*([longer] if longer else []), *(else_meant(ids["doi"]) if not work["found"] else [])]:
                again = self.resolve({**ids, "doi": doi}, entry)
                if again["found"] and not again.get("other") and not again["unreached"]:
                    return again
        work["link"] = work.get("link") or link_of(ids)
        return work

    def known(self, ids: dict, entry: str = "", titled: bool = False) -> dict:
        """A work as `resolve` gives it, and what PubMed and arXiv say of their numbers: all that is told of a reference
        without its text."""
        entry = unspoilt(entry)
        work = self.resolve(ids, entry, titled)
        said = "" if work.get("by") else entry
        if not work["title"] and (work["ids"].get("pmid") or work["ids"].get("pmcid")):
            self.at_pmc(work, said)
        if work["ids"].get("arxiv") and not work["abstract"]:
            self.at_arxiv_api(work, said)
        return work

    def _look_up(self, work: dict, entry: str, titled: bool) -> None:
        """The work of a reference that gives no number: one with nearly all the words of its title in the reference,
        and its first author and year; or, at Crossref, one with the same author, journal, year, volume and first page.
        One service is asked after another until one has it, and has it signed as the reference has it. If none has it,
        there may be mistakes in it, and each is asked once more, in another way (`_look_closer`). What comes near and
        is not it is told ("near", and two more, "also"): one that is known by its letters alone, with mistakes of the
        pen in its title, is not taken for it before the person says so."""
        title, best, near, asked, like = entry if titled else title_in(entry), None, [], [], []

        def weigh(one: dict, at: str, of_many: bool = False) -> None:
            """Whether a record is the work, and the best of those that are: the one that stands where the reference
            says, then one that was printed elsewhere, for of a preprint nothing is known; or whether it is only near.
            `of_many`: one of a great number, so that one with a common name and with words that stand somewhere in the
            reference may be there by chance."""
            nonlocal best
            if is_it(one, entry, titled) and (not of_many or is_its_title(one["title"], entry)):
                best = min(
                    filter(None, (best, {**one, "by": "title"})),
                    key=lambda one: (
                        heavy(one["differs"]),
                        2 if (there := elsewhere(one, entry)) is None else bool(there),
                        not on_that_page(one, entry),
                        differs(one["differs"]),
                    ),
                )
            elif not titled:
                near.append((nearness(one, entry), -len(near), {**one, "at": at}))

        for name, service, ask in (
            ("Crossref", self.searches, lambda: self.has_crossref(entry)),
            ("arXiv", self.at_arxiv, lambda: self.has_arxiv(title)),
            ("OpenAlex", self.at_openalex, lambda: self.has_openalex(title)),
            ("Europe PMC", self.at_europepmc, lambda: self.has_pmc(title)),
            (
                "Open Library",
                self.at_openlibrary,
                lambda: self.has_openlibrary(title, "" if titled else signer(entry, title)),
            ),
        ):
            service.state.trouble = ""
            if name == "OpenAlex" and not self.openalex_key or len(words(entry if name == "Crossref" else title)) < 2:
                asked += [name] * (name == "Crossref")
                continue
            records = ask()
            if service.trouble and name == "Crossref":
                work["unreached"] = service.trouble
                return
            if service.trouble:
                work["missed"] = [*work.get("missed", ()), name]
                continue
            asked.append(name)
            for one in records:
                one["differs"] = {} if titled else compare(one, entry)
                weigh(one, name)
            if (
                name == "Crossref"
                and not titled
                and (there := another([one for one in records if stands_there(one, entry)], entry, is_other))
            ):
                work["there"] = there
            if name == "Crossref" and not best and not titled:
                best, like = in_that_place(records, entry, title), records
            if best and not heavy(best["differs"]):
                break
        if (
            not best
            and not titled
            and not (near and max(near)[0])
            and (people := families(entry, title))
            and "arXiv" in asked
        ):
            # another title of the same people, or this one, which the search has cut in another way: "133-Billion"
            for one in self.has_arxiv_of(people, title):
                one["differs"] = compare(one, entry)
                weigh(one, "arXiv")
        twin = not best and bool(near and max(near)[0]) and not max(near)[2]["differs"].get("title")
        if not (best or titled or twin or work.get("missed") or work.get("there")):
            self.at_crossref.state.trouble = self.searches.state.trouble = ""
            records = self.of_its_place(entry, title)
            best, like = in_that_place(records, entry, title), [*like, *records]
            there = (
                {} if best else another([one for one in records if title or stands_there(one, entry)], entry, is_unlike)
            )
            silent = ["Crossref"] * bool(self.at_crossref.trouble or self.searches.trouble)
            name, year, volume, page = ("", 0, "", 0) if title or best or there or silent else place_alone(entry)
            # of the papers of that journal and year, those of the volume: Crossref finds no page by where it begins,
            # "1073-89"
            if name and page > 1:
                _, records, silent = self.has_journal(name, year, f"{volume} {page}", MOST)
                best = in_that_place(records, entry, title)
                there = {} if best else another([one for one in records if stands_there(one, entry)], entry, is_unlike)
            work.update({"missed": silent} if silent else {"there": there} if there else {})
        if title and not (best or titled or twin or work.get("missed") or never_listed(entry)):
            for one in self._look_closer(work, entry, title):
                weigh(one, one["at"], of_many=True)
        if (
            best
            and heavy(best["differs"])
            and any(
                one["differs"].get("title") and not heavy(one["differs"]) and is_misspelt(one["title"], entry)
                for share, _, one in near
                if share
            )
        ):
            # another paper with a title like it, and other people; this one is meant, and has mistakes in it
            best = None
        # known as a preprint alone; but it was printed too, though not in the year that is given
        if best and elsewhere(best, entry) is None and not NO_DOI.search(journal_in(entry)[0]):

            def told(one):
                return "place" in one and "title" not in one and len(one.get("spelt", ())) < 2 and same_hands(one)

            best["differs"].update(
                next(({"place": one["differs"]["place"]} for *_, one in near if told(one["differs"])), {})
            )
        if not (best or title or titled) and (
            one := next((one for one in like if is_in_another_journal(one, entry)), None)
        ):
            near.append(
                (
                    1.0,
                    0,
                    {
                        **one,
                        "at": "Crossref",
                        "differs": {"place": [f"{one['journal'].split(' | ')[0]} {one['volume']}:{one['pages']}", ""]},
                    },
                )
            )
        if best:
            work.pop("journal", None)
            if elsewhere(best, entry) == []:
                work.pop("there", None)  # two notes stand on that page
            work["ids"].update({kind: number for kind, number in best["ids"].items() if number})
            work.update(
                {
                    key: best[key]
                    for key in ("title", "author", "people", "year", "by", "differs", "abstract", "openalex")
                    if key in best
                },
                link=link_of(work["ids"]) or best.get("link", ""),
            )
            return
        work.update(found=False, why="not at " + " or ".join(filter(None, (", ".join(asked[:-1]), asked[-1]))))
        # by their letters: a preprint and its print are one; a book and what is written of it are two
        told: dict[str, dict] = {}
        for share, *_, one in sorted(
            near,
            key=lambda one: (one[0], -abs(len(one[2]["people"]) - one[2]["differs"].get("of", 0)), one[1]),
            reverse=True,
        ):
            if (
                share
                and len(told) < 3
                and (letters := "".join(WORD.findall(plainly(one["title"] + one["author"])))) not in told
            ):
                number = (
                    one["ids"].get("doi")
                    or one["ids"].get("arxiv")
                    and f"arXiv:{one['ids']['arxiv']}"
                    or one["ids"].get("pmid")
                    and f"PMID: {one['ids']['pmid']}"
                )
                told[letters] = {
                    **{key: one[key] for key in ("at", "title", "year", "differs")},
                    "kind": one.get("kind", ""),
                    "take": number or "",
                    "people": one["people"][:3],
                    "more": max(0, len(one["people"]) - 3),
                    **({"signed": one["signed"]} if one.get("signed") else {}),
                    **({"misspelt": True} if one["differs"].get("title") and is_misspelt(one["title"], entry) else {}),
                }
        work.update(
            {
                name: said
                for name, said in (("near", next(iter(told.values()), None)), ("also", [*told.values()][1:]))
                if said
            }
        )
        one = work.get("near")
        if (
            not titled
            and "Europe PMC" in asked
            and (not one or one["differs"].get("title") and not one.get("misspelt"))
            and (cited := self.who_cites(entry, title))
        ):
            work["cited"] = cited

    def _look_closer(self, work: dict, entry: str, title: str) -> list[dict]:
        """What may be the work of a reference that nobody has as it is written, for there are mistakes in its title or
        in its names. Each service is asked in loose words, and for many works: Crossref for those of that year that are
        most like it, and for those of the same people, arXiv for any words of the title, Open Library for a title
        without its author; and the journal for all of that year. Which of them may be meant is seen by their letters
        (`compare.is_misspelt`). What the journal has in its place is told of the work."""
        papers, silent, year, paper = [], [], year_in(entry), is_paper(entry) or is_bare(entry)
        # a page of the web, or what an office has given out, is not there
        dated = bool(year and families(entry, title))
        for name, service, ask in (
            ("Crossref", self.searches, lambda: self.of_its_year(entry, title, year) if dated else []),
            ("Crossref", self.searches, lambda: self.of_these_people(entry, title, year) if dated else []),
            ("arXiv", self.at_arxiv, lambda: self.has_arxiv_words(title) if paper and year > 1990 else []),
            (
                "Open Library",
                self.at_openlibrary,
                lambda: self.has_openlibrary(title, "", 20) if not paper and signer(entry, title) else [],
            ),
        ):
            service.state.trouble = ""
            papers += [{**one, "at": name} for one in ask()]
            silent += [name] * bool(service.trouble)
        if not silent:
            name, dated = journal_in(entry)
            journal, printed, silent = self.has_journal(name, dated, " ".join([title, *families(entry, title)]))
            # a short name may be that of a journal which has a long one there
            if (
                name
                and not re.search(rf"\.|\b(?:{ABBREVIATED})\b", name)
                and place_in(entry)[0]
                and not journal
                and not silent
            ):
                work["unheard"] = name
            papers += [{**one, "at": journal["at"]} for one in printed]
            work.update(
                {"journal": {**journal, **(in_its_place(printed, entry) if journal["papers"] <= MOST else {})}}
                if journal
                else {}
            )
        work.update({"missed": silent} if silent else {})
        have = words(entry)

        def hands(one):
            return sum(
                bool(words(name.split(",")[0] if "," in name else name.split()[-1]) & have)
                for name in one["people"]
                if name.split()
            )

        out = [
            {**one, "differs": compare(one, entry)}
            for one in papers
            if 2 * len(have & words(one["title"])) >= len(words(one["title"]))
            or hands(one) > 1
            or is_misspelt(one["title"], entry)
        ]
        named = signers(entry, title)
        theirs = [
            {**one, "differs": {"title": [[one["title"], title]]}, "signed": share}
            for one in papers
            if one["title"] and hands(one) and same_year(one, entry) and (share := same_hand(one, entry, title, named))
        ]
        return out + [one for one in theirs if one["signed"] >= 0.7 * max(other["signed"] for other in theirs)]

    # ---- what each service has for a reference, in one form for all: title, people, year, ids
    # ----------------------------

    def has_crossref(self, entry: str) -> list[dict]:
        query = urlencode({"query.bibliographic": sent(entry), "rows": "5", "select": SELECT, **self._mail()})
        _, data = self.searches.json(f"{self.crossref}/works?{query}", "message")
        return [
            about(item)
            for item in (data.get("message") or {}).get("items") or []
            if item.get("DOI") and item.get("type") not in NO_PAPER
        ]

    def has_arxiv(self, title: str) -> list[dict]:
        return self._preprints(
            *(" OR ".join(f'{field}:"{one}"' for one in phrases(title)) for field in ("ti", "titles.title"))
        )

    def has_arxiv_of(self, people: list[str], title: str) -> list[dict]:
        """The papers at arXiv that two of these people have signed, or the only one, those first whose titles have the
        most of this one's words."""
        said = sorted(
            {word for word in WORD.findall(plainly(title)) if len(word) > 3}, key=lambda word: (-len(word), word)
        )[:8]
        if not said:
            return []

        def two(who):
            return " OR ".join([f"({one} AND {other})" for one, other in itertools.combinations(who, 2)] or who)

        signed, made = (
            [f'au:"{name}"' for name in people[:3]],
            ["creators.name:(" + " AND ".join(name.split()) + ")" for name in people[:3]],
        )
        return self._preprints(
            f"({two(signed)}) AND ({' OR '.join(f'ti:{word}' for word in said)})",
            f"({two(made)}) AND titles.title:({' OR '.join(said)})",
        )

    def has_arxiv_words(self, title: str) -> list[dict]:
        """The papers at arXiv whose titles have the most of the words of this one."""
        said = sorted({word for word in WORD.findall(plainly(title)) if len(word) > 3})
        return (
            self._preprints(" OR ".join(f"ti:{word}" for word in said), f"titles.title:({' OR '.join(said)})", 50)
            if len(said) > 1
            else []
        )

    def _preprints(self, said: str, same: str, most: int = 5) -> list[dict]:
        """What arXiv has for a question. Now and then it answers nobody, for too many ask; then DataCite is asked the
        `same`, more slowly: it keeps the DOIs of all the papers of arXiv."""
        query = urlencode({"search_query": said, "max_results": str(most)})
        found = [
            one
            for entry in self._feed(f"{self.arxiv}?{query}").iterfind(f"{ATOM}entry")
            if (one := of_arxiv(entry))["title"] not in ("", "Error")
        ]
        if self.at_arxiv.trouble:
            query = urlencode(
                {
                    "query": same,
                    "client-id": "arxiv.content",
                    "sort": "relevance",
                    "page[size]": str(most),
                    "fields[dois]": "doi,titles,creators,publicationYear,descriptions",
                }
            )
            _, data = self.at_datacite.json(f"{self.datacite}/dois?{query}", "data")
            found = [one for item in data.get("data") or [] if (one := of_datacite(item))["title"]]
            self.at_arxiv.state.trouble = self.at_datacite.trouble and self.at_arxiv.trouble
        return found

    def has_openalex(self, title: str) -> list[dict]:
        query = urlencode(
            {
                "search.title": " ".join(WORD.findall(title.lower())[:25]),
                "per_page": "5",
                "select": "id,doi,ids,type,title,authorships,publication_year,primary_location",
                "api_key": self.openalex_key,
            }
        )
        _, data = self.at_openalex.json(f"{self.openalex}/works?{query}", "results")
        return [one for item in data.get("results") or [] if (one := of_openalex(item))["title"]]

    def has_pmc(self, title: str) -> list[dict]:
        """It puts the newest first, not the likest, so its halves are asked for only where the whole title is nowhere."""
        said, *halves = phrases(title)
        for some in filter(None, ([said], halves)):
            params = urlencode(
                {
                    "query": " OR ".join(f'TITLE:"{one}"' for one in some),
                    "resultType": "lite",
                    "format": "json",
                    "pageSize": "5",
                    **({"email": self.mail} if self.mail else {}),
                }
            )
            _, data = self.at_europepmc.json(f"{self.europepmc}/search?{params}", "resultList")
            if found := (data.get("resultList") or {}).get("result"):
                return [of_pmc(item) for item in found]
        return []

    def who_cites(self, entry: str, title: str) -> dict:
        """The papers that cite a work which nobody has, as far as Europe PMC can search their lists of references: how
        many give its title, the oldest of them, and what the reference has otherwise than that one. They prove nothing,
        for a mistake is copied with a reference; but a paper that was printed before there were language models has it
        from somewhere."""
        said = phrases(title)[0]
        if len(said.split()) < 5:  # "Machine learning and law" is a part of many a title
            return {}
        params = urlencode(
            {
                "query": f'REF:"{said}" AND FIRST_PDATE:[1800-01-01 TO 2100-12-31]',
                "resultType": "lite",
                "format": "json",
                "pageSize": "5",
                "sort": "FIRST_PDATE_D asc",
                **({"email": self.mail} if self.mail else {}),
            }
        )
        _, data = self.at_europepmc.json(f"{self.europepmc}/search?{params}", "resultList")
        papers = (data.get("resultList") or {}).get("result") or []
        if not papers:
            return {}
        first = of_pmc(papers[0])
        out = {
            "at": "Europe PMC",
            "papers": int(data.get("hitCount") or len(papers)),
            "since": str(papers[0].get("firstPublicationDate") or ""),
            "title": first["title"].rstrip("."),
            "people": first["people"][:3],
            "more": max(0, len(first["people"]) - 3),
            "link": link_of(first["ids"]),
        }
        if len(signers(entry, title)) < 2:  # nobody to compare
            return out
        for number in [paper["pmcid"] for paper in papers if paper.get("pmcid")][:2]:
            if its := next(
                (record for record in map(as_work, self._list_of(number)) if whole(title, record["title"])), None
            ):
                told = {} if its["cut"] else compare(its, entry)
                return {
                    **out,
                    "said": its["said"][:300],
                    **({"differs": told, "signed": its["people"]} if heavy(told) else {}),
                }
        return out

    def _list_of(self, number: str) -> list[dict]:
        """The references of an open paper."""
        try:
            return listed(body) if (body := self._file_of(number)[1]) else []
        except ElementTree.ParseError:
            return []

    def has_openlibrary(self, title: str, author: str, most: int = 5) -> list[dict]:
        query = urlencode(
            {
                "title": " ".join(WORD.findall(title.split(": ")[0])),
                **({"author": author} if author else {}),
                "limit": str(most),
                "fields": "key,title,author_name,first_publish_year",
            }
        )
        _, data = self.at_openlibrary.json(f"{self.openlibrary}/search.json?{query}", "docs")
        return [of_openlibrary(item) for item in data.get("docs") or []]

    def of_its_year(self, entry: str, title: str, year: int) -> list[dict]:
        """The fifty works at Crossref that are most like a reference, of its year and of those beside it."""
        query = urlencode(
            {
                "query.bibliographic": " ".join([title, *families(entry, title)]),
                "filter": f"from-pub-date:{year - 1},until-pub-date:{year + 1}",
                "rows": "50",
                "select": SELECT,
                **self._mail(),
            }
        )
        _, data = self.searches.json(f"{self.crossref}/works?{query}", "message")
        return [
            about(item)
            for item in (data.get("message") or {}).get("items") or []
            if item.get("DOI") and item.get("type") not in NO_PAPER
        ]

    def of_these_people(self, entry: str, title: str, year: int) -> list[dict]:
        """What the people whom a reference names have published in its year, or in those beside it, at Crossref: by
        their whole names."""
        query = urlencode(
            {
                "query.author": " ".join(word for one in signers(entry, title)[:6] for word in one.words),
                "filter": f"from-pub-date:{year - 1},until-pub-date:{year + 1}",
                "rows": "20",
                "select": SELECT,
                **self._mail(),
            }
        )
        _, data = self.searches.json(f"{self.crossref}/works?{query}", "message")
        return [
            about(item)
            for item in (data.get("message") or {}).get("items") or []
            if item.get("DOI") and item.get("type") not in NO_PAPER
        ]

    def of_its_place(self, entry: str, title: str) -> list[dict]:
        """What stands in the place that a reference gives, whatever its title: asked for by the DOI, if the journal
        makes one of the place, else by the journal, the volume and the page alone, with the names of the people. A
        reference that has no title is that already: what is like it, and more of it than before."""
        if doi := of_physics(entry):
            _, data = self.at_crossref.json(
                f"{self.crossref}/works/{quote(doi, safe='/')}" + (f"?{urlencode(self._mail())}" if self.mail else ""),
                "message",
            )
            return [about(data["message"])] if isinstance(data.get("message"), dict) else []
        if title and place_in(entry)[1] < 2:
            return []
        behind = (
            re.split(r"\b(?:doi|https?|PMID|arXiv)\b", entry[title_at(entry)[1] :], maxsplit=1, flags=re.I)[0].strip(
                " .,;"
            )
            if title
            else ""
        )
        query = urlencode(
            {
                "query.bibliographic": " ".join([*families(entry, title), behind[:150]]) if title else sent(entry),
                "rows": "20",
                "select": SELECT,
                **self._mail(),
            }
        )
        _, data = self.searches.json(f"{self.crossref}/works?{query}", "message")
        records = [
            about(item)
            for item in (data.get("message") or {}).get("items") or []
            if item.get("DOI") and item.get("type") not in NO_PAPER
        ]
        return [one for one in records if not title or stands_there(one, entry)]

    def has_journal(self, name: str, year: int, like: str = "", rows: int = 100) -> tuple[dict, list[dict], list[str]]:
        """The journal that a reference names: how many papers of that year a service has, and whether it should have
        "all" of them; the papers themselves, or of a very great number so many (`rows`) that are most `like` the
        reference; and which service did not answer. Crossref knows journals by their full names, Europe PMC those of
        medicine by their short ones as well."""

        def said(text):
            return [word for word in WORD.findall(plainly(html.unescape(text))) if word not in ("the", "and")]

        if not said(name):
            return {}, [], []
        # each of its words has to stand in the title there
        query, known = (
            " ".join(word for word in name.replace("&", " ").split() if word.lower() not in ("the", "and")),
            {},
        )
        _, data = self.at_crossref.json(
            f"{self.crossref}/journals?{urlencode({'query': query, 'rows': '20', **self._mail()})}", "message"
        )
        for one in (data.get("message") or {}).get("items") or []:
            if said(str(one.get("title") or "")) != said(name):
                continue
            printed = dict((one.get("breakdowns") or {}).get("dois-by-issued-year") or [])
            here, beside = printed.get(year, 0), [printed[near] for near in (year - 1, year + 1) if printed.get(near)]
            # or the year was registered in part
            known = {
                "at": "Crossref",
                "name": " ".join(html.unescape(one["title"]).split()),
                "year": year,
                "papers": here,
                "all": here >= max(MANY, min(beside, default=0) / 2),
            }
            if known["all"]:
                papers, known["papers"] = self.printed(one.get("ISSN") or [], year, like, here, rows)
                return known, papers, ["Crossref"] * bool(self.at_crossref.trouble)
        if self.at_crossref.trouble:
            return {}, [], ["Crossref"]
        query = urlencode(
            {
                "query": f'JOURNAL:"{" ".join(WORD.findall(name))}" AND PUB_YEAR:{year}',
                "resultType": "lite",
                "format": "json",
                "pageSize": str(MOST),
                **({"email": self.mail} if self.mail else {}),
            }
        )
        _, data = self.at_europepmc.json(f"{self.europepmc}/search?{query}", "resultList")
        here, papers = int(data.get("hitCount") or 0), (data.get("resultList") or {}).get("result") or []
        if here >= 2 * MANY:
            return (
                {"at": "Europe PMC", "name": name, "year": year, "papers": here, "all": True},
                [of_pmc(item) for item in papers] if here <= MOST else [],
                [],
            )
        return known, [], ["Europe PMC"] * bool(self.at_europepmc.trouble)

    def printed(self, issns: list[str], year: int, like: str, many: int, most: int) -> tuple[list[dict], int]:
        """The papers of a journal and a year at Crossref, and how many there are, if it counts `many` works: with some
        journals each figure is one. Where they are too many for one answer, so many (`most`) that are most `like` a
        reference. A journal has a number for what is printed and one for what is not, and its papers may know but one
        of them."""

        def ask(issn: str, rows: int, **more) -> tuple[list[dict], int]:
            query = urlencode(
                {
                    **more,
                    "filter": f"from-pub-date:{year},until-pub-date:{year},{PRINTS}",
                    "select": SELECT,
                    "rows": str(rows),
                    **self._mail(),
                }
            )
            _, data = self.at_crossref.json(f"{self.crossref}/journals/{issn}/works?{query}", "message")
            answer = data.get("message") or {}
            return [about(item) for item in answer.get("items") or []], int(answer.get("total-results") or 0)

        for issn in issns:
            papers, count = ask(issn, MOST if many <= MOST else 0)
            if many > MOST and count:
                papers, _ = (
                    ask(issn, MOST)
                    if count <= MOST
                    else ask(issn, most, **{"query.bibliographic": like})
                    if like
                    else ([], 0)
                )
            if count or self.at_crossref.trouble:
                return papers, count or many
        return [], many

    def _feed(self, url: str):
        """An answer of arXiv, as XML; an empty one where there is none."""
        status, body = self.at_arxiv.get(url, "application/atom+xml", none=(400, 404))
        try:
            return ElementTree.fromstring(body) if status == 200 else ElementTree.Element("none")
        except ElementTree.ParseError:
            self.at_arxiv.state.trouble = "arXiv gave an answer that cannot be read"
            return ElementTree.Element("none")

    def _mail(self) -> dict:
        return {"mailto": self.mail} if self.mail else {}

    def _crossref(self, work: dict, entry: str, titled_only: bool = False) -> None:
        query = urlencode(self._mail())
        status, data = self.at_crossref.json(
            f"{self.crossref}/works/{quote(work['ids']['doi'], safe='/')}" + (f"?{query}" if query else ""), "message"
        )
        message = data.get("message")
        if not isinstance(message, dict):
            work["crossref"] = status  # not registered at Crossref, or Crossref not reached
            return
        one = about(message)
        work.update(
            title=one["title"],
            author=one["author"],
            people=one["people"],
            year=one["year"],
            abstract=without_tags(str(message.get("abstract") or "")),
        )
        # Where the journal, the volume and the page agree, only a title speaks against the work: one that the reference
        # gives
        # and that is not the work's own. A title in brackets is a translation, "[On the soils of Finland]", and does
        # not.
        # behind the place stands no title, but a table may, in a PDF
        before = (
            re.match(rf"(?s).*\b{re.escape(one['volume'])}\b", entry)
            if work.get("by") == "place" and one["volume"]
            else None
        )
        left = (
            words(before[0] if before else entry)
            - words(one["title"])
            - words(one["journal"])
            - words(" ".join(a.get("family") or a.get("name") or "" for a in message.get("author") or []))
        )
        titled = (
            sum(w.isalpha() and len(w) > 3 for w in left) >= 5
            and in_latin(entry) == in_latin(one["title"])
            and not re.search(r"\[[^\[\]]{15,}\]", entry)
            and not whole(one["title"], entry)
            and not is_misspelt(one["title"], entry)
        )
        work["other"] = (
            titled and ("title" if same_signers(one, signers(entry, title_in(entry))) else True)
            if work.get("by") == "place"
            else work.get("by") != "title"
            and is_other(one, entry)
            and (titled or not same_place(one, entry, known=True))
        )
        page = {key: said for key, said in (work.get("differs") or {}).items() if key == "page"}
        work["differs"] = {} if work["other"] or titled_only else {**compare(one, entry), **page}
        if work["other"] == "title" and self.was_called_so(entry):
            work["other"], work["differs"] = False, {"printed": one["title"]}
        elif work["other"] == "title" and self.at_arxiv.trouble:
            work["missed"] = ["arXiv"]
        for update in message.get("updated-by") or []:
            kind = str(update.get("type") or "").lower().replace("-", "_")
            date = ((update.get("updated") or {}).get("date-parts") or [[]])[0]
            work["notices"].append(
                {
                    "type": kind,
                    "label": update.get("label") or kind.replace("_", " ").capitalize(),
                    "date": "-".join(f"{int(part):02d}" for part in date if isinstance(part, int)),
                    "url": link_of({"doi": str(update["DOI"]).lower()}) if update.get("DOI") else "",
                }
            )
        work["notices"].sort(key=lambda notice: notice["date"])
        for notice in work["notices"]:  # in order of time: a work reinstated after its retraction stands again
            if notice["type"] in RETRACTS or notice["type"] == "reinstatement":
                work["retracted"] = notice["type"] in RETRACTS
        work["open"] = any(
            "creativecommons.org/" in str(licence.get("URL") or "") for licence in message.get("license") or []
        )

    def was_called_so(self, entry: str) -> bool:
        """Whether arXiv has a paper with the title that a reference gives, by the people whom it names: it was given
        another one in print."""
        records = self.has_arxiv(title_in(entry))
        return any(is_it({**one, "differs": compare(one, entry)}, entry, False) for one in records)

    # ---- its text, if it is open
    # --------------------------------------------------------------------------------------

    def at_pmc(self, work: dict, entry: str = "") -> dict | None:
        """The full text of a work that PubMed Central holds as open access; None when Europe PMC has none. On the way
        the work learns its other numbers, its title, a retraction that PubMed knows of, and its abstract."""
        ids = work["ids"]
        query = (
            f"PMCID:{ids['pmcid']}"
            if ids.get("pmcid")
            else f'DOI:"{ids["doi"]}"'
            if ids.get("doi")
            else f"EXT_ID:{ids['pmid']} AND SRC:MED"
            if ids.get("pmid")
            else ""
        )
        if not query:
            return None
        params = urlencode(
            {
                "query": query,
                "resultType": "core",
                "format": "json",
                "pageSize": "1",
                **({"email": self.mail} if self.mail else {}),
            }
        )
        _, data = self.at_europepmc.json(f"{self.europepmc}/search?{params}", "resultList")
        work["unreached"] = work.get("unreached") or self.at_europepmc.trouble
        found = next(iter((data.get("resultList") or {}).get("result") or []), None)
        if not found:
            if not self.at_europepmc.trouble and not ids.get("doi") and not ids.get("arxiv"):
                work.update(found=False, why="no such number at PubMed")
            return None
        for key in ("pmcid", "pmid", "doi"):
            if found.get(key) and not ids.get(key):
                ids[key] = str(found[key]).lower() if key == "doi" else str(found[key])
        if not work["title"]:
            one = of_pmc(found)
            work.update({key: one[key] for key in ("title", "author", "people", "year")}, other=is_other(one, entry))
            work["differs"] = {} if work["other"] else compare(one, entry)
        if "Retracted Publication" in ((found.get("pubTypeList") or {}).get("pubType") or []) and not work["retracted"]:
            work["notices"].append({"type": "retraction", "label": "Retracted publication", "date": "", "url": ""})
            work["retracted"] = True
        work["link"] = work["link"] or link_of(ids)
        work["abstract"] = work["abstract"] or without_tags(str(found.get("abstractText") or ""))
        if not ids.get("pmcid") or found.get("isOpenAccess") != "Y":
            return None
        status, body, trouble = self._file_of(ids["pmcid"])
        work["unreached"] = work.get("unreached") or trouble
        try:
            title, text = paper_text(body) if status == 200 and body else ("", "")
        except ElementTree.ParseError:
            return None
        return (
            {
                "title": title or work["title"],
                "text": text,
                "where": "PubMed Central",
                "part": "full text",
                "marked": REF in text,
                "url": f"https://pmc.ncbi.nlm.nih.gov/articles/{ids['pmcid']}/",
            }
            if len(text) > 400
            else None
        )

    def _file_of(self, number: str) -> tuple[int, bytes, str]:
        """An open paper in JATS, from Europe PMC or from PubMed Central itself; and why there is none, if neither has
        answered."""
        status, body = self.texts.get(f"{self.europepmc}/{number}/fullTextXML", accept="application/xml")
        if trouble := self.texts.trouble:  # its search may answer all the same
            status, body = self.from_ncbi(number)
            trouble = self.at_ncbi.trouble and trouble
        return status, body, trouble

    def from_ncbi(self, number: str) -> tuple[int, bytes]:
        """The same file of an open paper from PubMed Central itself, for the days on which Europe PMC gives none."""
        query = urlencode(
            {
                "db": "pmc",
                "id": number.removeprefix("PMC"),
                "tool": "SaysWhere",
                **({"email": self.mail} if self.mail else {}),
            }
        )
        return self.at_ncbi.get(f"{self.ncbi}/efetch.fcgi?{query}", accept="application/xml", none=(400, 404))

    def at_arxiv_api(self, work: dict, entry: str = "") -> None:
        """An arXiv paper's title, authors and abstract, from arXiv's own API, or from DataCite when that does not
        answer; a number that arXiv does not have."""
        number = work["ids"].get("arxiv")
        found = self._feed(f"{self.arxiv}?{urlencode({'id_list': number})}").find(f"{ATOM}entry")
        one = of_arxiv(found) if found is not None else {"title": "Error", "abstract": ""}
        if trouble := self.at_arxiv.trouble:
            _, data = self.at_datacite.json(f"{self.datacite}/dois/10.48550/arXiv.{quote(number, safe='/')}", "data")
            if not data:  # that DataCite has no such number says nothing: the paper may be of today
                work["unreached"] = work.get("unreached") or trouble
                return
            one = of_datacite(data["data"])
        if not one["abstract"] or one["title"] == "Error":
            if not work["ids"].get("doi"):
                work.update(found=False, why="no such number at arXiv")
            return
        if not work["title"]:
            work.update({key: one[key] for key in ("title", "author", "people", "year")}, other=is_other(one, entry))
            work["differs"] = {} if work["other"] else compare(one, entry)
        work["abstract"] = work["abstract"] or one["abstract"]

    def open_copies(self, work: dict) -> dict:
        """Where open copies of the work are, as far as OpenAlex knows: "pages" to read and "pdf", an address that is
        only shown; "access" is open, closed or unknown; "kept", under what number OpenAlex keeps the text of a PDF of
        it, and "free", whether the licence of that lets anybody read it with a program."""
        ids = work["ids"]
        doi = ids.get("doi") or (f"10.48550/arxiv.{ids['arxiv']}" if ids.get("arxiv") else "")
        name = f"https://doi.org/{quote(doi, safe='/')}" if doi else work.get("openalex")
        if not name:
            return {"access": "unknown", "pages": [], "pdf": ""}
        data: dict = {}
        # a field that it does not know spoils the whole request
        for more in (",id,has_content", "") if self.openalex_key else ("",):
            params = {
                "select": "open_access,best_oa_location,locations,abstract_inverted_index" + more,
                **({"api_key": self.openalex_key} if self.openalex_key else {"mailto": self.mail} if self.mail else {}),
            }
            status, data = self.at_openalex.json(f"{self.openalex}/works/{name}?{urlencode(params)}", "open_access")
            if status != 400:
                break
        if self.openalex_key:  # without a key it hardly ever answers
            work["unreached"] = work.get("unreached") or self.at_openalex.trouble
        pages, pdf, access, licences = [], "", "unknown", []
        if isinstance(data.get("open_access"), dict):
            access = "open" if data["open_access"].get("is_oa") else "closed"
            for one in [data.get("best_oa_location") or {}, *(data.get("locations") or [])]:
                if one.get("is_oa", True) and one:
                    pdf = pdf or one.get("pdf_url") or ""
                    licences.append(str(one.get("license") or ""))
                    page = one.get("landing_page_url") or ""
                    if page and page not in pages and not page.lower().split("?")[0].endswith(".pdf"):
                        pages.append(page)
            index = data.get("abstract_inverted_index")
            if index and not work["abstract"]:
                placed = sorted((at, word) for word, places in index.items() for at in places)
                work["abstract"] = " ".join(word for _, word in placed)
        elif work["open"]:  # OpenAlex did not answer, but Crossref names an open licence
            access, pages = "open", [link_of({"doi": doi})]
        kept = str(data.get("id") or "").rsplit("/", 1)[-1] if (data.get("has_content") or {}).get("grobid_xml") else ""
        return {
            "access": access,
            "pages": pages[:3],
            "pdf": pdf,
            "kept": kept,
            "free": any(one.startswith(("cc", "public-domain")) for one in licences),
        }

    def kept_text(self, number: str) -> dict:
        """The text of a paper as OpenAlex keeps it, read by GROBID out of an open PDF: with the person's key a hundred
        of them a day cost nothing. "outcome" is "read", "allowance" when that is used up, or "" for no text."""
        if time.monotonic() < self.spent:
            return {"outcome": "allowance"}
        status, body = self.at_content.get(
            f"{self.content}/works/{number}.grobid-xml?{urlencode({'api_key': self.openalex_key})}",
            "application/xml",
            none=(404, 429),
        )
        if status == 429:
            self.spent = time.monotonic() + 3600
            return {"outcome": "allowance"}
        try:
            if body[:2] == b"\x1f\x8b":
                body = zlib.decompressobj(31).decompress(body, MAX_ANSWER)
            title, text = paper_text(body) if status == 200 and body else ("", "")
        except (ElementTree.ParseError, zlib.error):
            title, text = "", ""
        return {"outcome": "read", "title": title, "text": text, "marked": REF in text} if text else {"outcome": ""}
