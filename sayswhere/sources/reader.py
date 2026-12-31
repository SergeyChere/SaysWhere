# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The sources of a manuscript, read ahead."""

from __future__ import annotations

import contextlib
import re
import threading
import time
from urllib.parse import urlsplit

from .. import manuscript
from ..catalogues import Works, sent
from ..net import RANK, Web, clean
from .cutting import as_text, is_it, of_pdf

AT_ONCE = 64  # sources in work at once; most of them wait for their turn at a service or a site
AGAIN = {"error", "site-busy"}  # what may go better at another try
TOMORROW = "allowance"  # and what may go better on another day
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
    "differs",
    "notices",
    "retracted",
    "link",
    "unreached",
    "openalex",
)
ARXIV = "https://arxiv.org"
# it signs the requests to the sites of papers: one may be the author's, who need not know who reads
HOMEPAGE = "https://github.com/SergeyChere/sayswhere"
# an address, also one that leaves out how it begins: "oeis.org/A000045"; small letters only, so that "J.Org.Chem." is
# none
ADDRESS = re.compile(
    r"[hH]ttps?://[^\s<>\"\u201c\u201d]+|(?<![\w@./-])(?:(?:www\.(?:[a-z\d-]+\.)+[a-z]{2,}"
    r"|(?:[a-z\d-]{2,}\.)+[a-z]{2,}(?=/[\w~]))(?:/[^\s<>\"\u201c\u201d]*)?|(?:[a-z\d-]{3,}\.)+(?:org|com|net|edu"
    r"|gov|int|io)(?![\w./]))"
)


