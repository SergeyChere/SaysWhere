# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 SergeyChere
"""Pages of the web, asked for politely."""

from __future__ import annotations

import threading
from collections import OrderedDict
from collections.abc import Callable
from urllib.parse import urljoin, urlsplit

from ..files import decoded, parse_html, parse_text
from ..text import Worded, digest
from .addresses import clean, host_of
from .request import HOPS, PDF, Answer, Client, Limits
from .site import Site

TEXT_TYPES = ("text/html", "application/xhtml+xml", "text/plain")
REMEMBERED = 300  # pages kept in memory
SHORTEST = 200  # characters: a page with less text holds nothing to read
LONGEST_TITLE = 300
AGAIN = frozenset({"error", "site-busy"})  # outcomes that may be others at another try
ReadPdf = Callable[[bytes], dict]


class Web:
    def __init__(
        self,
        contact: str,
        limits: Limits | None = None,
        allow_private: bool = False,
        proxies: dict | None = None,
    ):
        """`contact` signs the requests; private addresses are only for tests on this computer."""
        self.limits = limits or Limits()
        self.client = Client(contact, self.limits, allow_private, proxies)
        self.sites: dict[str, Site] = {}
        self.known: OrderedDict[str, dict] = OrderedDict()
        self.lock = threading.Lock()

    def read(self, address: str, pdf: ReadPdf | None = None) -> dict:
        """A page: its last address, and "outcome": "read", with its title, text and fingerprint; otherwise why not. Of
        a file in PDF what the function `pdf` says of its bytes; without one the outcome is "pdf". A page read before in
        this session is not asked for again."""
        url = clean(address)
        for _ in range(HOPS + 1):
            if url is None:
                return {"url": address, "outcome": "no-address"}
            record = self._known(url, bool(pdf)) or self._remembered({"url": url, **self._visit(url, pdf)})
            if record["outcome"] != "redirected":
                return dict(record)
            url = record["location"]
        return {"url": address, "outcome": "error", "note": Worded("too many redirects")}

    def _known(self, url: str, reads_pdf: bool) -> dict | None:
        """What was read before; a file in PDF that was only seen is asked for again by one who can read it."""
        with self.lock:
            record = self.known.get(url)
        return None if record and reads_pdf and record["outcome"] == "pdf" and "tried" not in record else record

    def _remembered(self, record: dict) -> dict:
        if record["outcome"] not in AGAIN:
            with self.lock:
                self.known[record["url"]] = record
                while len(self.known) > REMEMBERED:
                    self.known.popitem(last=False)
        return record

    def _visit(self, address: str, pdf: ReadPdf | None) -> dict:
        parts, host = urlsplit(address), host_of(address)
        try:
            if not self.client.is_public(parts.hostname or ""):
                return {"outcome": "refused-private-address"}
        except OSError:
            return {"outcome": "error", "note": Worded("{0} was not found", host)}
        with self.lock:
            site = self.sites.setdefault(host, Site(self.client, parts.scheme, host))
        refused = self._refused(site, address)
        if refused:
            return refused
        answer = self._ask(site, address)
        return answer if isinstance(answer, dict) else _outcome(address, answer, pdf)

    def _refused(self, site: Site, address: str) -> dict | None:
        """Why the rules of a site let nobody read a page; None if they do."""
        rules = site.rules()
        if rules.robots is None:
            return {"outcome": "error", "note": Worded("{0} did not answer for its rules (robots.txt)", site.host)}
        if rules.crawl_delay > self.limits.patience:
            return {"outcome": "skipped-site-slow", "note": rules.robots_note}
        if not rules.allows(address):
            return {"outcome": "refused-robots", "note": rules.robots_note}
        if rules.tdm_reservation(urlsplit(address).path or "/") == 1:
            return {"outcome": "refused-tdm", "note": rules.robots_note}
        return None

    def _ask(self, site: Site, address: str) -> Answer | dict:
        """The answer of a site, or why it was not asked."""
        with site.gate():
            if site.stopped:
                return {"outcome": "site-busy"}
            if site.pages >= self.limits.per_site:
                return {"outcome": "skipped-site-limit"}
            site.pages += 1
            answer = self.client.get(address)
        if answer.status in (429, 503):
            site.stopped = True
            return {"outcome": "site-busy"}
        return answer


def _outcome(address: str, answer: Answer, pdf: ReadPdf | None) -> dict:
    """What an answer holds."""
    if answer.error:
        return {"outcome": "error", "note": answer.error}
    if answer.location:
        target = clean(urljoin(address, answer.location))
        return {"outcome": "redirected", "location": target} if target else {"outcome": "redirect-refused"}
    if answer.status != 200:
        return {"outcome": "http-error", "note": Worded("the site answered {0}", answer.status)}
    if answer.kind == "application/pdf" or answer.body.startswith(PDF):
        return _of_pdf(answer, pdf)
    if answer.kind not in TEXT_TYPES:
        return {"outcome": "not-text"}
    return {"outcome": "too-big"} if answer.too_big else _of_page(answer)


def _of_pdf(answer: Answer, pdf: ReadPdf | None) -> dict:
    if not pdf or answer.is_reserved:
        return {"outcome": "pdf"}
    read = pdf(answer.body) if answer.body.startswith(PDF) and not answer.too_big else {}
    return {"outcome": "pdf", "tried": True, **read}


def _of_page(answer: Answer) -> dict:
    text = decoded(answer.body, answer.charset)
    page = parse_text(text) if answer.kind == "text/plain" else parse_html(text)
    if answer.is_reserved or page.tdm_reservation == 1:
        return {"outcome": "refused-tdm"}
    if len(page.text) < SHORTEST:
        return {"outcome": "too-little-text"}
    return {
        "outcome": "read",
        "title": page.title[:LONGEST_TITLE],
        "text": page.text,
        "sha256": digest(page.text),
    }
