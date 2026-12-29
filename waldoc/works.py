# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""A cited work: whether it exists, whether it is the one that the reference describes, whether it was retracted, and its
text if it is open.

A reference is brought to its identifiers (a DOI, a PubMed or PubMed Central number, an arXiv number); one without any is
looked up at Crossref by its title, or, where it gives no title, by its first author, journal, year, volume and first page,
all of them together. Then:

- a DOI that Crossref does not know is asked for at doi.org, which knows the DOIs of every agency: one that is nowhere is
  "no such DOI"; one that leads to another work than the reference describes is said to;
- its notices come from Crossref, which carries the Retraction Watch database;
- its text is the full text from Europe PMC, which serves PubMed Central's open-access papers to programs; else arXiv's
  page; else the page of an open copy that OpenAlex knows (it needs a free key); else, and this is said, only the abstract.

What is sent out is the reference: an identifier or its own words. Every service is asked at the pace it allows,
whoever is needed soonest first, with a User-Agent that names the program and the person's e-mail."""

from __future__ import annotations

import html
import json
import re
import threading
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ElementTree
from urllib.parse import quote, urlencode
from xml.sax.saxutils import escape

from .fetch import Gate, agent
from .page import FORMULA, tidied
from .sentences import GAP, plainly

DOI = re.compile(r"\b(10\.\d{4,9}/[^\s\"<>\u201d\u00bb]+)", re.I)
PMID = re.compile(r"(?:\bPMID:?\s*|pubmed\.ncbi\.nlm\.nih\.gov/|ncbi\.nlm\.nih\.gov/pubmed/)(\d{4,9})\b", re.I)
PMCID = re.compile(r"\bPMC\s?(\d{4,9})\b", re.I)
ARXIV = re.compile(r"(?:\barXiv:\s*|arxiv\.org/(?:abs|pdf|html)/|10\.48550/arXiv\.)(\d{4}\.\d{4,5}|[a-z-]+(?:\.[A-Z]{2})?/\d{7})", re.I)
RETRACTS = {"retraction", "withdrawal", "removal"}
MAX_ANSWER = 20_000_000  # bytes of one answer of a service
# What a paper's text is not: the numbers of references, tables, figures and formulas.
JATS_SKIP = {"xref", "table-wrap", "fig", "ref-list", "supplementary-material", "disp-formula", "inline-formula", "tex-math", "label",
             "object-id", "journal-meta", "contrib-group", "aff", "author-notes", "history", "permissions", "funding-group", "back",
             "fn-group", "ack", "glossary", "app-group"}
WORD = re.compile(r"\w+")
SELECT = "DOI,title,author,issued,container-title,short-container-title,volume,page,article-number"


def identifiers(text: str) -> dict:
    """The identifiers in a reference or an address: doi, pmid, pmcid, arxiv."""
    ids: dict[str, str] = {}
    found = ARXIV.search(text)
    if found:
        ids["arxiv"] = found[1]
    found = DOI.search(text)
    if found:
        doi = found[1]
        while True:
            before = doi
            doi = doi.rstrip(".,;:!?'\"*")
            for opening, closing in ("()", "[]"):
                if doi.endswith(closing) and doi.count(closing) > doi.count(opening):
                    doi = doi[:-1]
            if doi == before:
                break
        if not doi.lower().startswith("10.48550/arxiv."):
            ids["doi"] = doi.lower()
    found = PMCID.search(text)
    if found:
        ids["pmcid"] = "PMC" + found[1]
    found = PMID.search(text)
    if found:
        ids["pmid"] = found[1]
    return ids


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


def words(text: str) -> set[str]:
    return {w for w in WORD.findall(plainly(text)) if len(w) > 2}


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


