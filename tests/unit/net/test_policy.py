# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""What a site allows: robots.txt, and the rules on text and data mining."""

import unittest

from sayswhere.net.policy import Rules, _location_matches, robots_from, tdm_from


class PolicyTests(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()
