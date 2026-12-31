# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Pages, against small web sites on this computer: what a site forbids is not asked for, the pauses are kept, different
sites are read side by side, whoever is needed soonest goes first; and what a page says of itself. A few seconds."""

import threading
import time
import unittest
from html import escape

from sayswhere.files.web import parse_html, typed
from sayswhere.net.gate import RANK, Gate
from sayswhere.net.policy import Rules, _location_matches, robots_from, tdm_from
from sayswhere.text.marks import GAP, REF
from tests.sites import CONTACT, FILLER, HTML, Site, html, near_web

RULES = ("/robots.txt", "/.well-known/tdmrep.json")


class PageTests(unittest.TestCase):
    def test_the_text_of_a_page(self):
        page = parse_html(
            html(
                "A page",
                body=FILLER + "<table><tr><td>one</td><td>two</td></tr></table><svg><title>an icon</title></svg>",
            ).decode()
        )
        self.assertEqual(page.title, "A page")
        self.assertIn(f"one{GAP} two", page.text)
        self.assertIn("centre of the Solar System", page.text)
        for boilerplate in ("Menu", "hidden", "Footer"):
            self.assertNotIn(boilerplate, page.text)
        unclosed = "<html><head><title>T</title><body><p>" + "words " * 50 + "</p>"
        self.assertIn("words", parse_html(unclosed).text)

    def test_a_gap_where_something_was_left_out(self):
        """The number of a reference goes, a gap stands there, and around a formula; a power and a word raised stay."""
        text = parse_html(
            "<p>It lowers the risk.<sup><a href='#r'>1,2</a></sup> The dose of 10<sup>9</sup> cells "
            "<button>copy</button> was given where "
            "<math><mi>x</mi></math>, the size, grew. The 19<sup>th</sup> one [12] too.</p><p>Second <b>one</b>.</p>"
        ).text
        self.assertEqual(
            text,
            f"It lowers the risk.{REF} The dose of 10{GAP}^9{GAP} cells{GAP} was given where{GAP} x{GAP}, the size, grew. "
            "The 19th one [12] too.\n\nSecond one.",
        )

    def test_formulas(self):
        """A short one stays, as its author typed it or in its letters; a long one, or one of several storeys, is a gap."""
        for tex, said in (
            ("0.5n", "0.5n"),
            (r"\frac{1}{2}n", "1/2n"),
            (r"n^{2}", "n^2"),
            (r"2^{n-1}", "2^(n-1)"),
            (r"O(n\log n)", "O(n log n)"),
            (r"\left(1-\frac{1}{e}\right)", "(1-1/e)"),
            (r"p\leq 0.05", "p\u22640.05"),
            (r"95\%", "95%"),
            (r"90^{\circ}", "90\u00b0"),
            (r"n\sim 5", "n\u223c5"),
            (r"\mathcal{O}(n^{3})", "O(n^3)"),
            (r"\hat{x}", "\u2026"),
            (r"\sum_{i=1}^{n}\binom{n}{i}x_{i}^{2}\geq\prod_{j}y_{j}", "\u2026"),
            (r"\begin{cases}1&x\end{cases}", "\u2026"),
            ("x+" * 30, "\u2026"),
        ):
            self.assertEqual(typed(tex), GAP + said + GAP, tex)
            for page in (
                f'<p>It is <math alttext="{escape(tex)}"><mi>x</mi></math> here.</p>',
                f'<p>It is <math><semantics><mi>x</mi><annotation encoding="application/x-tex">{escape(tex)}</annotation></semantics></math> here.</p>',
            ):
                self.assertEqual(parse_html(page).text.replace(GAP, ""), f"It is {said} here.", page)
        self.assertEqual(
            parse_html(
                "<p>It is <math><mi>n</mi><mo>=</mo><mn>12</mn></math> or "
                "<math><msup><mi>n</mi><mn>2</mn></msup></math> here.</p>"
            ).text.replace(GAP, ""),
            "It is n=12 or \u2026 here.",
        )

    def test_what_says_nothing(self):
        """Menus, commands that a conversion did not know, and the page's own list of references, by its marks or by its
        heading; an appendix after the list is read, and so is what stands under "Sources" and is no list."""
        menu = "<ul><li><a href='/'>Home</a></li><li><a href='/more'>More articles about barley</a></li></ul>"
        listed = "<li>Adams B. The growth of barley. Fields 2011;1:1.</li><li>Brown C. Soils. Soil 2015;4:33.</li>"
        text = (
            "<p>Barley grows <a href='https://x.org/1'>slowly</a> in the cold of the north <a href='#r1'>[1]</a>.</p>"
        )
        for part in (
            f"<section class='ltx_bibliography'><h2>References</h2><ul>{listed}</ul><section>Within it.</section></section>",
            f"<div role='doc-bibliography'><ol>{listed}</ol></div>",
            f"<h2><a href='#refs'>References</a></h2><ol>{listed}</ol>",
        ):
            page = parse_html(
                f"<html><body>{menu}{text}<p>See <span class='ltx_ERROR undefined'>\\Cref</span> for it.</p>{part}<h2>Appendix</h2><p>The appendix says more.</p></body></html>"
            )
            said = [line for line in page.text.replace(GAP, "").split("\n") if line and line != "References"]
            self.assertEqual(
                said,
                [
                    "Barley grows slowly in the cold of the north [1].",
                    "See for it.",
                    "Appendix",
                    "The appendix says more.",
                ],
                part,
            )
        self.assertIn(
            "The rest.", parse_html("<p>A picture <img class='ltx_ERROR' src='x'> here.</p><p>The rest.</p>").text
        )
        self.assertIn(
            "We asked the farmers.",
            parse_html(
                "<h2>Sources</h2><p>We asked the farmers.</p><p>They told us in 2015.</p><p>It was cold.</p>"
            ).text,
        )

    def test_what_the_site_says_beside_the_paper(self):
        """A library puts a word of its own beside each paper, and names that part by its role instead of a tag."""
        note = (
            "<div>As a library, we give access to papers.</div> That a paper is here does not mean that we agree "
            "with it."
        )
        for role in ("complementary", "navigation", "banner", "contentinfo", "search"):
            page = f"<body><div class='all'><div class='note' role='{role}'>{note}</div><main role='main'><h1>A paper</h1><p>Who walks lives longer.</p></main></div><p>We thank the nurses.</p></body>"
            self.assertEqual(parse_html(page).text, "A paper\n\nWho walks lives longer.\n\nWe thank the nurses.", role)
        self.assertIn("That a paper is here", parse_html(f"<div role='note'>{note}</div>").text)

    def test_robots_and_tdm_rules(self):
        self.assertIsNone(robots_from(None, b"")[0])  # unreachable: nothing
        self.assertIsNone(robots_from(503, b"")[0])
        self.assertFalse(Rules(robots_from(403, b"")[0]).allows("http://x/a"))
        self.assertTrue(Rules(robots_from(404, b"")[0]).allows("http://x/a"))
        rules = Rules(robots_from(200, b"User-agent: GPTBot\nDisallow: /\n\nUser-agent: *\nDisallow: /private\n")[0])
        self.assertTrue(rules.allows("http://x/a"))  # another crawler is kept out, and SaysWhere is none of its kind
        self.assertFalse(rules.allows("http://x/private/b"))
        self.assertFalse(Rules(robots_from(200, b"User-agent: sayswhere\nDisallow: /\n")[0]).allows("http://x/a"))

    def test_which_rule_of_robots_counts(self):
        """As RFC 9309 has it, whatever Python runs this: "*" and "$" inside a rule, the longest that fits, all the
        groups for one program together, and several names before one group."""
        for said, allowed, refused in (
            ("User-agent: *\nAllow: /\nDisallow: /*/fulltext", "/a /fulltext", "/a/fulltext /a/b/fulltext?x=1"),
            ("User-agent: *\nDisallow: /a\nAllow: /a/b\nDisallow: /a/b/c", "/b /a/b /a/b/d", "/a /ab /a/b/c"),
            ("User-agent: *\nDisallow: /*.pdf$\nDisallow: /a$", "/a/b /x.pdf?y=1", "/a /b/x.pdf"),
            ("User-agent: *\nDisallow: /a\nAllow: /a", "/a", ""),
            ("User-agent: *\nDisallow:", "/ /a", ""),
            ("", "/a", ""),
            ("Disallow: /\nUser-agent: *", "/a", ""),
            (
                "User-agent: sayswhere\nDisallow: /a\n\nUser-agent: GPTBot\nDisallow: /\n\nUser-agent: "
                "SaysWhere\nDisallow: /b\n\nUser-agent: *\nDisallow: /c",
                "/c",
                "/a /b",
            ),
            (
                "User-agent: GPTBot\nUser-agent: SaysWhere/1.0  # both\nSitemap: https://x/s.xml\n\nDISALLOW : /a",
                "/b",
                "/a",
            ),
            ("User-agent: *\nCrawl-delay: 10\n\nUser-agent: GPTBot\nDisallow: /", "/a", ""),
            ("User-agent: *\nDisallow: /%61b\nDisallow: /é\nDisallow: /c d", "/a", "/ab /%C3%A9 /%c3%a9/b /c%20d"),
        ):
            for paths, want in ((allowed, True), (refused, False)):
                for path in paths.split():
                    self.assertEqual(
                        Rules(robots_from(200, said.encode())[0]).allows(f"https://x{path}"), want, (said, path)
                    )
        self.assertEqual(
            [
                robots_from(
                    200, f"User-agent: {name}\nCrawl-delay: {pause}\n\nUser-agent: GPTBot\nCrawl-delay: 60".encode()
                )[1]
                for name, pause in (("*", "10"), ("sayswhere", "2.5"), ("other", "10"), ("*", "soon"))
            ],
            [10, 2.5, 0, 0],
        )
        self.assertFalse(_location_matches("/" + "*a" * 40 + "$", "/" + "a" * 200 + "b"))  # at once

    def test_what_tdmrep_reserves(self):
        tdm = tdm_from(
            200,
            b'[{"location": "/books/*", "tdm-reservation": 1}, {"location": "/books/free$", "tdm-reservation": '
            b'0}, {"location": 5}]',
        )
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