def jats_text(xml: bytes) -> tuple[str, str]:
    """The title and the paragraphs of a paper in JATS, the format of PubMed Central: the abstract and the body, without
    the numbers of references, tables, figures and formulas, a gap where each of them stood."""
    root = parsed_xml(xml)

    def local(element) -> str:
        return element.tag.rsplit("}", 1)[-1] if isinstance(element.tag, str) else ""

    def text_of(element) -> str:
        parts = [element.text or ""]
        for child in element:
            inside = text_of(child) if local(child) == "xref" else ""
            if local(child) not in JATS_SKIP or re.search(r"[^\W\d_]{2}", inside):  # "Table 2", "Smith et al." are words
                parts.append(inside or text_of(child))
            else:
                parts.append(FORMULA if "formula" in local(child) else GAP)
            parts.append(child.tail or "")
        return "".join(parts)

    def paragraphs(element, out: list[str]) -> None:
        for child in element:
            name = local(child)
            if name in JATS_SKIP:
                continue
            if name in ("p", "title"):
                line = tidied(" ".join(text_of(child).split())).strip(" " + GAP)
                if line:
                    out.append(line)
            else:
                paragraphs(child, out)

    title, out = "", []
    for element in root.iter():
        name = local(element)
        if name == "article-title" and not title:
            title = " ".join(text_of(element).replace(GAP, "").split())
        elif name in ("abstract", "body"):
            paragraphs(element, out)
    return title, "\n\n".join(out)


def without_tags(text: str) -> str:
    """An abstract as a service gives it, with tags of HTML or JATS, as paragraphs."""
    text = re.sub(r"<(?:jats:)?(?:title|h\d)>\s*Abstract\s*</[^>]+>", "", text, flags=re.I)
    text = re.sub(r"</(?:jats:)?(?:p|title|sec|h\d)>", "\n\n", text)
    return "\n\n".join(" ".join(html.unescape(part).split()) for part in re.sub(r"<[^>]+>", "", text).split("\n\n") if part.strip())


# ---- is it the work that the reference describes ---------------------------------------------------------------------

def about(item: dict) -> dict:
    """What Crossref says of a work, plainly: its title, its first author, its year, its journal, its volume and page."""
    first, second = ([a.get("family") or a.get("name") or "" for a in item.get("author") or []] + ["", ""])[:2]
    year = (((item.get("issued") or {}).get("date-parts") or [[None]])[0] or [None])[0]
    names = [*(item.get("container-title") or []), *(item.get("short-container-title") or [])]
    page = str(item.get("page") or item.get("article-number") or "")
    title = html.unescape(re.sub(r"<[^>]+>", " ", " ".join(item.get("title") or [])))
    return {"title": " ".join(title.split()), "author": first, "second": second, "year": year, "journal": html.unescape(" | ".join(names)),
            "volume": str(item.get("volume") or ""), "page": re.split(r"[-\u2013,]", page)[0].strip()}


def names(entry: str, author: str) -> bool:
    return bool(re.search(r"(?<!\w)" + re.escape(plainly(author)) + r"(?!\w)", plainly(entry)))


def same_people(work: dict, entry: str) -> bool | None:
    """Whether a reference names the first author of a work and its year, give or take one; None if no author is known."""
    if not work["author"]:
        return None
    return (not work["year"] or any(str(y) in entry for y in (work["year"] - 1, work["year"], work["year"] + 1))) and names(entry, work["author"])


def same_place(work: dict, entry: str) -> bool:
    """Whether a reference gives a work's volume and first page and names its journal, each word of the journal's short
    name beginning a word of the long one: "N Engl J Med". In a journal whose every paper begins at page 1 the page says
    little, and the second author has to stand there too."""
    numbers, page = set(re.findall(r"\w*\d\w*", entry.lower())), work["page"].lower()
    if not work["volume"] or work["volume"].lower() not in numbers or not numbers & {page, page.lstrip("e"), page.rstrip("abcdefgh")} - {""}:
        return False
    if page == "1" and not (work["second"] and names(entry, work["second"])):
        return False
    whole = [w for w in WORD.findall(plainly(work["journal"])) if len(w) > 2]
    written = [w for w in WORD.findall(plainly(entry)) if w.isalpha()]
    return any(w == name or (len(w) > 2 and name.startswith(w)) for w in written for name in whole)


def is_titled(work: dict, entry: str) -> bool:
    """Whether a reference gives a title of a word or two as a title, with a stop before it and after it."""
    title = r"\W+".join(map(re.escape, WORD.findall(plainly(work["title"]))))
    return len(title) > 4 and bool(re.search(rf"[.:)\"\u201c]\s*{title}\s*[.,?!\"\u201d]", plainly(entry)))


def in_latin(text: str) -> bool:
    letters = [c for c in text if c.isalpha()]
    return 2 * sum(c < "\u0250" for c in letters) >= len(letters)


def is_other(work: dict, entry: str) -> bool:
    """Whether a reference describes another work: neither the title nor the first author stands in it. A work whose title
    is kept in another alphabet than the reference cannot be told."""
    want, have, people = words(work["title"]), words(entry), same_people(work, entry)
    return len(have) >= 5 and people is not True and len(want & have) < 0.5 * len(want) and (people is False or len(want) >= 3) \
        and in_latin(entry) == in_latin(work["title"])


