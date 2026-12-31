# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""What stands ready before a test of several parts together: the stand-ins of the services, a site, a reader, a
review."""

import json
import os
import socket
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from unittest import mock

from sayswhere.references.reading.numbers import identifiers
from sayswhere.review.home import Home
from sayswhere.sources.reader import Reader
from sayswhere.window.server import make_server
from tests.support.files import column, make_pdf
from tests.support.sites import CONTACT, FILLER, HTML, Site, html, near_web
from tests.support.stand_ins import Services

LONG = "".join(
    f"<p>In town number {n} the nurses of the trial wrote down what every family ate and how far it walked.</p>"
    for n in range(120)
)
TEXT = """Aspirin after a stroke

Many adults take aspirin every day. Aspirin lowers the risk of stroke [1]. It was withdrawn later [2, 3].
Barley grows in acid soils [3]. A closed study says that walking helps [4]. Nobody has read the last book [5, 9].
The trial ran in Lyon [1]. A made-up number means nothing [6]. People who walk live longer.

References

1. Peto R. Aspirin and stroke: a trial. J Neurol 2018;5:1-9. doi:10.1000/good
2. Roe A. A study that was withdrawn. J Neurol 2015;5:1-9. doi:10.1000/retracted
3. Virtanen O. Soil acidity and the growth of barley in northern Finland. Agronomy 1999;3:44-50.
4. Poe B. A study behind a paywall. J Neurol 2018;7:33. doi:10.1000/closed
5. Nobody N. A book that no one registered anywhere at all. Helsinki; 1950.
6. Fabricated A. Low-dose aspirin equals high dose. Lancet 2021. doi:10.9999/no-such-2021
"""


def manuscript() -> bytes:
    """The same as a PDF, a paragraph and an entry on lines of their own."""
    body, listed = TEXT.split("References")
    return make_pdf(
        [
            column(body.split("\n"), 40, 740, 10, 14),
            column(["References", "", *[line for line in listed.split("\n") if line]], 40, 740, 9, 13),
        ]
    )


def until(true, seconds: float = 10.0) -> None:
    end = time.monotonic() + seconds
    while not true():
        assert time.monotonic() < end, "it took too long"
        time.sleep(0.01)


class WorksCase(unittest.TestCase):
    def setUp(self):
        self.services = Services()
        self.addCleanup(self.services.close)
        self.works = self.services.works()

    def resolved(self, entry: str, titled: bool = False) -> dict:
        return self.works.resolve(identifiers(entry), entry, titled)


class ReaderCase(unittest.TestCase):
    def setUp(self):
        self.site = Site(
            {
                "/robots.txt": (200, {}, b"User-agent: *\nAllow: /\n"),
                "/open": (
                    200,
                    HTML,
                    html(
                        "A copy",
                        body="<p>In the repository copy, aspirin lowered the risk of stroke in older adults.</p>"
                        + LONG,
                    ),
                ),
                "/short": (
                    200,
                    HTML,
                    html("A landing page", body="<p>Aspirin and stroke, the abstract of a paper.</p>" + FILLER),
                ),
                "/news": (
                    200,
                    HTML,
                    html(
                        "News of the day",
                        body="<p>Doctors say that aspirin does not lower the risk of stroke in the young.</p>" + FILLER,
                    ),
                ),
            }
        )
        self.services = Services(self.site.base + "/open")
        self.addCleanup(self.site.close)
        self.addCleanup(self.services.close)
        self.kept = {}
        self.reader = Reader(CONTACT, works=self.services.works(), web=near_web(), keep=self.kept.__setitem__)

    def look(self, entry: str, **more) -> dict:
        return self.reader.look({"text": entry, "ids": identifiers(entry), "listed": True, **more})


class ReviewCase(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix="sayswhere-test-", ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        kept = mock.patch.dict(os.environ, {"SAYSWHERE_HOME": folder.name})
        kept.start()
        self.addCleanup(kept.stop)
        self.site = Site(
            {
                "/robots.txt": (200, {}, b"User-agent: *\nAllow: /\n"),
                "/news": (
                    200,
                    HTML,
                    html(
                        "News",
                        body="<p>People who walk every day live longer.</p>"
                        + "<p>The town has a river and a bridge.</p>" * 12,
                    ),
                ),
            }
        )
        self.services = Services()
        self.addCleanup(self.site.close)
        self.addCleanup(self.services.close)
        self.home = self.begun()
        self.home.set("tests@example.org", "")

    def begun(self) -> Home:
        return Home(self.services.works(), near_web(interval=0.0))

    def read(self, document, seconds: float = 10.0) -> None:
        """Waits until every source is read, and until the reader's threads have ended: they write down what they have
        read after they have shown it."""
        for _ in range(int(seconds / 0.02)):
            if all(
                document.library.item(key)["state"] in ("done", "none") for key in document.library.sources
            ) and not (document.owner.reader and document.owner.reader.workers):
                return
            time.sleep(0.02)
        self.fail({key: document.library.item(key) for key in document.library.sources})

    def check(self, document, words: str, n: int = 0) -> tuple[int, dict]:
        """The n-th check of the phrase that holds these words."""
        i = next(i for i, claim in enumerate(document.paper.claims) if words in claim)
        return i, document.checks.of(i)[n] if document.checks.of(i) else {}

    def answer(self, document, words: str, answer: str, n: int = 0, **more) -> dict:
        i, one = self.check(document, words, n)
        return document.answer(
            {
                "phrase": i,
                "source": one["source"],
                "answer": answer,
                "spent": 5,
                "worked": 20,
                "sha256": document.library.item(one["source"]).get("sha256", ""),
                **more,
            }
        )


class WindowCase(ReviewCase):
    def setUp(self):
        super().setUp()
        self.server = make_server(self.home)
        threading.Thread(target=self.server.serve_forever, args=(0.02,), daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.base = f"http://127.0.0.1:{self.server.server_address[1]}"
        self.cookie = f"{self.server.cookie}={self.server.key}"

    def ask(self, path: str, body=None, name: str = "", **headers) -> tuple[int, bytes, dict]:
        headers = {"Cookie": self.cookie, **headers}
        if name:
            headers = {"Content-Type": "application/octet-stream", "X-Name": name, **headers}
        elif body is not None:
            body, headers = json.dumps(body).encode(), {"Content-Type": "application/json", **headers}
        request = urllib.request.Request(self.base + path, data=body, headers=headers)
        try:
            with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(request, timeout=20) as answer:
                return answer.status, answer.read(), dict(answer.headers)
        except urllib.error.HTTPError as error:
            return error.code, error.read(), dict(error.headers)

    def door(self, path: str = "/", cookie: str = "") -> tuple[int, str]:
        """What a browser gets that opens the window: the status, and the cookie with the key, or none."""
        with socket.create_connection(self.server.server_address) as line:
            line.sendall(
                f"GET {path} HTTP/1.0\r\nHost: 127.0.0.1:{self.server.server_address[1]}\r\nCookie: {cookie}\r\n\r\n".encode()
            )
            head = b"".join(iter(lambda: line.recv(65536), b"")).split(b"\r\n\r\n")[0].decode()
        return int(head.split()[1]), dict(one.split(": ", 1) for one in head.split("\r\n")[1:]).get(
            "Set-Cookie", ""
        ).removesuffix("; Path=/; Max-Age=2592000; HttpOnly; SameSite=Strict")
