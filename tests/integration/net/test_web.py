# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Pages of small web sites on this computer: what a site forbids is not asked for, and the pauses are kept."""

import threading
import time
import unittest

from sayswhere.net.gate import RANK, Gate
from tests.support.sites import CONTACT, HTML, Site, html, near_web

RULES = ("/robots.txt", "/.well-known/tdmrep.json")


class WebTests(unittest.TestCase):
    def site(self, routes: dict, robots: bytes = b"User-agent: *\nAllow: /\n") -> Site:
        site = Site({"/robots.txt": (200, {}, robots), **routes})
        self.addCleanup(site.close)
        return site

    def test_what_is_read_and_what_is_refused(self):
        b = self.site(
            {
                "/public": (200, HTML, html("Public")),
                "/private/x": (200, HTML, html("Private")),
                "/reserved/y": (200, HTML, html("Reserved")),
                "/.well-known/tdmrep.json": (
                    200,
                    {"Content-Type": "application/json"},
                    b'[{"location": "/reserved/*", "tdm-reservation": 1}]',
                ),
            },
            b"User-agent: *\nDisallow: /private\n",
        )
        a = self.site(
            {
                "/open": (200, HTML, html("Open")),
                "/noai": (200, HTML, html("No AI", '<meta name="robots" content="noai">')),
                "/tdm-header": (200, {**HTML, "tdm-reservation": "1"}, html("Header")),
                "/tdm-meta": (200, HTML, html("Meta", '<meta name="tdm-reservation" content="1">')),
                "/pdf": (200, {"Content-Type": "application/pdf"}, b"%PDF-1.7"),
                "/big": (200, HTML, b"<p>" + b"x" * 4_100_000 + b"</p>"),
                "/short": (200, HTML, b"<p>Short.</p>"),
                "/redirect": (301, {"Location": "/open"}, b""),
                "/away": (302, {"Location": b.base + "/public"}, b""),
                "/loop": (302, {"Location": "/loop"}, b""),
            }
        )
        c = self.site(
            {"/any": (200, HTML, html("Any"))}, b"User-agent: GPTBot\nDisallow: /\n\nUser-agent: *\nAllow: /\n"
        )
        d = Site({"/robots.txt": (500, {}, b"down"), "/x": (200, HTML, html("X"))})
        e = Site({"/one": (429, {}, b""), "/two": (200, HTML, html("Two"))})
        self.addCleanup(d.close)
        self.addCleanup(e.close)
        web = near_web(interval=0.0)
        for address, outcome in (
            (a.base + "/open", "read"),
            (a.base + "/noai", "read"),
            (a.base + "/tdm-header", "refused-tdm"),
            (a.base + "/tdm-meta", "refused-tdm"),
            (a.base + "/pdf", "pdf"),
            (a.base + "/big", "too-big"),
            (a.base + "/short", "too-little-text"),
            (a.base + "/missing", "http-error"),
            (a.base + "/redirect", "read"),
            (a.base + "/away", "read"),
            (a.base + "/loop", "error"),
            (b.base + "/private/x", "refused-robots"),
            (b.base + "/reserved/y", "refused-tdm"),
            (c.base + "/any", "read"),
            (d.base + "/x", "error"),
            (e.base + "/one", "site-busy"),
            (e.base + "/two", "site-busy"),
            ("mailto:a@b.c", "no-address"),
        ):
            self.assertEqual(web.read(address)["outcome"], outcome, address)
        self.assertEqual(web.read(a.base + "/away#ref")["url"], b.base + "/public")
        self.assertEqual((a.paths().count("/open"), b.paths().count("/public")), (1, 1))  # read once in a session
        # what is forbidden is not asked for
        for site, path in ((b, "/private/x"), (b, "/reserved/y"), (d, "/x"), (e, "/two")):
            self.assertNotIn(path, site.paths())
        self.assertTrue(all("SaysWhere/" in h[2] and CONTACT in h[2] for h in a.hits))
        self.assertEqual(near_web(allow_private=False).read(a.base + "/open")["outcome"], "refused-private-address")
        few = near_web(per_site=1, interval=0.0)
        self.assertEqual([few.read(a.base + p)["outcome"] for p in ("/open", "/short")], ["read", "skipped-site-limit"])
        self.assertEqual(near_web(allow_private=False).read("http://no-such-host.invalid/x")["outcome"], "error")

    def test_the_pauses(self):
        """No pause before a site's rules and its first page; between its pages the pause, whoever asks; another site
        does not wait for it; and the source that is needed soonest goes first."""
        a, b = (
            self.site({f"/{n}": (200, HTML, html(str(n))) for n in range(5)}),
            self.site({"/x": (200, HTML, html("X"))}),
        )
        web, done = near_web(interval=0.3), {}
        web.read(a.base + "/0")
        self.assertLess(a.hits[2][1] - a.hits[0][1], 0.25)

        def ask(name: str, address: str, rank: float) -> None:
            RANK.of = lambda: rank
            started = time.monotonic()
            web.read(address)
            done[name] = time.monotonic() - started

        threads = [
            threading.Thread(target=ask, args=(str(n), a.base + f"/{n}", rank))
            for n, rank in ((1, 3), (2, 2), (3, 1), (4, -1))
        ]
        threads.append(threading.Thread(target=ask, args=("x", b.base + "/x", 9)))
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(30)
        pages = [(path, at) for path, at, _ in a.hits if path not in RULES]
        self.assertEqual([path for path, _ in pages], ["/0", "/4", "/3", "/2", "/1"])
        self.assertTrue(all(t2 - t1 >= 0.28 for (_, t1), (_, t2) in zip(pages, pages[1:])), pages)
        self.assertLess(done["x"], 0.28)

    def test_the_pause_a_site_asks_for(self):
        slow = self.site(
            {"/x": (200, HTML, html("X")), "/y": (200, HTML, html("Y"))}, b"User-agent: *\nCrawl-delay: 1\n"
        )
        slower = self.site({"/x": (200, HTML, html("X"))}, b"User-agent: *\nCrawl-delay: 90\n")
        web = near_web(interval=0.0)
        self.assertEqual(
            [web.read(slow.base + "/x")["outcome"], web.read(slower.base + "/x")["outcome"]],
            ["read", "skipped-site-slow"],
        )
        times = [h[1] for h in slow.hits]
        self.assertTrue(len(times) == 3 and all(t2 - t1 >= 0.95 for t1, t2 in zip(times, times[1:])), times)
        self.assertNotIn("/x", slower.paths())  # nobody waits that long

    def test_a_slow_site_rests_after_its_answer(self):
        gate, times = Gate(0.1), []
        for _ in range(3):
            with gate():
                times.append(time.monotonic())
                time.sleep(0.15)
        self.assertTrue(all(b - a >= 0.24 for a, b in zip(times, times[1:])), times)


if __name__ == "__main__":
    unittest.main()
