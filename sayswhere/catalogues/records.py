# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""What each service says of a work, in one form for all."""

from __future__ import annotations

import html
import re

from ..files import raised
from ..references import LOST, PARTICLES, identifiers, people_in, title_at, year_in
from ..text import GAP
from .questions import words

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
