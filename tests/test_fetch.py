# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Pages, against small web sites on this computer: what a site forbids is not asked for, the pauses are kept, different
sites are read side by side, whoever is needed soonest goes first; and what a page says of itself. A few seconds."""

import threading
import time
import unittest

from waldoc.fetch import RANK, Gate
from waldoc.page import parse_html
from waldoc.policy import Rules, _location_matches, robots_from, tdm_from
from waldoc.sentences import GAP, REF
from tests.sites import CONTACT, FILLER, HTML, Site, html, near_web

RULES = ("/robots.txt", "/.well-known/tdmrep.json")


class PageTests(unittest.TestCase):
    def test_the_text_of_a_page(self):
        page = parse_html(html("A page", body=FILLER + "<table><tr><td>one</td><td>two</td></tr></table><svg><title>an icon</title></svg>").decode())
        self.assertEqual(page.title, "A page")
        self.assertIn(f"one{GAP} two", page.text)
        self.assertIn("centre of the Solar System", page.text)
        for boilerplate in ("Menu", "hidden", "Footer"):
            self.assertNotIn(boilerplate, page.text)
        unclosed = "<html><head><title>T</title><body><p>" + "words " * 50 + "</p>"
        self.assertIn("words", parse_html(unclosed).text)

    def test_a_gap_where_something_was_left_out(self):
        """The number of a reference and a formula go, a gap stands there; a power and a word raised stay."""
        text = parse_html("<p>It lowers the risk.<sup><a href='#r'>1,2</a></sup> The dose of 10<sup>9</sup> cells <button>copy</button> was given where "
                          "<math><mi>x</mi></math>, the size, grew. The 19<sup>th</sup> one [12] too.</p><p>Second <b>one</b>.</p>").text
        self.assertEqual(text, f"It lowers the risk.{REF} The dose of 10{GAP}^9{GAP} cells{GAP} was given where{GAP} \u2026{GAP}, the size, grew. "
                               "The 19th one [12] too.\n\nSecond one.")

    def test_robots_and_tdm_rules(self):
        self.assertIsNone(robots_from(None, b"")[0])  # unreachable: nothing
        self.assertIsNone(robots_from(503, b"")[0])
        self.assertFalse(Rules(robots_from(403, b"")[0]).allows("http://x/a"))
        self.assertTrue(Rules(robots_from(404, b"")[0]).allows("http://x/a"))
        rules = Rules(robots_from(200, b"User-agent: GPTBot\nDisallow: /\n\nUser-agent: *\nDisallow: /private\n")[0])
        self.assertTrue(rules.allows("http://x/a") and rules.ai_opt_out("http://x/a"))
        self.assertFalse(rules.allows("http://x/private/b"))
        self.assertFalse(Rules(robots_from(200, b"User-agent: waldoc\nDisallow: /\n")[0]).allows("http://x/a"))
        tdm = tdm_from(200, b'[{"location": "/books/*", "tdm-reservation": 1}, {"location": "/books/free$", "tdm-reservation": 0}, {"location": 5}]')
        rules = Rules(robots_from(404, b"")[0], tdm=tdm)
        self.assertEqual([rules.tdm_reservation(p) for p in ("/books/a", "/books/free", "/news")], [1, 0, None])
        self.assertTrue(_location_matches("/a*c", "/abc/d") and not _location_matches("/a*c$", "/abc/d"))
        self.assertEqual(tdm_from(404, b"[]"), [])


class WebTests(unittest.TestCase):
    def site(self, routes: dict, robots: bytes = b"User-agent: *\nAllow: /\n") -> Site:
        site = Site({"/robots.txt": (200, {}, robots), **routes})
        self.addCleanup(site.close)
        return site

    def test_what_is_read_and_what_is_refused(self):
        b = self.site({"/public": (200, HTML, html("Public")), "/private/x": (200, HTML, html("Private")), "/reserved/y": (200, HTML, html("Reserved")),
                       "/.well-known/tdmrep.json": (200, {"Content-Type": "application/json"}, b'[{"location": "/reserved/*", "tdm-reservation": 1}]')},
                      b"User-agent: *\nDisallow: /private\n")
        a = self.site({"/open": (200, HTML, html("Open")), "/noai": (200, HTML, html("No AI", '<meta name="robots" content="noai">')),
                       "/tdm-header": (200, {**HTML, "tdm-reservation": "1"}, html("Header")), "/tdm-meta": (200, HTML, html("Meta", '<meta name="tdm-reservation" content="1">')),
                       "/pdf": (200, {"Content-Type": "application/pdf"}, b"%PDF-1.7"), "/big": (200, HTML, b"<p>" + b"x" * 4_100_000 + b"</p>"), "/short": (200, HTML, b"<p>Short.</p>"),
                       "/redirect": (301, {"Location": "/open"}, b""), "/away": (302, {"Location": b.base + "/public"}, b""), "/loop": (302, {"Location": "/loop"}, b"")})
        c = self.site({"/any": (200, HTML, html("Any"))}, b"User-agent: GPTBot\nDisallow: /\n\nUser-agent: *\nAllow: /\n")
        d = Site({"/robots.txt": (500, {}, b"down"), "/x": (200, HTML, html("X"))})
        e = Site({"/one": (429, {}, b""), "/two": (200, HTML, html("Two"))})
        self.addCleanup(d.close)
        self.addCleanup(e.close)
        web = near_web(interval=0.0)
        for address, outcome in ((a.base + "/open", "read"), (a.base + "/noai", "refused-tdm"), (a.base + "/tdm-header", "refused-tdm"), (a.base + "/tdm-meta", "refused-tdm"),
                                 (a.base + "/pdf", "pdf"), (a.base + "/big", "too-big"), (a.base + "/short", "too-little-text"), (a.base + "/missing", "http-error"),
                                 (a.base + "/redirect", "read"), (a.base + "/away", "read"), (a.base + "/loop", "error"), (b.base + "/private/x", "refused-robots"),
                                 (b.base + "/reserved/y", "refused-tdm"), (c.base + "/any", "refused-ai-opt-out"), (d.base + "/x", "error"),
                                 (e.base + "/one", "site-busy"), (e.base + "/two", "site-busy"), ("mailto:a@b.c", "no-address")):
            self.assertEqual(web.read(address)["outcome"], outcome, address)
        self.assertEqual(web.read(a.base + "/away#ref")["url"], b.base + "/public")
        self.assertEqual((a.paths().count("/open"), b.paths().count("/public")), (1, 1))  # read once in a session
        for site, path in ((b, "/private/x"), (b, "/reserved/y"), (c, "/any"), (d, "/x"), (e, "/two")):  # what is forbidden is not asked for
            self.assertNotIn(path, site.paths())
        self.assertTrue(all("waldoc/" in h[2] and CONTACT in h[2] for h in a.hits))
        self.assertEqual(near_web(allow_private=False).read(a.base + "/open")["outcome"], "refused-private-address")
        few = near_web(per_site=1, interval=0.0)
        self.assertEqual([few.read(a.base + p)["outcome"] for p in ("/open", "/short")], ["read", "skipped-site-limit"])
        self.assertEqual(near_web(allow_private=False).read("http://no-such-host.invalid/x")["outcome"], "error")

    def test_the_pauses(self):
        """No pause before a site's rules and its first page; between its pages the pause, whoever asks; another site does
        not wait for it; and the source that is needed soonest goes first."""
        a, b = self.site({f"/{n}": (200, HTML, html(str(n))) for n in range(5)}), self.site({"/x": (200, HTML, html("X"))})
        web, done = near_web(interval=0.3), {}
        web.read(a.base + "/0")
        self.assertLess(a.hits[2][1] - a.hits[0][1], 0.25)

        def ask(name: str, address: str, rank: float) -> None:
            RANK.of = lambda: rank
            started = time.monotonic()
            web.read(address)
            done[name] = time.monotonic() - started

        threads = [threading.Thread(target=ask, args=(str(n), a.base + f"/{n}", rank)) for n, rank in ((1, 3), (2, 2), (3, 1), (4, -1))]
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
        slow = self.site({"/x": (200, HTML, html("X")), "/y": (200, HTML, html("Y"))}, b"User-agent: *\nCrawl-delay: 1\n")
        slower = self.site({"/x": (200, HTML, html("X"))}, b"User-agent: *\nCrawl-delay: 90\n")
        web = near_web(interval=0.0)
        self.assertEqual([web.read(slow.base + "/x")["outcome"], web.read(slower.base + "/x")["outcome"]], ["read", "skipped-site-slow"])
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

    def test_a_rank_that_changes_while_waiting(self):
        gate, order, ranks = Gate(0.05), [], {n: float(n) for n in range(4)}

        def go(n: int) -> None:
            RANK.of = lambda: ranks[n]
            with gate():
                order.append(n)

        with gate():
            threads = [threading.Thread(target=go, args=(n,)) for n in ranks]
            for thread in threads:
                thread.start()
            time.sleep(0.1)
            ranks[3] = -1.0  # the person has just clicked on it
        for thread in threads:
            thread.join(10)
        self.assertEqual(order, [3, 0, 1, 2])


if __name__ == "__main__":
    unittest.main()
