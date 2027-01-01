# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 SergeyChere
"""One source: what it is, and its text."""

from __future__ import annotations

import re
from collections.abc import Callable
from urllib.parse import urlsplit

from .. import manuscript
from ..catalogues import Works, sent
from ..net import AGAIN, Web, clean
from ..text import Worded
from .cutting import as_text, is_it, of_pdf

ARXIV = "https://arxiv.org"
AT_ARXIV = re.compile(r"arxiv\.org/abs/([\w./-]+)")
WHOLE = 8000  # characters: a page of a paper with less text than this is not the whole paper
# told of a work
ABOUT = (
    "ids",
    "title",
    "people",
    "found",
    "why",
    "missed",
    "near",
    "also",
    "journal",
    "unheard",
    "there",
    "cited",
    "by",
    "other",
    "stray",
    "differs",
    "notices",
    "retracted",
    "link",
    "unreached",
    "openalex",
    "cites",  # the DOIs of what a work cites, and the references without one, in words
    "cites_words",
)
# an address, also one that leaves out how it begins: "oeis.org/A000045"; small letters only, so that "J.Org.Chem." is
# none
ADDRESS = re.compile(
    r"[hH]ttps?://[^\s<>\"\u201c\u201d]+|(?<![\w@./-])(?:(?:www\.(?:[a-z\d-]+\.)+[a-z]{2,}"
    r"|(?:[a-z\d-]{2,}\.)+[a-z]{2,}(?=/[\w~]))(?:/[^\s<>\"\u201c\u201d]*)?|(?:[a-z\d-]{3,}\.)+(?:org|com|net|edu"
    r"|gov|int|io)(?![\w./]))"
)
NOWHERE = {"outcome": ""}


class Finder:
    """`works` knows what a source is, `web` reads the pages of sites."""

    def __init__(self, works: Works, web: Web):
        self.works, self.web = works, web

    def look(self, source: dict, tell: Callable[[dict], None] = lambda so_far: None) -> dict:
        """What a source is, and its text: the work ("found", "why", "other", "notices", "retracted", "title", "link"),
        then "outcome": "read" with "sentences", "part" and "url", or why there is no text. `tell` is called with what
        is known before the text is found."""
        item, work, address = self.identify(source)
        return item if "outcome" in item else self.read(source["text"], item, work, address, tell)

    def read(
        self,
        entry: str,
        item: dict,
        work: dict,
        address: str = "",
        tell: Callable[[dict], None] = lambda so_far: None,
    ) -> dict:
        """The text of what `identify` has told of: of a work, or of the page at an address."""
        if address:
            page = self.web.read(address, of_pdf)
            part = "full text" if "sentences" in page else "web page"
            return {**item, "title": page.get("title", ""), **as_text(page, part)}
        tell(item)
        return _TextSearch(self, work, entry, tell).find()

    def identify(self, source: dict) -> tuple[dict, dict, str]:
        """What a source is, before its text is looked for: what is told of it, with an "outcome" where the way ends
        here; the work; and an address of its own that may be read."""
        ids, entry, address = dict(source.get("ids") or {}), source["text"], address_of(source)
        reads = bool(source.get("titled")) or manuscript.is_reference(ADDRESS.sub(" ", entry))
        described = reads and _may_be_sent(source, address)
        if not ids and not address and not described:
            return {"outcome": "unasked", "query": sent(entry)} if reads else {"outcome": "not-asked"}, {}, ""
        work: dict = {"ids": {}}
        if ids or described:
            work = self.works.known(ids, entry, bool(source.get("titled")))
        told = told_of(work)
        if work["ids"] or work.get("by"):
            return told if work["found"] else {**told, "outcome": "not-found"}, work, ""
        if address:  # its owner, who may be the author, would see who reads
            asks = {} if source.get("agreed") else {"outcome": "address"}
            return {**told, "found": True, "link": address, **asks}, work, address
        return told | _why_not(work), work, ""

    def book(self, isbn: str) -> tuple[dict, dict]:
        """What is told of the book with an ISBN, and the work."""
        work = self.works.book(isbn)
        return told_of(work) | ({} if work["found"] else _why_not(work)), work


def told_of(work: dict) -> dict:
    return {key: work[key] for key in ABOUT if work.get(key)}


def _why_not(work: dict) -> dict:
    """The outcome for a work that nobody has, or that a service may have which has not answered."""
    silent = work["unreached"]
    return {"outcome": "error", "note": silent} if silent else {"outcome": "not-found"}


def address_of(source: dict) -> str:
    """The address that a source gives; "" for none."""
    address = source.get("address") or next(iter(ADDRESS.findall(source["text"])), "").rstrip(".,;)")
    return clean(address if "://" in address or not address else f"https://{address}") or ""


def _may_be_sent(source: dict, address: str) -> bool:
    """Whether the words of a source go out to look it up. Those of an entry of the list go unasked, and of what a
    reference manager wrote. Whatever else reads like a reference is the manuscript's own text: the title of an
    unpublished paper, an interview in a footnote. The person sees it word for word and says whether it may be looked
    up; to agree to an address is to agree to that alone."""
    return bool(source.get("listed") or source.get("managed") or source.get("agreed") and not address)