class Service:
    """One service, asked politely: a few requests at a time, a pause between them, the contact in the User-Agent."""

    def __init__(self, contact: str, pause: float, at_once: int = 1, proxies: dict | None = None, timeout: float = 30.0):
        self.agent, self.gate, self.timeout = agent(contact), Gate(pause, at_once), timeout
        self.state = threading.local()
        self.opener = urllib.request.build_opener(*([urllib.request.ProxyHandler(proxies)] if proxies is not None else []))

    @property
    def down(self) -> bool:
        """Whether this thread's last request could not reach the service at all."""
        return getattr(self.state, "down", False)

    def get(self, url: str, accept: str = "application/json") -> tuple[int, bytes]:
        """The status and the body of an answer; 0 and nothing when the service could not be reached."""
        request = urllib.request.Request(url, headers={"User-Agent": self.agent, "Accept": accept})
        for attempt in range(3):
            with self.gate():
                try:
                    with self.opener.open(request, timeout=self.timeout) as answer:
                        self.state.down = False
                        return answer.status, answer.read(MAX_ANSWER)
                except urllib.error.HTTPError as error:
                    self.state.down = error.code in (429, 503)  # it did not say; it asked for patience
                    if not self.state.down:
                        return error.code, b""
                    asked = error.headers.get("Retry-After") or ""
                    self.gate.hold(min(30.0, float(asked)) if asked.isdigit() else 5.0 if self.gate.pause else 0.0)
                except (urllib.error.URLError, OSError, ValueError):
                    self.state.down = True
                    return 0, b""
        return 0, b""

    def json(self, url: str):
        status, body = self.get(url)
        try:
            return status, json.loads(body) if status == 200 else None
        except ValueError:
            return status, None


