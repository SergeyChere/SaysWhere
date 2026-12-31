# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Pages, asked for politely: different sites side by side, one site one page at a time with a pause between its pages (10
seconds, or as long as its robots.txt asks for). Before a site's first page its robots.txt and its TDMRep file are read:
two small files that are there to be read first, so they and the first page follow one another without a pause, unless
robots.txt asks for one.

Whoever is needed soonest goes first: each thread has a rank (RANK), the place of its source in the manuscript, and a
source that the person has just asked for goes before all the others, at every site and every service.

Redirects are followed by hand, so that a page cannot lead to a private address or past a site's rules. Private, loopback
and link-local addresses are refused, and so is anything larger than 4 MB. Nothing is written to disk here."""

from __future__ import annotations

import hashlib
import ipaddress
import socket
import threading
import time
import urllib.error
import urllib.request
from collections import OrderedDict
from contextlib import contextmanager
from dataclasses import dataclass, field
from urllib.parse import urljoin, urlsplit, urlunsplit

from . import __version__
from .page import Page, decoded, parse_html, parse_text
from .policy import Rules, robots_from, tdm_from

TEXT_TYPES = ("text/html", "application/xhtml+xml", "text/plain")
HOPS = 5  # redirects followed from one address
REMEMBERED = 300  # pages kept in memory
PDF = b"%PDF-"
RANK = threading.local()  # .of: a function that says how soon this thread's answer is needed, the smallest first


def rank() -> float:
    return getattr(RANK, "of", lambda: 0.0)()


def agent(contact: str) -> str:
    return f"SaysWhere/{__version__} (+{contact}; follows robots.txt and TDMRep)"


class Gate:
    """So many requests at a time, a pause between them, and whoever is needed soonest goes first. A site gets one at a
    time, and its pause begins when it has answered."""

    def __init__(self, pause: float, at_once: int = 1):
        self.pause, self.at_once, self.next, self.busy = pause, at_once, float("-inf"), 0
        self.waiting: list = []
        self.turn = threading.Condition()

    @contextmanager
    def __call__(self):
        ticket = [getattr(RANK, "of", None) or (lambda: 0.0)]
        with self.turn:
            self.waiting.append(ticket)
            try:
                while True:
                    left = self.next - time.monotonic()
                    if self.busy < self.at_once and left <= 0 and min(self.waiting, key=lambda t: t[0]()) is ticket:
                        break
                    self.turn.wait(timeout=min(left, 0.25) if left > 0 else 0.25)
            finally:
                self.waiting.remove(ticket)
            self.busy += 1
            self.next = time.monotonic() + self.pause
            self.turn.notify_all()
        try:
            yield
        finally:
            with self.turn:
                self.busy -= 1
                if self.at_once == 1:
                    self.next = max(self.next, time.monotonic() + self.pause)
                self.turn.notify_all()

    def hold(self, seconds: float) -> None:
        """No request for so long: the other side has asked for it."""
        with self.turn:
            self.next = max(self.next, time.monotonic() + seconds)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None  # redirects are followed here, each address checked


@dataclass
class Answer:
    status: int | None
    headers: dict = field(default_factory=dict)
    body: bytes = b""
    error: str = ""
    too_big: bool = False
    location: str = ""


class _Site:
    def __init__(self, interval: float):
        self.gate, self.learning = Gate(interval), threading.Lock()
        self.rules: Rules | None = None
        self.pages = 0
        self.stopped = False  # it asked for no more requests


class Web:
    def __init__(
        self,
        contact: str,
        interval: float = 10.0,
        per_site: int = 60,
        max_bytes: int = 4_000_000,
        max_pdf: int = 40_000_000,
        timeout: float = 20.0,
        patience: float = 60.0,
        allow_private: bool = False,
        proxies: dict | None = None,
    ):
        self.contact, self.interval, self.per_site, self.max_bytes, self.max_pdf = (
            contact,
            interval,
            per_site,
            max_bytes,
            max_pdf,
        )
        self.timeout, self.allow_private = timeout, allow_private  # private addresses only for tests on this computer
        self.patience = patience  # a site whose robots.txt asks for longer pauses than this is not read
        handlers: list = [_NoRedirect()]
        if proxies is not None:  # None: the system's; {}: none
            handlers.append(urllib.request.ProxyHandler(proxies))
        self.opener = urllib.request.build_opener(*handlers)
        self.proxied = bool(urllib.request.getproxies() if proxies is None else proxies)
        self.sites: dict[str, _Site] = {}
        self.known: OrderedDict[str, dict] = OrderedDict()
        self.lock = threading.Lock()

    def read(self, address: str, pdf=None) -> dict:
        """A page: its last address, and "outcome": "read", with its title, text and fingerprint; otherwise why not. Of
        a file in PDF what the function `pdf` says of its bytes; without one the outcome is "pdf". A page read before in
        this session is not asked for again."""
        url = clean(address)
        for _ in range(HOPS + 1):
            if url is None:
                return {"url": address, "outcome": "no-address"}
            with self.lock:
                record = self.known.get(url)
            if record is None or pdf and record["outcome"] == "pdf" and "tried" not in record:
                record = {"url": url, **self._visit(url, pdf)}
                if record["outcome"] not in ("error", "site-busy"):
                    with self.lock:
                        self.known[url] = record
                        while len(self.known) > REMEMBERED:
                            self.known.popitem(last=False)
            if record["outcome"] != "redirected":
                return dict(record)
            url = record["location"]
        return {"url": address, "outcome": "error", "note": "too many redirects"}

    # ---- one site ------------------------------------------------------------------------------------------------

    def _visit(self, address: str, pdf=None) -> dict:
        parts, host = urlsplit(address), host_of(address)
        try:
            if not self._public(parts.hostname or ""):
                return {"outcome": "refused-private-address"}
        except OSError:
            return {"outcome": "error", "note": f"{host} was not found"}
        with self.lock:
            site = self.sites.setdefault(host, _Site(self.interval))
        with site.learning:
            if site.rules is None:
                self._learn_rules(host, site, parts.scheme)
            rules = site.rules
            if rules.robots is None:  # nothing may be fetched, and the next one who comes asks again
                site.rules = None
                return {"outcome": "error", "note": f"{host} did not answer for its rules (robots.txt)"}
        why = (
            "skipped-site-slow"
            if rules.crawl_delay > self.patience
            else "refused-robots"
            if not rules.allows(address)
            else "refused-tdm"
            if rules.tdm_reservation(parts.path or "/") == 1
            else ""
        )
        if why:
            return {"outcome": why, "note": rules.robots_note}
        with site.gate():
            if site.stopped:
                return {"outcome": "site-busy"}
            if site.pages >= self.per_site:
                return {"outcome": "skipped-site-limit"}
            site.pages += 1
            answer = self._get(address)
        if answer.error:
            return {"outcome": "error", "note": answer.error}
        if answer.status in (301, 302, 303, 307, 308) and answer.location:
            target = clean(urljoin(address, answer.location))
            return {"outcome": "redirected", "location": target} if target else {"outcome": "redirect-refused"}
        if answer.status in (429, 503):
            site.stopped = True
            return {"outcome": "site-busy"}
        if answer.status != 200:
            return {"outcome": "http-error", "note": f"the site answered {answer.status}"}
        kind = answer.headers.get("content-type", "").split(";")[0].strip().lower()
        why = (
            "pdf"
            if kind == "application/pdf" or answer.body[:5] == PDF
            else "not-text"
            if kind not in TEXT_TYPES
            else "too-big"
            if answer.too_big
            else ""
        )
        if why == "pdf" and pdf and answer.headers.get("tdm-reservation", "").strip() != "1":
            return {
                "outcome": "pdf",
                "tried": True,
                **(pdf(answer.body) if answer.body[:5] == PDF and not answer.too_big else {}),
            }
        if why:
            return {"outcome": why}
        page = self._parse(answer, kind)
        if answer.headers.get("tdm-reservation", "").strip() == "1" or page.tdm_reservation == 1:
            return {"outcome": "refused-tdm"}
        if len(page.text) < 200:
            return {"outcome": "too-little-text"}
        return {
            "outcome": "read",
            "title": page.title[:300],
            "text": page.text,
            "sha256": hashlib.sha256(page.text.encode("utf-8")).hexdigest(),
        }

    def _learn_rules(self, host: str, site: _Site, scheme: str) -> None:
        robots = self._get_following(f"{scheme}://{host}/robots.txt", accept="text/plain,*/*;q=0.1")
        parser, delay, note = robots_from(robots.status if not robots.error else None, robots.body)
        if 0 < delay <= self.patience:  # a site that asks for a pause gets it from its first answer on
            time.sleep(delay)
            site.gate.pause = max(self.interval, delay)
            site.gate.hold(delay)
        tdm = self._get_following(f"{scheme}://{host}/.well-known/tdmrep.json", accept="application/json,*/*;q=0.1")
        site.rules = Rules(parser, delay, tdm_from(tdm.status, tdm.body), note)

    # ---- one request -----------------------------------------------------------------------------------------------

    def _public(self, host: str) -> bool:
        """Every address the host name resolves to is a public one. Behind a proxy, which looks the names up itself, one
        that does not resolve here is left to it."""
        if self.allow_private:
            return True
        try:
            addresses = {info[4][0] for info in socket.getaddrinfo(host, None)}
        except OSError:
            if self.proxied:
                return True
            raise
        return bool(addresses) and all(ipaddress.ip_address(a.split("%")[0]).is_global for a in addresses)

    def _get(self, url: str, accept: str = "text/html,application/xhtml+xml,text/plain;q=0.9,*/*;q=0.1") -> Answer:
        request = urllib.request.Request(
            url, headers={"User-Agent": agent(self.contact), "Accept": accept, "Accept-Language": "en"}
        )
        try:
            with self.opener.open(request, timeout=self.timeout) as response:
                body = response.read(len(PDF))
                most = self.max_pdf if body == PDF else self.max_bytes
                body += response.read(most + 1 - len(body))
                return Answer(
                    response.status,
                    {k.lower(): v for k, v in response.headers.items()},
                    body[:most],
                    too_big=len(body) > most,
                )
        except urllib.error.HTTPError as error:
            headers = {k.lower(): v for k, v in (error.headers or {}).items()}
            return Answer(error.code, headers, b"", location=headers.get("location", ""))
        except (urllib.error.URLError, OSError, ValueError) as error:
            return Answer(None, error=str(getattr(error, "reason", error))[:200])

    def _get_following(self, url: str, accept: str) -> Answer:
        """GET that follows redirects, each to a public address: for robots.txt, as RFC 9309 asks, and for TDMRep."""
        for _ in range(HOPS + 1):
            try:
                if not self._public(urlsplit(url).hostname or ""):
                    return Answer(None, error="redirected to a private address")
            except OSError as error:
                return Answer(None, error=str(error))
            answer = self._get(url, accept)
            if answer.status not in (301, 302, 303, 307, 308) or not answer.location:
                return answer
            url = urljoin(url, answer.location)
        return Answer(None, error="too many redirects")

    @staticmethod
    def _parse(answer: Answer, kind: str) -> Page:
        named = (part.strip().partition("=") for part in answer.headers.get("content-type", "").split(";")[1:])
        text = decoded(
            answer.body, next((value.strip("\"' ") for key, _, value in named if key.lower() == "charset"), "")
        )
        return parse_text(text) if kind == "text/plain" else parse_html(text)


def host_of(url: str) -> str:
    return urlsplit(url).netloc.lower()


def clean(url: str) -> str | None:
    """The address without its fragment, if it is an http or https one."""
    try:
        parts = urlsplit(url.strip())
        if parts.scheme not in ("http", "https") or not parts.hostname:
            return None
    except ValueError:
        return None
    return urlunsplit((parts.scheme, parts.netloc.lower(), parts.path or "/", parts.query, ""))