def _length(item: dict) -> int:
    return sum(len(one["text"]) for one in item.get("sentences", ()))


def _site(address: str) -> str:
    return urlsplit(address).netloc


class _TextSearch:
    """The text of one work, looked for in one place after another: at PubMed Central, on the pages of open copies,
    among the texts that OpenAlex keeps, in a PDF. If none has it, the abstract, and why."""

    def __init__(self, finder: Finder, work: dict, entry: str, tell: Callable[[dict], None]):
        self.works, self.web, self.work, self.entry, self.tell = finder.works, finder.web, work, entry, tell
        self.arxiv = work["ids"].get("arxiv")
        self.page, self.tried = NOWHERE, NOWHERE  # the page read last, and the file
        self.refused = False  # whether a site lets no program read it
        self.copies: dict = {"access": "open", "pages": [], "pdf": ""}
        self.text: dict = {}  # that of the page

    def find(self) -> dict:
        return self._at_pmc() or self._on_pages() or self._kept() or self._in_pdf() or self._without_text()

    @property
    def _known(self) -> int:
        """How much is known already: a text has to be longer than that."""
        return max(_length(self.text), len(self.work["abstract"]))

    def _read(self, text: dict, **more: str) -> dict:
        return {**told_of(self.work), **text, **more}

    def _at_pmc(self) -> dict | None:
        full = self.works.at_pmc(self.work, "" if self.work.get("by") else self.entry)
        self.tell(told_of(self.work))
        return self._read(as_text({**full, "outcome": "read"}, "full text"), where=full["where"]) if full else None

    def _on_pages(self) -> dict | None:
        """At arXiv, or where OpenAlex knows an open copy."""
        if self.arxiv:
            self._visit(f"{ARXIV}/html/{self.arxiv}")
        if self.page["outcome"] != "read":
            self.copies = self.works.open_copies(self.work)
        for address in self.copies["pages"]:
            if self.page["outcome"] != "read":
                at_arxiv = AT_ARXIV.search(address)
                self._visit(f"{ARXIV}/html/{at_arxiv[1]}" if at_arxiv else address, of_pdf)
        self.text = as_text(self.page, "full text")
        if _length(self.text) < WHOLE:
            return None
        return self._read(self.text, where=_site(self.text["url"]), pdf=self.copies["pdf"])

    def _visit(self, address: str, *pdf: Callable[[bytes], dict]) -> None:
        self.page = self.web.read(address, *pdf)
        if "sentences" in self.page and not is_it(self.page, self.work["title"]):  # a cover, say, or an annex
            self.page, self.tried = {"outcome": "pdf"}, self.page
        self.refused = self.refused or self.page["outcome"].startswith("refused")

    def _kept(self) -> dict | None:
        """What a site does not let programs read is not taken by another door either, unless its licence is open."""
        self.kept = NOWHERE
        if self.copies.get("kept") and (self.copies["free"] or not self.refused):
            self.kept = self.works.kept_text(self.copies["kept"])
        text = as_text({**self.kept, "url": self.copies["pdf"] or self.work.get("link") or ""}, "full text")
        if _length(text) <= self._known:
            return None
        return self._read(text, where="OpenAlex, out of its PDF", pdf=self.copies["pdf"])

    def _in_pdf(self) -> dict | None:
        address = self.copies["pdf"] or (f"{ARXIV}/pdf/{self.arxiv}" if self.arxiv else "")
        if not address:
            return None
        self.tried = self.web.read(address, of_pdf)
        text = as_text(self.tried, "full text")
        if _length(text) <= self._known or not is_it(text, self.work["title"]):
            return None
        return self._read(text, where=Worded("a PDF at {0}", _site(text["url"])), pdf=address)

    # no text

    def _without_text(self) -> dict:
        why = self._why()
        out = {**told_of(self.work), "pdf": self.copies["pdf"], "outcome": why}
        if note := self._note(why):
            out["note"] = note
        if why == "only-pdf":
            out["barred"] = self.tried["outcome"] or "pdf"
        if _length(self.text) > len(self.work["abstract"]):  # a page that holds little more than the abstract
            return {**out, **self.text, "part": "web page", "where": _site(self.text["url"]), "without": why}
        if not self.work["abstract"]:
            return out
        abstract = {"outcome": "read", "text": self.work["abstract"], "url": self._address_of_abstract()}
        return {**out, **as_text(abstract, "abstract"), "without": why}

    def _why(self) -> str:
        page, tried = self.page["outcome"], self.tried["outcome"]
        if self.kept["outcome"] == "allowance":
            return "allowance"
        if self.copies["access"] == "closed":
            return "closed"
        if self.copies["pdf"] or page == "pdf":
            return tried if tried in AGAIN else "only-pdf"
        if page not in ("", "read"):
            return page
        return "error" if self.work.get("unreached") else "no-copy"

    def _note(self, why: str) -> str:
        asked = self.tried if why in (self.tried["outcome"], "only-pdf") else self.page
        return asked.get("note") or (self.work.get("unreached") or "" if why == "error" else "")

    def _address_of_abstract(self) -> str:
        if pmid := self.work["ids"].get("pmid"):
            return f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/"
        return f"https://arxiv.org/abs/{self.arxiv}" if self.arxiv else self.work["link"]
