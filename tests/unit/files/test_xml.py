# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The text of a paper that a service gives as XML: JATS and TEI."""

import re
import unittest

from sayswhere.catalogues.services.titles import without_tags
from sayswhere.files.xml import paper_text
from sayswhere.sources.cutting import cut
from sayswhere.text.marks import GAP, REF
from tests.support.stand_ins.records import JATS, TEI


class XmlTests(unittest.TestCase):
    def test_a_papers_text(self):
        """The numbers of references and the formulas go, and a gap stands where each was; the name of a table stays."""
        title, text = paper_text(JATS.encode())
        self.assertEqual(title, "Aspirin and stroke: a trial")
        self.assertIn(
            f"by a fifth over five years{REF}. Bleeding was more common in the aspirin group{REF}, see Table 2.", text
        )
        self.assertIn(f"The dose was{GAP} x{GAP} a day.", text)
        self.assertTrue(text.startswith("We tested aspirin in 1,200 adults.\n\nResults\n\nDaily aspirin"))
        for absent in ("not text", "An older trial", "A journal"):
            self.assertNotIn(absent, text)
        reviews = JATS.replace(
            "</article>",
            "<sub-article><front-stub><article-title>A review</article-title></front-stub><body><p>The trial is "
            "badly told, says who has read it.</p></body></sub-article>"
            "<response><body><p>We have told it anew.</p></body></response></article>",
        )
        self.assertEqual(paper_text(reviews.encode()), (title, text))  # what reviewers said is not what the paper says
        typed = (
            b'<?xml version="1.0"?><!DOCTYPE article PUBLIC "-//NLM//DTD JATS v1.2//EN" "JATS.dtd">'
            b"<article><body><p>Fish &amp; chips cost 5&nbsp;&euro;, a &beta;-test &unknown; said.</p></body></article>"
        )
        self.assertEqual(paper_text(typed)[1], "Fish & chips cost 5 \u20ac, a β-test said.")  # named characters
        powers = (
            "<article><body><p>We gave 5 \u00d7 10<sup>5</sup> cells per m<sup>2</sup> in "
            "8<sup><italic>n</italic></sup> ways<sup>{}</sup>.</p></body></article>"
        )
        self.assertEqual(
            paper_text(powers.format('<xref ref-type="bibr">12</xref>').encode())[1],
            f"We gave 5 \u00d7 10{GAP}^5{GAP} cells per m{GAP}^2{GAP} in 8{GAP}^n{GAP} ways{REF}.",
        )
        # a paper that does not mark its references
        self.assertIn(f"ways{REF}.", paper_text(powers.format("12").encode())[1])
        self.assertEqual(
            without_tags("About 10<sup>5</sup> cells, the 5<jats:sup>th</jats:sup> time."),
            f"About 10{GAP}^5{GAP} cells, the 5th time.",
        )
        # as Europe PMC writes
        self.assertEqual(
            without_tags("<h4>Aim</h4>  To help. <h4>Methods</h4>  We <i>asked</i>. "),
            "Aim\n\nTo help.\n\nMethods\n\nWe asked.",
        )

    def test_a_box_inside_a_paragraph(self):
        """PubMed Central puts a box, a list or a longer quotation inside the paragraph beside which it stands: its
        headings and its paragraphs are none of that paragraph's sentences."""
        box = (
            "<boxed-text><sec><title>Research in short</title><sec><title>What was known</title><p>A study<xref "
            "ref-type='bibr'>3</xref> has claimed it.</p></sec>"
            "<sec><title>What this study adds</title><p>It is so in <italic>five</italic> "
            "towns.</p></sec></sec></boxed-text>"
        )
        points = (
            "<list><list-item><p>Who walks lives longer.</p></list-item><list-item><p>Who sits does "
            "not.</p></list-item></list>"
        )
        for inside, said in (
            (f"<p>{box}</p>", []),
            (f"<p>We asked in five towns. {box} They told us.</p>", ["We asked in five towns.", "They told us."]),
            (box, []),
        ):
            want = [
                *said[:1],
                "Research in short",
                "What was known",
                f"A study{REF} has claimed it.",
                "What this study adds",
                "It is so in five towns.",
                *said[1:],
            ]
            self.assertEqual(
                paper_text(f"<article><body><sec>{inside}</sec></body></article>".encode())[1].split("\n\n"), want
            )
        listed = paper_text(
            f"<article><body><sec><p>We found two things: {points}</p></sec></body></article>".encode()
        )[1]
        self.assertEqual(
            [one["text"] for one in cut(listed)],
            ["We found two things:", "Who walks lives longer.", "Who sits does not."],
        )

    def test_formulas(self):
        def maths(inside):
            return f'<math xmlns="http://www.w3.org/1998/Math/MathML"><mrow>{inside}</mrow></math>'

        for inside, said in (
            (maths("<mi>p</mi><mo>&lt;</mo><mn>0.05</mn>"), "p<0.05"),
            (maths("<msup><mi>n</mi><mn>2</mn></msup>"), "n^2"),
            (maths("<mfrac><mn>1</mn><mn>2</mn></mfrac><mo>\u2062</mo><mi>n</mi>"), "1/2n"),
            (maths("<msup><mn>2</mn><mrow><mi>n</mi><mo>-</mo><mn>1</mn></mrow></msup>"), "2^(n-1)"),
            (maths("<mi>n</mi><mi>log</mi><mi>n</mi>"), "n log n"),
            (maths("<munderover><mo>\u2211</mo><mi>i</mi><mi>n</mi></munderover>"), "\u2026"),
            (
                "<tex-math>\\documentclass[12pt]{minimal} \\usepackage{amsmath} \\begin{document}$$p\\leq "
                "0.05$$\\end{document}</tex-math>" + maths("<mi>x</mi>"),
                "p\u22640.05",
            ),
            ("<italic>x</italic> = 3", "x=3"),
            ("<graphic/>", "\u2026"),
        ):
            for name in ("inline-formula", "disp-formula"):
                xml = f"<article><body><p>It was <{name}>{inside}</{name}> there.</p></body></article>"
                self.assertEqual(paper_text(xml.encode())[1], f"It was{GAP} {said}{GAP} there.", xml)

    def test_a_paper_out_of_a_pdf(self):
        """In TEI, as GROBID writes it: it marks the sentences, and leaves out the space between two of them. An older
        one is in small letters, inside a page of HTML."""
        said = (
            f"We asked who walks.\n\nResults\n\nWalking for half an hour a day helped many people to recover their speech{REF}, as Poe{REF} had said, see Figure 2. "
            f"They were asked in Lyon{REF}. Nobody was asked twice."
        )
        self.assertEqual(paper_text(TEI.encode()), ("A study whose open copy is a file", said))
        older = re.sub(r"</?\w+", lambda m: m.group().lower(), TEI.split("?>", 1)[1])
        self.assertEqual(paper_text(f"<html><body>{older}</body></html>".encode())[1], said)


if __name__ == "__main__":
    unittest.main()
