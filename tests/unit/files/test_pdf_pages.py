# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The pages of a PDF: columns, running lines, line numbers, footnotes, links, and where a phrase stands."""

import re
import struct
import unittest
import zlib

from sayswhere import files, manuscript
from tests.support.files import column, make_pdf
from tests.support.manuscripts import ARTICLE, TWO_ENTRIES, cited


class PdfPageTests(unittest.TestCase):
    def test_what_real_papers_do(self):
        """An accent that the file sets after its line, a name broken at its hyphen, a power before a sign, a sign
        without a name."""
        lines = column(
            [
                "We thank Nunez and Addison-",
                "Wesley for the dx^{2} = 4 and the ds^{2}/2, and well-",
                "known others.^{3} It is \x03 big.",
            ],
            72,
            700,
        )
        page = [lines[0], (72 + 58.6, 700, 10, "\u02dc"), *lines[1:]]
        self.assertEqual(
            files.read("a.pdf", make_pdf([page])).text,
            "We thank Nuñez and Addison-Wesley for the dx^2 = 4 and the ds^2 /2, and wellknown others.[3] It is big.",
        )

    def test_a_paragraph_that_a_figure_interrupts(self):
        """It goes on below, all of it, and nothing of it is glued to what stands under the figure."""
        lines = [
            *column(
                [
                    "The winters of the north are long and hard, as everybody",
                    "who was asked there in the towns by the sea knows and that",
                ],
                72,
                700,
            ),
            *column(["Figure 1. A town by the sea in winter, and its people"], 72, 640, 8),
            *column(
                [
                    "people live there all the same, in towns by the river, and they",
                    "keep their houses warm, as long as there is wood for them, and",
                    "sing songs in the evening, all together.",
                ],
                72,
                600,
            ),
        ]
        self.assertEqual(
            files.read("a.pdf", make_pdf([lines])).text.split("\n"),
            [
                "The winters of the north are long and hard, as everybody who was asked there in the towns by "
                "the sea knows and that people live there all the same, in towns by the river, "
                "and they keep their houses warm, as long as there is wood for them, and sing songs in the "
                "evening, all together.",
                "",
                "Figure 1. A town by the sea in winter, and its people",
            ],
        )

        lines = [
            *column(["The winters of the north are long and hard (Abs, Berg, & Poe,"], 72, 700),
            *column(["Figure 1. A town by the sea in winter, and its people"], 72, 640, 8),
            # inside a pair of brackets
            *column(["2010) and nobody who was asked there knew why (for once)."], 72, 600),
        ]
        self.assertEqual(
            files.read("a.pdf", make_pdf([lines])).text.split("\n")[0],
            "The winters of the north are long and hard (Abs, Berg, & Poe, 2010) and nobody who was asked there "
            "knew why (for once).",
        )

    def test_running_lines_far_from_the_edge(self):
        """The names on the left pages and the title on the right ones, with the number of the page, stand well below
        the edge in many series: they are no part of the reference that goes on over the page. The head of a table that
        comes again on some pages is."""

        def body(n):
            return column(
                [
                    f"The boats of the year {n} lay in the harbour all winter, as",
                    "everybody says who has seen them there [1], and nobody",
                ],
                134,
                640,
            )

        heads = [
            [
                (134, 692, 9, f"{n}  A. Roe and B. Quist")
                if n % 2 == 0
                else (250, 692, 9, f"On the Boats of the North  {n}")
            ]
            if n > 1
            else []
            for n in range(1, 8)
        ]
        first = [
            (134, 300, 12, "References"),
            *column(
                ["1. Roe A. Barley. Agronomy 2001;1:1-9.", "2. Poe B. Walking after a stroke, in the towns and in"],
                134,
                280,
                9.0,
            ),
        ]
        last = column(
            [">the villages of the north. Lancet 2003;8:20-31.", "3. Lee C. Oats. Lancet 2004;3:1-9."], 134, 640, 9.0
        )
        pages = [[*head, *body(n + 1)] for n, head in enumerate(heads[:5])] + [
            [*heads[5], *body(6), *first],
            [*heads[6], *last],
        ]
        reading = files.read("heads.pdf", make_pdf(pages))
        self.assertEqual(
            [one["text"] for one in manuscript.parse(reading)["sources"]][1],
            "Poe B. Walking after a stroke, in the towns and in the villages of the north. Lancet 2003;8:20-31.",
        )
        self.assertNotIn("Quist", reading.text)
        self.assertNotIn("On the Boats", reading.text)
        table = make_pdf(
            [
                [(134, 692, 9, "Boat and harbour" if n in (2, 3, 5) else f"Page {'abcdefgh'[n]} of the book")] + body(n)
                for n in range(1, 8)
            ]
        )
        self.assertEqual(files.read("table.pdf", table).text.count("Boat and harbour"), 3)

    def test_the_lines_at_the_top_and_the_foot_of_pages(self):
        """The authors stand on the left pages and the title on the right ones, each beside the number of the page, or
        this stands between dashes at the foot: neither is text of an entry that goes on over the page."""
        listed = [
            f"{'>' * k}{line}"
            for n in range(12)
            for k, line in enumerate(
                (f"Anna Roe and Bob Poe, Barley number {n} in the north, Agronomy", f"{n + 1} (2001), 1-9.")
            )
        ]

        def page(n, lines):
            return [
                (72, 750, 8.0, f"{n} A. ROE AND B. POE" if n % 2 == 0 else f"BARLEY IN THE NORTH {n}")
                if n < 7
                else (290, 40, 8.0, f"\u2013{n}\u2013"),
                *column(lines, 72, 700, 9.0),
            ]

        text = [f"We went to the town of the north in the year {n} and asked everybody there." for n in range(5)]
        for first in (2, 7):
            pages = [
                *(page(first + n, text) for n in range(5)),
                [*page(first + 5, []), (72, 690, 12, "References"), *column(listed[:11], 72, 670, 9.0)],
                page(first + 6, listed[11:]),
            ]
            parsed = manuscript.parse(files.read("a.pdf", make_pdf(pages)))
            self.assertEqual(
                [one["text"] for one in parsed["sources"] if one["listed"]],
                [f"{one} {other[1:]}" for one, other in zip(listed[::2], listed[1::2])],
                first,
            )

    def test_a_pdf_in_two_columns(self):
        reading = files.read("article.pdf", ARTICLE)
        self.assertEqual(
            reading.text.split("\n"),
            [
                "Soul food on screen: a made-up study of films and families",
                "",
                "Soul Food is a 1997 film that was directed by George Tillman Jr.[1] The film drew on the family "
                "of its "
                "director, as accounts of the time agree.[2,3] The air holds CO2 at 420 parts in a million, as "
                "Smith et al. "
                "(2020) measured over many years of patient observation. Telemundo is an American television "
                "network that "
                "broadcasts in Spanish [2].",
                "",
                "Roman Atwood is known for his videos (Lee, 2019).",
                "",
                "References",
                "",
                "1. Tillman G. Soul Food and its making. Journal of Film 1998;12:1-9. doi:10.1000/film.1",
                "2. Lee A. Families on screen. Screen Studies 2001.",
                "3. Kim B, Park C. Television in two languages. Media 2010;7:5-18.",
                "Lee, D. (2019). A third rater. Methods Journal, 5, 100.",
                "Smith, J., Doe, K., & Roe, L. (2020). Videos and their makers. Online Culture, 3, 40-55.",
            ],
        )
        self.assertEqual(
            [entries for _, entries in cited("a.pdf", ARTICLE)], [["Til"], ["Lee", "Kim"], ["Smi"], ["Lee"], ["Lee"]]
        )
        self.assertEqual(reading.numbers, ["1021", "1022", "1023"])  # as printed at the foot of its pages
        self.assertEqual([reading.text[a:b] for a, b in reading.raised], ["[1]", "[2,3]"])

    def test_where_a_phrase_stands(self):
        """A rectangle for each line of a phrase, across the two columns; also on a page with other edges or turned."""
        reading = files.read("article.pdf", ARTICLE)
        start = reading.text.index("The air holds")
        found = reading.rectangles(start, reading.text.index("Telemundo") - 1)
        self.assertEqual([r[0] for r in found], [0, 0, 0])
        for (_, left, top, _, bottom), (x, y) in zip(found, ((None, 676), (54, 664), (320, 700))):
            if x is not None:
                self.assertAlmostEqual(left, x / 612, places=2)
            self.assertAlmostEqual(bottom, 1 - (y - 2.2) / 792, delta=0.002)  # a lowered 2 reaches below its line
            self.assertAlmostEqual(bottom - top, 10 / 792, delta=0.002)
        self.assertGreater(found[0][1], 0.3)  # it begins in the middle of a line
        turned = files.read(
            "t.pdf", make_pdf([[(100, 700, 10, "A page that is shown turned by a quarter.")]], rotate=90)
        )
        ((_, left, top, right, bottom),) = turned.rectangles(0, len(turned.text))
        self.assertGreater(bottom - top, 10 * (right - left))  # the line runs down the page as it is shown
        self.assertEqual(reading.page_of(reading.text.index("Roman")), 1)

    def test_line_numbers(self):
        """In the margin, each a line of its own; and glued to the text, as LaTeX's lineno writes them, at the left or
        at the right, every line or every fifth, beside a list whose own numbers stand in brackets or bare."""
        apart = make_pdf(
            [
                [(40, 700 - 24 * i, 8, str(i + 1)) for i in range(4)]
                + column(
                    [
                        "The first sentence of a manuscript stands here and cites a source [1]. A second",
                        "one follows it on the next line and ends there.",
                        "A heading of the manuscript",
                        "Smith et al. (2020) found the same in a later study of theirs.",
                    ],
                    90,
                    700,
                    12,
                    24,
                )
            ]
        )
        self.assertEqual(
            files.read("m.pdf", apart).text.split("\n"),
            [
                "The first sentence of a manuscript stands here and cites a source [1]. A second one follows it "
                "on the next "
                "line and ends there.",
                "",
                "A heading of the manuscript",
                "",
                "Smith et al. (2020) found the same in a later study of theirs.",
            ],
        )
        lines = [
            "Daily aspirin lowers the risk of a second stroke (Peto et al., 2018). The effect",
            "is smaller in older patients [2].",
            "References",
            "[1] Richard Peto, Ann Lee, and Bo Kim. Aspirin and stroke. 2018.",
            "[2] J. P. A. Doe. Low doses in older patients. 2020.",
            "[3] Eve Roe. Another trial. 2021.",
        ]
        for at, start, step in (("left", 27, 1), ("right", 27, 1), ("left", 27, 5), ("right", 7, 1), ("left", 8, 1)):
            for own in ("[%s] ", "%s ", "(%s) "):
                numbers, pieces = [start + step * i for i in range(len(lines))], []
                for i, (number, line) in enumerate(zip(numbers, lines)):
                    pieces.append(
                        (
                            62 - 3.34 * len(str(number)) if at == "left" else 566 - 3.34 * len(str(number)),
                            700 - 24 * i,
                            6,
                            str(number),
                        )
                    )  # flush by their right edges
                    pieces.append((72, 700 - 24 * i, 12, re.sub(r"^\[(\d)\] ", lambda m: own % m[1], line)))
                pdf = make_pdf([pieces])
                self.assertNotRegex(
                    files.read("m.pdf", pdf).text,
                    rf"\b(?:{'|'.join(map(str, numbers))})\b",
                    (at, start, step, own),
                )
                self.assertEqual(
                    [entries for _, entries in cited("m.pdf", pdf)], [["Ric"], ["J. "]], (at, start, step, own)
                )

    def test_footnotes(self):
        """At the foot of a page and of a column, smaller than the text: out of the sentence that they interrupt, each
        with its label; a table in small type in the middle of the page stays where it is."""
        pdf = make_pdf(
            [
                column(
                    [
                        "Aspirin lowers the risk of stroke.^{1} The effect is smaller in older people, who bleed",
                        "more often than others and who are, as is well known to those who care for them, seldom",
                        "able to tell when they have taken the last tablet of the day, or whether they were ever",
                    ],
                    54,
                    700,
                )
                + column(["1 23 patients", "2 31 patients"], 54, 640, 7)
                + column(
                    [
                        "^{1} Doe J. Aspirin and stroke. Lancet 2001;5:1-9.",
                        "^{2} See the first note for the",
                        "number of patients.",
                    ],
                    54,
                    60,
                    7,
                    9,
                ),
                column(["asked about it.^{3}"], 54, 700) + column(["3 Ibid., p. 15."], 54, 60, 7),
            ]
        )
        reading = files.read("m.pdf", pdf)
        self.assertIn("or whether they were ever asked about it.[3]", reading.text[: reading.end])
        self.assertEqual(
            [(label, page, reading.text[a:b]) for a, b, label, page in reading.notes],
            [
                ("1", 0, "Doe J. Aspirin and stroke. Lancet 2001;5:1-9."),
                ("2", 0, "See the first note for the number of patients."),
                ("3", 1, "Ibid., p. 15."),
            ],
        )
        self.assertEqual([(reading.text[a:b], n) for a, b, n in reading.marks], [("[1]", 0), ("[3]", 2)])
        self.assertIn("23 patients", reading.text[: reading.end])

    def test_a_paragraph_in_small_type(self):
        """An abstract is often set smaller than the text. A line of it that happens to begin with a number begins no
        footnote; a footnote below others of its size does, after one that goes on from the page before as well."""
        abstract = [
            "We count all of the birds of a town from a single roof. On a clear day in spring this takes 12 "
            "minutes, about",
            "6 seconds for every bird, against an hour and a half for the long walk that was the only way known "
            "before.",
            "All these counts agree with those that others have made in the same month and in the same town, in about",
            "7 of ten within one bird",
        ]
        text = ["The number of birds was known only for the spring, and the first counts took months."] * 6
        reading = files.read(
            "m.pdf",
            make_pdf(
                [[(72, 720, 16.0, "Counting birds"), *column(abstract, 72, 300, 9, 11)], column(text, 72, 720, 11, 14)]
            ),
        )
        self.assertEqual([label for _, _, label, _ in reading.notes], [])
        self.assertIn("this takes 12 minutes, about 6 seconds for every bird, against an hour", reading.text)
        self.assertIn("in the same town, in about 7 of ten within one bird", reading.text)  # the last line of the page
        for foot, want in (
            (["*Corresponding author", "^{1} https://x.org/birds", "^{2} Ibid., p. 15."], ["*", "1", "2"]),
            (["# Both have counted", "^{1} https://x.org/birds", "^{2} Ibid., p. 15."], ["1", "2"]),
            (
                [
                    "and of the towns nearby. Birds 2001;5:1-9.",
                    "3 Doe J. Birds and the first year. Birds 2001;5:1-9.",
                    "4 Ibid., p. 15.",
                ],
                ["3", "4"],
            ),
        ):
            reading = files.read("m.pdf", make_pdf([column(text, 72, 720, 11, 14) + column(foot, 72, 100, 8, 10)]))
            self.assertEqual([label for _, _, label, _ in reading.notes], want, foot)

    def test_links(self):
        """Where a link of the file stands in the text, and where it leads."""
        pages = [
            column(["Aspirin lowers the risk of stroke [1], and bleeding is", "described on this page."], 54, 700),
            TWO_ENTRIES,
        ]
        plain, links = files.read("m.pdf", make_pdf(pages)), []
        for words, where in (("1", (1, 54, 628)), ("this page", "https://example.org/a")):
            ((_, left, top, right, bottom),) = plain.rectangles(
                plain.text.index(words), plain.text.index(words) + len(words)
            )
            links.append((0, (left * 612, (1 - bottom) * 792, right * 612, (1 - top) * 792), where))
        reading = files.read("m.pdf", make_pdf(pages, links=links))
        (a, b, (page, x, y)), (c, d, address) = reading.links
        self.assertEqual(
            (reading.text[a:b], page, reading.text[c:d], address), ("1", 1, "this page", "https://example.org/a")
        )
        self.assertAlmostEqual(x, 54 / 612, places=3)
        self.assertAlmostEqual(y, 1 - 628 / 792, places=3)
        page = column(
            ["The T_{1} of the towns was long, and nobody knew how", "it was, before Moor, 2009, told them."], 54, 700
        )
        # one that all but touches the lowered 1 in the line above, and one that is lower than its own words
        for top in (699.6, 690.0):
            reading = files.read("m.pdf", make_pdf([page], links=[(0, (54, 685, 172, top), "https://example.org/a")]))
            self.assertEqual([reading.text[a:b] for a, b, _ in reading.links], ["it was, before Moor, 2009,"], top)

    def test_a_picture_of_a_page(self):
        png = files.picture(ARTICLE, 1, 306)
        self.assertEqual((png[:8], struct.unpack(">II", png[16:24])), (b"\x89PNG\r\n\x1a\n", (306, 396)))
        at = png.index(b"IDAT")
        rows = zlib.decompress(png[at + 4 : at + 4 + struct.unpack(">I", png[at - 4 : at])[0]])
        self.assertEqual(len(rows), 396 * (1 + 3 * 306))
        self.assertTrue(min(rows) < 80 < max(rows))  # ink on paper


if __name__ == "__main__":
    unittest.main()