class Reader:
    """Reads sources ahead. `keep(key, item)` is called with each one that was read, from its thread. What a service or
    a site did not answer is asked again after `patience` seconds, three times at most."""

    def __init__(
        self,
        contact: str,
        openalex_key: str = "",
        works: Works | None = None,
        web: Web | None = None,
        keep=None,
        patience: float = 120.0,
    ):
        self.works, self.web = works or Works(contact, openalex_key), web or Web(HOMEPAGE)
        self.keep = keep or (lambda key, item: None)
        self.items: dict[str, dict] = {}
        self.order: dict[str, float] = {}
        self.waiting: dict[str, dict] = {}  # the sources whose turn has not come
        self.late: dict[str, tuple] = {}  # those to be asked again, and what is known of them so far
        self.tries: dict[str, int] = {}
        self.patience, self.stopped = patience, False
        self.lock = threading.RLock()
        self.asked = self.workers = 0

    def want(self, key: str, source: dict, order: float) -> None:
        """A source is to be read; one that is known, or on its way, is left as it is."""
        with self.lock:
            self.order[key] = min(order, self.order.get(key, order))
            if key in self.items:
                return
            self.items[key], self.waiting[key] = {"state": "waiting"}, source
            self._one_more()

    def take(self, key: str, item: dict) -> None:
        """A source that was read before, or given by the person."""
        with self.lock:
            self.items[key] = item
            self.waiting.pop(key, None)

    def first(self, key: str) -> None:
        """The person has just asked for it: it goes before all the others."""
        with self.lock:
            self.asked += 1
            self.order[key] = -float(self.asked)
            if key in self.waiting:  # everybody is busy: one more for it
                self._one_more(AT_ONCE + self.asked)

    def stop(self) -> None:
        """Nothing more is begun."""
        with self.lock:
            self.stopped = True
            self.waiting.clear()

    def forget(self, key: str) -> None:
        with self.lock:
            for known in (self.items, self.waiting, self.tries):
                known.pop(key, None)

    def known(self, key: str) -> dict:
        with self.lock:
            return self.items.get(key, {"state": "none"})

    def _one_more(self, most: int = 0) -> None:
        if self.workers < (most or AT_ONCE):
            self.workers += 1
            threading.Thread(target=self._work, daemon=True, name="source").start()

    def _work(self) -> None:
        while True:
            with self.lock:
                if not self.waiting:
                    self.workers -= 1
                    return
                key = min(self.waiting, key=lambda k: self.order[k])
                source, mine = self.waiting.pop(key), self.items[key]
                if mine["state"] != "done":  # what is asked again stays as it is until then
                    mine = self.items[key] = {"state": "reading"}
            RANK.of = lambda key=key: self.order.get(key, 0.0)
            started = time.monotonic()

            def tell(so_far: dict, key=key) -> None:
                nonlocal mine
                with self.lock:
                    if self.items.get(key) is mine and mine["state"] != "done":
                        mine = self.items[key] = {**so_far, "state": "reading"}

            try:
                item = self.look(source, tell)
            except Exception as error:  # one source that breaks the reading of it is that source's trouble alone
                item = {"outcome": "error", "note": f"{type(error).__name__}: {error}"[:200]}
            item.update(state="done", seconds=round(time.monotonic() - started, 1))
            with self.lock:
                if self.items.get(key) is not mine:  # removed, or given by hand meanwhile
                    continue
                if mine.get("sentences") and not item.get("sentences"):
                    item = mine
                self.items[key] = item
                if {item["outcome"], item.get("without")} & AGAIN or item.get("unreached") or item.get("missed"):
                    self._later(key, source, item)
            # the disk is full, say: what was read is known until SaysWhere stops, and the others go on
            with contextlib.suppress(Exception):
                self.keep(key, item)

    def _later(self, key: str, source: dict, item: dict) -> None:
        self.tries[key] = self.tries.get(key, 0) + 1
        if self.tries[key] <= 3 and not self.stopped:
            self.late[key] = source, item
            if len(self.late) == 1:
                threading.Thread(target=self._once_more, daemon=True).start()

    def _once_more(self) -> None:
        time.sleep(self.patience)
        with self.lock:
            late, self.late = self.late, {}
            self.works.wake(spent=False)  # or a try that comes while a silent service is left alone would ask nobody
            for key, (source, item) in late.items():
                if self.items.get(key) is item and not self.stopped:  # neither removed nor given by hand meanwhile
                    self.waiting[key] = source
                    self._one_more()

    def identify(self, source: dict) -> tuple[dict, dict, str]:
        """What a source is, before its text is looked for: what is told of it, with an "outcome" where the way ends
        here; the work; and an address of its own that may be read."""
        ids, entry, titled = dict(source.get("ids") or {}), source["text"], bool(source.get("titled"))
        address = source.get("address") or next(iter(ADDRESS.findall(entry)), "").rstrip(".,;)")
        address = clean(address if "://" in address or not address else f"https://{address}") or ""
        reads = titled or manuscript.is_reference(ADDRESS.sub(" ", entry))
        # The words of an entry of the list go out unasked, and of what a reference manager wrote. Whatever else reads
        # like a
        # reference is the manuscript's own text: the title of an unpublished paper, an interview in a footnote. The
        # person
        # sees it word for word and says whether it may be looked up; to agree to an address is to agree to that alone.
        described = reads and bool(
            source.get("listed") or source.get("managed") or source.get("agreed") and not address
        )
        if not ids and not address and not described:
            return {"outcome": "unasked", "query": sent(entry)} if reads else {"outcome": "not-asked"}, {}, ""
        work = self.works.known(ids, entry, titled) if ids or described else {"ids": {}}
        told, known = told_of(work), work["ids"] or work.get("by")
        if not known and address:  # its owner, who may be the author, would see who reads
            return (
                {**told, "found": True, "link": address, **({} if source.get("agreed") else {"outcome": "address"})},
                work,
                address,
            )
        if not known:
            return (
                {
                    **told,
                    **(
                        {"outcome": "error", "note": work["unreached"]}
                        if work["unreached"]
                        else {"outcome": "not-found"}
                    ),
                },
                work,
                "",
            )
        return {**told, **({} if work["found"] else {"outcome": "not-found"})}, work, ""

    def look(self, source: dict, tell=lambda so_far: None) -> dict:
        """What a source is, and its text: the work ("found", "why", "other", "notices", "retracted", "title", "link"),
        then "outcome": "read" with "sentences", "part" and "url", or why there is no text."""
        item, work, address = self.identify(source)
        if "outcome" in item:
            return item
        if address:
            page = self.web.read(address, of_pdf)
            return {
                **item,
                "title": page.get("title", ""),
                **as_text(page, "full text" if "sentences" in page else "web page"),
            }
        about, entry = lambda: told_of(work), source["text"]
        tell(item)
        full = self.works.at_pmc(work, "" if work.get("by") else entry)
        tell(about())
        if full:
            return {**about(), **as_text({**full, "outcome": "read"}, "full text"), "where": full["where"]}
        arxiv, copies = work["ids"].get("arxiv"), {"access": "open", "pages": [], "pdf": ""}
        page = self.web.read(f"{ARXIV}/html/{arxiv}") if arxiv else {"outcome": ""}
        refused, tried = page["outcome"].startswith("refused"), {"outcome": ""}
        if page["outcome"] != "read":
            copies = self.works.open_copies(work)
        for one in copies["pages"]:
            if page["outcome"] == "read":
                break
            at_arxiv = re.search(r"arxiv\.org/abs/([\w./-]+)", one)
            page = self.web.read(f"{ARXIV}/html/{at_arxiv[1]}" if at_arxiv else one, of_pdf)
            if "sentences" in page and not is_it(page, work["title"]):  # a cover, say, or an annex
                page, tried = {"outcome": "pdf"}, page
            refused = refused or page["outcome"].startswith("refused")
        text = as_text(page, "full text")

        def length(item):
            return sum(len(one["text"]) for one in item.get("sentences", ()))

        size = length(text)
        if size >= WHOLE:
            return {**about(), **text, "where": urlsplit(text["url"]).netloc, "pdf": copies["pdf"]}
        # What a site does not let programs read is not taken by another door either, unless its licence is open.
        kept = (
            self.works.kept_text(copies["kept"])
            if copies.get("kept") and (copies["free"] or not refused)
            else {"outcome": ""}
        )
        out_of_pdf = as_text({**kept, "url": copies["pdf"] or work.get("link") or ""}, "full text")
        if length(out_of_pdf) > max(size, len(work["abstract"])):
            return {**about(), **out_of_pdf, "where": "OpenAlex, out of its PDF", "pdf": copies["pdf"]}
        if pdf := copies["pdf"] or arxiv and f"{ARXIV}/pdf/{arxiv}":
            tried = self.web.read(pdf, of_pdf)
            own = as_text(tried, "full text")
            if length(own) > max(size, len(work["abstract"])) and is_it(own, work["title"]):
                return {**about(), **own, "where": f"a PDF at {urlsplit(own['url']).netloc}", "pdf": pdf}
        if kept["outcome"] == "allowance":
            why = "allowance"
        elif copies["access"] == "closed":
            why = "closed"
        elif copies["pdf"] or page["outcome"] == "pdf":
            why = tried["outcome"] if tried["outcome"] in AGAIN else "only-pdf"
        elif page["outcome"] in ("", "read"):
            why = "error" if work.get("unreached") else "no-copy"
        else:
            why = page["outcome"]
        note = (tried if why in (tried["outcome"], "only-pdf") else page).get("note") or (
            why == "error" and work.get("unreached")
        )
        out = {
            **about(),
            "pdf": copies["pdf"],
            "outcome": why,
            **({"note": note} if note else {}),
            **({"barred": tried["outcome"] or "pdf"} if why == "only-pdf" else {}),
        }
        if size > len(work["abstract"]):  # a page of the paper, which holds little more than its abstract
            out.update(text, part="web page", where=urlsplit(text["url"]).netloc, without=why)
        elif work["abstract"]:
            pmid = work["ids"].get("pmid")
            url = (
                f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/"
                if pmid
                else f"https://arxiv.org/abs/{arxiv}"
                if arxiv
                else work["link"]
            )
            out.update(as_text({"outcome": "read", "text": work["abstract"], "url": url}, "abstract"), without=why)
        return out


def told_of(work: dict) -> dict:
    return {key: work[key] for key in ABOUT if work.get(key)}