class Works:
    """Cited works, by their identifiers or their references: what they are, their notices, and their text when it is open."""

    def __init__(self, contact: str, openalex_key: str = "", crossref: str = "https://api.crossref.org",
                 europepmc: str = "https://www.ebi.ac.uk/europepmc/webservices/rest", arxiv: str = "https://export.arxiv.org/api/query",
                 openalex: str = "https://api.openalex.org", handles: str = "https://doi.org/api/handles", pause: float = 0.12, proxies: dict | None = None):
        self.crossref, self.europepmc, self.arxiv, self.openalex, self.handles = crossref, europepmc, arxiv, openalex, handles
        self.openalex_key, self.mail = openalex_key, contact if "@" in contact and "://" not in contact else ""
        # Crossref lets one who names an e-mail ask for ten works a second and three searches, three at once; arXiv asks for
        # three seconds between requests, one at a time.
        self.at_crossref, self.at_europepmc, self.at_openalex, self.at_doi = (Service(contact, pause, 3, proxies) for _ in range(4))
        self.searches, self.at_arxiv = Service(contact, 3 * pause, 1, proxies), Service(contact, 25 * pause, 1, proxies)

    # ---- what a work is ---------------------------------------------------------------------------------------------

    def resolve(self, ids: dict, entry: str = "", titled: bool = False) -> dict:
        """A work: its identifiers, its title, its notices and whether it was retracted. "found" is False for a reference
        that matched nothing, and for a DOI that does not exist ("why"); "other" says that the reference describes another
        work than its DOI; "unreached" that Crossref could not be asked. `titled`: the reference is a title and no more."""
        work = {"ids": dict(ids), "title": "", "notices": [], "retracted": False, "found": True, "open": False, "abstract": ""}
        ids = work["ids"]
        if not ids:
            item = self._look_up(entry, titled)
            work["unreached"] = self.searches.down
            if item:
                ids["doi"], work["by"] = str(item["DOI"]).lower(), item["by"]
            else:
                work.update(found=False, why="not at Crossref")
        if ids.get("doi"):
            self._crossref(work, "" if work.get("by") == "title" else entry)
            work["unreached"] = self.at_crossref.down
            if work.get("crossref") == 404:  # not at Crossref: at another agency (DataCite, say), or nowhere
                status, data = self.at_doi.json(f"{self.handles}/{quote(ids['doi'], safe='/')}")
                if status == 404 or (data or {}).get("responseCode") == 100:
                    work["found"], work["why"] = False, "no such DOI"
        work["link"] = link_of(ids)
        return work

    def _look_up(self, entry: str, titled: bool) -> dict | None:
        """The work of a reference that gives no identifier, if Crossref has one with nearly all the words of its title in
        the reference, and its first author and year; or one with the same author, journal, year, volume and first page."""
        have = words(entry)
        if len(have) < 2:
            return None
        query = urlencode({"query.bibliographic": entry[:400], "rows": "5", "select": SELECT, **self._mail()})
        _, data = self.searches.json(f"{self.crossref}/works?{query}")
        items = [i for i in ((data or {}).get("message") or {}).get("items") or [] if i.get("DOI")]
        for item in items:
            one = about(item)
            want = words(one["title"])
            if len(want) >= 3 and len(want & have) >= 0.85 * len(want) and (
                    len(want & have) >= 0.9 * len(have) if titled else same_people(one, entry) is not False):
                return {**item, "by": "title"}
            if len(want) < 3 and not titled and same_people(one, entry) and is_titled(one, entry):
                return {**item, "by": "title"}
        for item in items:
            one = about(item)
            if not titled and same_people(one, entry) and same_place(one, entry):
                return {**item, "by": "place"}
        return None

    def _mail(self) -> dict:
        return {"mailto": self.mail} if self.mail else {}

    def _crossref(self, work: dict, entry: str) -> None:
        query = urlencode(self._mail())
        status, data = self.at_crossref.json(f"{self.crossref}/works/{quote(work['ids']['doi'], safe='/')}" + (f"?{query}" if query else ""))
        message = (data or {}).get("message")
        if not isinstance(message, dict):
            work["crossref"] = status  # not registered at Crossref, or Crossref not reached
            return
        one = about(message)
        work.update(title=one["title"], author=one["author"], year=one["year"], abstract=without_tags(str(message.get("abstract") or "")))
        if work.get("by") == "place":  # a title that the reference gives must be the work's own
            left = words(entry) - words(one["title"]) - words(one["journal"]) - {plainly(a.get("family") or "") for a in message.get("author") or []}
            work["other"] = sum(1 for w in left if w.isalpha() and len(w) > 3) >= 5
        elif is_other(one, entry):
            work["other"] = True
        for update in message.get("updated-by") or []:
            kind = str(update.get("type") or "").lower().replace("-", "_")
            date = ((update.get("updated") or {}).get("date-parts") or [[]])[0]
            work["notices"].append({"type": kind, "label": update.get("label") or kind.replace("_", " ").capitalize(),
                                    "date": "-".join(f"{int(part):02d}" for part in date if isinstance(part, int)),
                                    "url": link_of({"doi": str(update["DOI"]).lower()}) if update.get("DOI") else ""})
        work["notices"].sort(key=lambda notice: notice["date"])
        for notice in work["notices"]:  # in order of time: a work reinstated after its retraction stands again
            if notice["type"] in RETRACTS or notice["type"] == "reinstatement":
                work["retracted"] = notice["type"] in RETRACTS
        work["open"] = any("creativecommons.org/" in str(licence.get("URL") or "") for licence in message.get("license") or [])

    # ---- its text, if it is open --------------------------------------------------------------------------------------

    def at_pmc(self, work: dict, entry: str = "") -> dict | None:
        """The full text of a work that PubMed Central holds as open access; None when Europe PMC has none. On the way the
        work learns its other numbers, its title, a retraction that PubMed knows of, and its abstract."""
        ids = work["ids"]
        query = f"PMCID:{ids['pmcid']}" if ids.get("pmcid") else f'DOI:"{ids["doi"]}"' if ids.get("doi") else \
            f"EXT_ID:{ids['pmid']} AND SRC:MED" if ids.get("pmid") else ""
        if not query:
            return None
        params = urlencode({"query": query, "resultType": "core", "format": "json", "pageSize": "1", **({"email": self.mail} if self.mail else {})})
        _, data = self.at_europepmc.json(f"{self.europepmc}/search?{params}")
        found = next(iter(((data or {}).get("resultList") or {}).get("result") or []), None)
        if not found:
            if not self.at_europepmc.down and not ids.get("doi") and not ids.get("arxiv"):
                work.update(found=False, why="no such number at PubMed")
            return None
        for key in ("pmcid", "pmid", "doi"):
            if found.get(key) and not ids.get(key):
                ids[key] = str(found[key]).lower() if key == "doi" else str(found[key])
        if not work["title"]:
            work["title"] = " ".join(html.unescape(str(found.get("title") or "")).split())
            author = str(found.get("authorString") or "").split(" ")[0].strip(",.")
            year = int(found["pubYear"]) if str(found.get("pubYear") or "").isdigit() else None
            work.update(author=author, year=year)
            if is_other({"title": work["title"], "author": author, "year": year}, entry):
                work["other"] = True
        if "Retracted Publication" in ((found.get("pubTypeList") or {}).get("pubType") or []) and not work["retracted"]:
            work["notices"].append({"type": "retraction", "label": "Retracted publication", "date": "", "url": ""})
            work["retracted"] = True
        work["link"] = work["link"] or link_of(ids)
        work["abstract"] = work["abstract"] or without_tags(str(found.get("abstractText") or ""))
        if not ids.get("pmcid") or found.get("isOpenAccess") != "Y":
            return None
        status, body = self.at_europepmc.get(f"{self.europepmc}/{ids['pmcid']}/fullTextXML", accept="application/xml")
        try:
            title, text = jats_text(body) if status == 200 and body else ("", "")
        except ElementTree.ParseError:
            return None
        return {"title": title or work["title"], "text": text, "where": "PubMed Central", "part": "full text",
                "url": f"https://pmc.ncbi.nlm.nih.gov/articles/{ids['pmcid']}/"} if len(text) > 400 else None

    def at_arxiv_api(self, work: dict, entry: str = "") -> None:
        """An arXiv paper's title and abstract, from arXiv's own API; a number that arXiv does not have."""
        number = work["ids"].get("arxiv")
        status, body = self.at_arxiv.get(f"{self.arxiv}?{urlencode({'id_list': number})}", accept="application/atom+xml")
        try:
            root = ElementTree.fromstring(body) if status == 200 and body else None
        except ElementTree.ParseError:
            root = None
        if root is None:
            return
        atom = "{http://www.w3.org/2005/Atom}"
        found = root.find(f"{atom}entry")
        title = " ".join((found.findtext(f"{atom}title") or "").split()) if found is not None else ""
        summary = " ".join((found.findtext(f"{atom}summary") or "").split()) if found is not None else ""
        if not summary or title == "Error":
            if not work["ids"].get("doi"):
                work.update(found=False, why="no such number at arXiv")
            return
        if not work["title"]:
            author = (found.findtext(f"{atom}author/{atom}name") or "").split()
            year = (found.findtext(f"{atom}published") or "")[:4]
            work.update(title=title, author=author[-1] if author else "", year=int(year) if year.isdigit() else None)
            work["other"] = is_other({"title": title, "author": work["author"], "year": work["year"]}, entry)
        work["abstract"] = work["abstract"] or summary

    def open_copies(self, work: dict) -> dict:
        """Where open copies of the work are, as far as OpenAlex knows: "pages" to read and "pdf", an address that is only
        shown; "access" is open, closed or unknown."""
        doi = work["ids"].get("doi")
        if not doi:
            return {"access": "unknown", "pages": [], "pdf": ""}
        params = {"select": "open_access,best_oa_location,locations,abstract_inverted_index",
                  **({"api_key": self.openalex_key} if self.openalex_key else {"mailto": self.mail} if self.mail else {})}
        _, data = self.at_openalex.json(f"{self.openalex}/works/https://doi.org/{quote(doi, safe='/')}?{urlencode(params)}")
        pages, pdf, access = [], "", "unknown"
        if isinstance(data, dict) and isinstance(data.get("open_access"), dict):
            access = "open" if data["open_access"].get("is_oa") else "closed"
            for one in [data.get("best_oa_location") or {}, *(data.get("locations") or [])]:
                if one.get("is_oa", True) and one:
                    pdf = pdf or one.get("pdf_url") or ""
                    page = one.get("landing_page_url") or ""
                    if page and page not in pages and not page.lower().split("?")[0].endswith(".pdf"):
                        pages.append(page)
            index = data.get("abstract_inverted_index")
            if index and not work["abstract"]:
                placed = sorted((at, word) for word, places in index.items() for at in places)
                work["abstract"] = " ".join(word for _, word in placed)
        elif work["open"]:  # OpenAlex did not answer, but Crossref names an open licence
            access, pages = "open", [link_of({"doi": doi})]
        return {"access": access, "pages": pages[:3], "pdf": pdf}
