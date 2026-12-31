# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Small web sites on this computer."""

from __future__ import annotations

import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlsplit

from sayswhere.net.fetch import Web
from sayswhere.net.request import Limits
from sayswhere.sources import finder
from sayswhere.window.server import Server

CONTACT = "tests@example.org"
finder.ARXIV = "http://127.0.0.1:9"  # nothing listens there: no test reads at arXiv itself
HTML = {"Content-Type": "text/html; charset=utf-8"}
FILLER = "<p>" + "The Sun is the star at the centre of the Solar System. " * 12 + "</p>"


def html(title: str, head: str = "", body: str = FILLER) -> bytes:
    return (
        f"<!DOCTYPE html><html><head><title>{title}</title>{head}</head><body><nav>Menu Home About</nav>{body}"
        f"<script>var hidden = 1;</script><footer>Footer</footer></body></html>"
    ).encode()


class Site:
    """A web site on 127.0.0.1: routes map a path to (status, headers, body); `answer(path, query)` comes before
    them."""

    def __init__(self, routes: dict, answer=None):
        self.routes, self.hits = routes, []
        site = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                site.hits.append((self.path, time.monotonic(), self.headers.get("User-Agent", "")))
                parts = urlsplit(self.path)
                status, headers, body = (
                    answer(unquote(parts.path), {k: v[0] for k, v in parse_qs(parts.query).items()}) if answer else None
                ) or site.routes.get(self.path, (404, {}, b"not here"))
                self.send_response(status)
                for key, value in headers.items():
                    self.send_header(key, value.replace("BASE", site.base))
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        self.server = type("Near", (ThreadingHTTPServer,), {"server_bind": Server.server_bind})(
            ("127.0.0.1", 0), Handler
        )
        self.base = f"http://127.0.0.1:{self.server.server_address[1]}"
        threading.Thread(target=self.server.serve_forever, args=(0.02,), daemon=True).start()

    def paths(self) -> list[str]:
        return [h[0] for h in self.hits]

    def close(self) -> None:
        self.server.shutdown()
        self.server.server_close()


def near_web(allow_private: bool = True, **limits) -> Web:
    """The program's own fetcher, allowed to ask this computer, with short pauses."""
    return Web(CONTACT, Limits(**{"interval": 0.2, **limits}), allow_private, proxies={})
