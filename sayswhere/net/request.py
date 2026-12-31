# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 SergeyChere
"""One request to a site."""

from __future__ import annotations

import ipaddress
import socket
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from urllib.parse import urljoin, urlsplit

from .. import __version__
from ..text import Worded

HOPS = 5  # redirects followed from one address
REDIRECTS = (301, 302, 303, 307, 308)
PDF = b"%PDF-"
PAGE = "text/html,application/xhtml+xml,text/plain;q=0.9,*/*;q=0.1"  # what is asked for


def agent(contact: str) -> str:
    return f"SaysWhere/{__version__} (+{contact}; follows robots.txt and TDMRep)"


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None  # redirects are followed here, each address checked


@dataclass(frozen=True)
class Limits:
    interval: float = 10.0  # seconds between two pages of one site
    per_site: int = 60  # pages of one site in a session
    max_bytes: int = 4_000_000
    max_pdf: int = 40_000_000  # bytes
    timeout: float = 20.0  # seconds
    patience: float = 60.0  # seconds: a site that asks for longer pauses than this is not read


@dataclass
class Answer:
    """`status` is None, and `error` says why, where none came."""

    status: int | None
    headers: dict = field(default_factory=dict)
    body: bytes = b""
    error: str = ""
    too_big: bool = False

    @property
    def location(self) -> str:
        """Where a redirect leads."""
        return self.headers.get("location", "") if self.status in REDIRECTS else ""

    @property
    def is_reserved(self) -> bool:
        """Whether the publisher reserves text and data mining (TDMRep)."""
        return self.headers.get("tdm-reservation", "").strip() == "1"

    @property
    def kind(self) -> str:
        """ "text/html"."""
        return self.headers.get("content-type", "").split(";")[0].strip().lower()

    @property
    def charset(self) -> str:
        named = (part.strip().partition("=") for part in self.headers.get("content-type", "").split(";")[1:])
        return next((value.strip("\"' ") for key, _, value in named if key.lower() == "charset"), "")


class Client:
    """Asks for addresses that everybody may see; `allow_private`: also for those of this computer, for the tests."""

    def __init__(self, contact: str, limits: Limits, allow_private: bool, proxies: dict | None):
        """`proxies`: None for the system's, {} for none."""
        self.contact, self.limits, self.allow_private = contact, limits, allow_private
        own = [] if proxies is None else [urllib.request.ProxyHandler(proxies)]
        self.opener = urllib.request.build_opener(_NoRedirect(), *own)
        self.is_proxied = bool(urllib.request.getproxies() if proxies is None else proxies)

    def is_public(self, host: str) -> bool:
        """Every address the host name resolves to is a public one. Behind a proxy, which looks the names up itself, one
        that does not resolve here is left to it."""
        if self.allow_private:
            return True
        try:
            addresses = {info[4][0] for info in socket.getaddrinfo(host, None)}
        except OSError:
            if self.is_proxied:
                return True
            raise
        return bool(addresses) and all(ipaddress.ip_address(one.split("%")[0]).is_global for one in addresses)

    def get(self, url: str, accept: str = PAGE) -> Answer:
        headers = {"User-Agent": agent(self.contact), "Accept": accept, "Accept-Language": "en"}
        request = urllib.request.Request(url, headers=headers)
        try:
            with self.opener.open(request, timeout=self.limits.timeout) as response:
                body = response.read(len(PDF))
                most = self.limits.max_pdf if body == PDF else self.limits.max_bytes
                body += response.read(most + 1 - len(body))
                return Answer(response.status, _small(response.headers), body[:most], too_big=len(body) > most)
        except urllib.error.HTTPError as error:
            return Answer(error.code, _small(error.headers or {}))
        except (urllib.error.URLError, OSError, ValueError) as error:
            return Answer(None, error=str(getattr(error, "reason", error))[:200])

    def get_following(self, url: str, accept: str) -> Answer:
        """Follows redirects, each to a public address: for robots.txt, as RFC 9309 asks, and for TDMRep."""
        for _ in range(HOPS + 1):
            try:
                if not self.is_public(urlsplit(url).hostname or ""):
                    return Answer(None, error=Worded("redirected to a private address"))
            except OSError as error:
                return Answer(None, error=str(error))
            answer = self.get(url, accept)
            if not answer.location:
                return answer
            url = urljoin(url, answer.location)
        return Answer(None, error=Worded("too many redirects"))


def _small(headers) -> dict[str, str]:
    return {name.lower(): value for name, value in headers.items()}
