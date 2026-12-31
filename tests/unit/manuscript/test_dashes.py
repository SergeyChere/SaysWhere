# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The dash or the line that stands for the authors of the entry before."""

import unittest

from tests.support.files import column, docx, make_pdf, paragraph
from tests.support.manuscripts import read


class DashTests(unittest.TestCase):
    def test_a_line_that_is_drawn_for_the_same_authors(self):
        """Mathematicians draw it, so that the file has no letter there, and the entry begins with the comma behind it:
        it stands for all the authors of the entry before, or, where others are named with them, for one of them."""
        listed = [
            "Ann Roe, Bo Lee, and Cy Fox, Barley of the north, I: The acid soils, J. Ponds 5 (2010), no. 1, 1\u20139.",
            ", Barley of the north, II: The other soils, J. Ponds 6 (2011), no. 2, 3\u20138.",
            ", Oats, moss and hay, Kites 7 (2012), 1\u20132.",
            "Petty, Dan and Eve Hill, \u201cWalking after a stroke in the towns,\u201d Lancet, 1983, 10, 135\u2013146.",
            "and Ida Jones, \u201cSleep after a stroke in the towns,\u201d Lancet, 1984, 11, 1\u20139.",
            "and , \u201cRivers and the people of the towns,\u201d Lancet, 1985, 12, 3\u20138.",
        ]
        parsed = read(
            "Barley grows [1].\n\nReferences\n\n" + "\n".join(f"[{n}] {one}" for n, one in enumerate(listed, 1))
        )[1]
        self.assertEqual(
            [
                one["text"].partition(before)[0]
                for one, before in zip(parsed["sources"], ("Barley", "Barley", "Oats", "\u201c", "\u201c", "\u201c"))
            ],
            ["Ann Roe, Bo Lee, and Cy Fox, "] * 3
            + ["Petty, Dan and Eve Hill, ", "Petty, Dan and Ida Jones, ", "Petty, Dan and Ida Jones, "],
        )

    def test_a_dash_for_the_same_authors(self):
        """ "———. 2017b." has the authors of the entry before; without them "Abs 2018" would lead to somebody else, or
        nowhere."""
        listed = [
            "Abs, Mia, and others. 2017a. \u201cLow tensors.\u201d J Test 5: 1-9.",
            "\u2014\u2014\u2014. 2017b. \u201cHigh tensors.\u201d J Test 6: 1-9.",
            "\u2014\u2014\u2014. 2018. \u201cA store of tensors.\u201d J Test 7: 1-9.",
            "Berg, Paul. 2016. \u201cSwarms.\u201d J Test 4: 1-9.",
            "---. 2019. \u201cMore swarms.\u201d J Test 8: 1-9.",
            "Doe, J., and A. Roe, 2000: Glass. J. Test, 1, 2-3.",
            "\u2014, and K. Poe, 2001: More glass. J. Test, 2, 3-4.",
            "\u2014\u2014, 2003: Less glass. J. Test, 3, 4-5.",
        ]
        body = (
            "It holds (Abs and others 2017b). It is so (Abs and others 2018). They swarm (Berg 2019). It breaks (Doe "
            "and Poe 2001). It melts (Doe 2003)."
        )
        want = [
            "Abs, Mia, and others. 2017b. \u201cHigh tensors.\u201d J Test 6: 1-9.",
            "Abs, Mia, and others. 2018. \u201cA store of tensors.\u201d J Test 7: 1-9.",
            "Berg, Paul. 2019. \u201cMore swarms.\u201d J Test 8: 1-9.",
            "Doe, and K. Poe, 2001: More glass. J. Test, 2, 3-4.",
            "Doe, 2003: Less glass. J. Test, 3, 4-5.",
        ]
        lines = body.replace(". They", ".|They").split("|")
        pdf = make_pdf([[*column(lines, 54, 700), (54, 630, 12, "References"), *column(listed, 54, 600)]])
        for name, data in (
            ("m.txt", "\n\n".join([body, "References", *listed]).encode("utf-8")),
            ("m.docx", docx("".join(map(paragraph, [body, "References", *listed])))),
            ("m.pdf", pdf),
        ):
            _, parsed = read("", name, data)
            self.assertEqual(
                [[parsed["sources"][n]["text"] for n in cite["found"]] for cite in parsed["cites"]],
                [[one] for one in want],
                name,
            )
        wide = [
            "Abs, Mia, and others. 2017a. \u201cLow tensors and their many different uses.\u201d J Test 5: 1-9.",
            "\u2014\u2014\u2014. 2017b. \u201cHigh tensors and the very many different uses of them.\u201d J "
            "Test 6: 1.",
            "\u2014\u2014\u2014. 2018. \u201cA store of tensors, and what else a store of such things is.\u201d "
            "J Test 7.",
            "Berg, Paul. 2016. \u201cSwarms of tensors, and what they are used for in the north.\u201d J Test 4: 1.",
        ]
        # no line ends short
        _, parsed = read(
            "",
            "m.pdf",
            make_pdf(
                [
                    [
                        *column(["It holds (Abs and others 2017b)."], 54, 700),
                        (54, 630, 12, "References"),
                        *column(wide, 54, 600),
                    ]
                ]
            ),
        )
        self.assertEqual(
            [one["text"].split(" \u201c")[0] for one in parsed["sources"]],
            [
                "Abs, Mia, and others. 2017a.",
                "Abs, Mia, and others. 2017b.",
                "Abs, Mia, and others. 2018.",
                "Berg, Paul. 2016.",
            ],
        )
        _, parsed = read(
            "\n\n".join(
                [
                    "It is so (Doe 2004).",
                    "References",
                    "\u2014 Doe, K. 2004. A bullet. J Test, 2, 3-4.",
                    "\u2014 Roe, P. 2005. Another one. J Test, 3, 4-5.",
                ]
            )
        )
        self.assertEqual([one["text"][:7] for one in parsed["sources"]], ["\u2014 Doe, ", "\u2014 Roe, "])


if __name__ == "__main__":
    unittest.main()
