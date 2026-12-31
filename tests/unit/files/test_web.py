# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The text of a web page, and what it says of itself."""

import unittest
from html import escape

from sayswhere.files.web import parse_html, typed
from sayswhere.text.marks import GAP, REF
from tests.support.sites import FILLER, html


class WebPageTests(unittest.TestCase):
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
        """A short one stays, as its author typed it or in its letters; a long one, or one of several storeys, is a
        gap."""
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


if __name__ == "__main__":
    unittest.main()
