# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Files as text: a PDF written by hand here, in two columns with a running head, superscripts of sources, a word broken at
a line's end and a list of references; line numbers in the margin; footnotes; where each phrase stands on its page; a DOCX
with its lists, notes and the fields of reference managers; text in two encodings; and what is refused. No network; a
second or two."""

import base64
import io
import json
import re
import struct
import threading
import time
import unittest
import zipfile
import zlib
from collections import Counter
from unittest import mock

from sayswhere import citations, documents
from tests.made import W, column, docx, field, make_pdf, paragraph, run

HEAD = "Journal of Made-up Studies 12 (2026)"
ARTICLE = make_pdf(
    [
        [
            (54, 760, 8, HEAD),
            (300, 30, 8, "1021"),
            (54, 730, 14, "Soul food on screen: a made-up study of films and families"),
        ]
        + column(
            [
                "Soul Food is a 1997 film that was directed by George",
                "Tillman Jr.^{1} The film drew on the family of its direc-",
                "tor, as accounts of the time agree.^{2,3} The air holds",
                "CO_{2} at 420 parts in a million, as Smith et al. (2020)",
            ],
            54,
            700,
        )
        + column(
            [
                "measured over many years of patient observation.",
                "Telemundo is an American television network that",
                "broadcasts in Spanish [2].",
            ],
            320,
            700,
        ),
        [(54, 760, 8, HEAD), (300, 30, 8, "1022")]
        + column(["Roman Atwood is known for his videos (Lee, 2019)."], 54, 700)
        + [(54, 660, 12, "References")]
        + column(
            [
                "1. Tillman G. Soul Food and its making. Journal of",
                ">Film 1998;12:1-",
                ">9. doi:10.1000/film.1",
                "2. Lee A. Families on screen. Screen Studies 2001.",
                "3. Kim B, Park C. Television in two languages. Media",
                ">2010;7:5-18.",
            ],
            54,
            640,
        ),
        [(54, 760, 8, HEAD), (300, 30, 8, "1023")]
        + column(
            [
                "Lee, D. (2019). A third rater. Methods Journal, 5, 100.",
                "Smith, J., Doe, K., & Roe, L. (2020). Videos and their",
                ">makers. Online Culture, 3, 40-55.",
            ],
            54,
            700,
        ),
    ]
)
TWO_ENTRIES = [(54, 640, 12, "References")] + column(
    ["1. Doe J. Lamps in a row. Journal of Lamps 2001.", "2. Roe A. Bounds. Journal of Bounds 2002."], 54, 620
)


def cited(name: str, data: bytes) -> list[tuple[str, list[str]]]:
    """The phrases of a file that cite something, each with the beginnings of the entries it cites."""
    reading = documents.read(name, data)
    parsed = citations.parse(reading)
    return [
        (
            reading.text[slice(*p["at"])],
            ["|".join(parsed["sources"][n]["text"][:3] for n in parsed["cites"][c]["found"]) for c in p["cites"]],
        )
        for p in parsed["phrases"]
        if p["cites"]
    ]


LISTED = [(72, 300, 12, "References")] + column(
    [
        "1. Peto R. Aspirin in twelve towns. J Neurol 2018.",
        "2. Doe J. Low doses. Lancet 2020.",
        "3. Kim D. Diet and vessels. Nutrients 2012.",
    ],
    72,
    280,
)


def table(rows: list[tuple], across=(72, 190, 330), top: float = 600.0, points: float = 10.0) -> list[tuple]:
    """The rows of a table, a line each, cell after cell, as most programs write them."""
    return [(x, top - 14 * n, points, cell) for n, row in enumerate(rows) for x, cell in zip(across, row) if cell]


class PdfTests(unittest.TestCase):
    def test_a_table(self):
        """Each row is a line of its own, with what the head says of it, and none is glued to the text around: whether
        the file writes it row by row or a cell of several lines at a time, and whether the rows have a head or none."""
        head, rows = (
            ("Work", "Patients", "Change"),
            [("Peto [1]", "Twelve towns", "12.40"), ("Doe [2]", "Older patients", "3.75"), ("Kim [3]", "Diet", "7.15")],
        )
        before, after = (
            column(
                [
                    "The winters of the north are long and hard, as everybody",
                    "who was asked there knows and says [3] and",
                ],
                72,
                700,
            ),
            column(
                ["people live there all the same, in towns by the river, and", "keep their houses warm [1]."], 72, 480
            ),
        )

        def page(*lines):
            return make_pdf([[*before, *lines, *after, *LISTED]])

        reading = documents.read("a.pdf", page(*table([head, *rows])))
        self.assertEqual(
            [(reading.text[a:b], said) for a, (b, said) in reading.rows.items()],
            [("Work | Patients | Change", "")] + [(" | ".join(row), "Work | Patients | Change") for row in rows],
        )
        self.assertIn(
            "\nThe winters of the north are long and hard, as everybody who was asked there knows and says [3] "
            "and people live there all the same, "
            "in towns by the river, and keep their houses warm [1].\n",
            "\n" + reading.text,
        )
        self.assertEqual(
            [entries for _, entries in cited("a.pdf", page(*table([head, *rows])))],
            [["Kim", "Pet"], ["Pet"], ["Doe"], ["Kim"]],
        )
        words = [
            ["Daily aspirin lowered the", "risk of a second stroke"],
            ["Low doses did as much"],
            ["Vessels were wider, and", "nobody can say why"],
        ]
        cells = [
            line
            for n, (row, said) in enumerate(zip(rows, words))
            for line in [
                (72, 586 - 30 * n, 10, row[0]),
                *((190, 586 - 30 * n - 12 * k, 10, part) for k, part in enumerate(said)),
                (330, 586 - 30 * n, 10, row[2]),
            ]
        ]
        reading = documents.read("a.pdf", page(*table([head]), *cells))
        self.assertEqual(
            [reading.text[a:b] for a, (b, _) in reading.rows.items()][1:],
            [
                "Peto [1] | Daily aspirin lowered the risk of a second stroke | 12.40",
                "Doe [2] | Low doses did as much | 3.75",
                "Kim [3] | Vessels were wider, and nobody can say why | 7.15",
            ],
        )
        reading = documents.read("a.pdf", page(*table(rows)))
        self.assertEqual([said for _, said in reading.rows.values()], [""] * 3)
        # as wide as two cells
        short = documents.read(
            "a.pdf",
            make_pdf(
                [
                    [
                        *before,
                        *table([head, *rows[:2]]),
                        *column(
                            ["The text below the table is short [3].", "", "And so is this line of the text."], 72, 540
                        ),
                        *LISTED,
                    ]
                ]
            ),
        )
        self.assertEqual(
            [short.text[a:b] for a, (b, _) in short.rows.items()],
            ["Work | Patients | Change", "Peto [1] | Twelve towns | 12.40", "Doe [2] | Older patients | 3.75"],
        )
        # a line across parts it
        groups = documents.read(
            "a.pdf", page(*table([head, rows[0], rows[1], ("Diet and vessels",), rows[2], rows[0]]))
        )
        self.assertEqual([said for _, said in groups.rows.values()], [""] + ["Work | Patients | Change"] * 4)

    def test_cells_of_several_heights(self):
        """Word and LibreOffice set a cell at the top of its row, in its middle or at its bottom, and close to the next
        one; and a whole number in a cell of its own is neither the number of a page nor of a line."""
        words = [
            ("Peto et al. (2018)", ("People who walked for", "half an hour every day"), "41"),
            ("Doe (2020)", ("People who slept",), "38"),
            ("Kim (2012)", ("People trained at", "home by their own", "families"), "35"),
        ]
        listed = [(72, 300, 12, "References")] + column(
            [
                "Peto R, Lee A, Hill C. Aspirin in twelve towns. J Neurol 2018.",
                "Doe J. Low doses. Lancet 2020.",
                "Kim D. Diet and vessels. Nutrients 2012.",
            ],
            72,
            280,
        )
        for way, height in (
            ("top", lambda n: 0),
            ("middle", lambda n: 6 * (n - 1)),
            ("bottom", lambda n: 12 * (n - 1)),
        ):
            page = [(72, 640, 10, "Trial"), (160, 640, 10, "Who took part"), (330, 640, 10, "Gain")]
            for n, (who, cell, gain) in enumerate(words):
                y = 610 - 42 * n
                page += [
                    (72, y - height(len(cell)), 10, who),
                    *((160, y - 12 * k, 10, part) for k, part in enumerate(cell)),
                    (336, y - height(len(cell)), 10, gain),
                ]
            reading = documents.read("a.pdf", make_pdf([[*page, *listed]]))
            self.assertEqual(
                [(reading.text[a:b], said) for a, (b, said) in reading.rows.items()][-3:],
                [(f"{who} | {' '.join(cell)} | {gain}", "Trial | Who took part | Gain") for who, cell, gain in words],
                way,
            )
        lines = column(
            [
                "The first line of the text stands here, and it is long",
                "and so is the second one, which nobody has to read, and",
                "the third one, which is as long as they are, and then",
                "the last one says that it ends.",
            ],
            72,
            700,
        )
        numbered = [*lines, *((560, line[1], 10, str(n + 7)) for n, line in enumerate(lines))]
        # these count the lines
        self.assertEqual(documents.read("a.pdf", make_pdf([numbered])).text, " ".join(line[3] for line in lines))

    def test_what_is_no_table(self):
        """Two columns of text, points of a list and formulas with their numbers stand apart as well."""
        left = [
            "The nurses called every family twice a year and",
            "wrote down what they had heard there, and it was",
            "read aloud in the evening, so that nobody in the",
            "town was asked to pay for it.",
        ]
        right = [
            "Those who slept well regained their words sooner,",
            "and they kept them for a year or even for longer",
            "than that, as the doctors of the three towns say",
            "in the letters that they wrote.",
        ]
        side_by_side = [
            line for n in range(4) for line in ((72, 700 - 12 * n, 10, left[n]), (320, 700 - 12 * n, 10, right[n]))
        ]
        points = [
            line
            for n, said in enumerate(["walls stop the light,", "holes let it through."])
            for line in ((72, 600 - 14 * n, 10, "\u2022"), (90, 600 - 14 * n, 10, said))
        ]
        formulas = [
            line
            for n in range(2)
            for line in ((200, 520 - 20 * n, 10, "x = a + b"), (500, 520 - 20 * n, 10, f"({n + 1})"))
        ]
        reading = documents.read("a.pdf", make_pdf([[*side_by_side, *points, *formulas]]))
        self.assertEqual(reading.rows, {})
        self.assertIn("\u2022 walls stop the light,\n", reading.text)

    def test_the_ligatures_of_old_latex(self):
        """Fonts that are pictures of letters: the file has codes there that no other file uses."""
        page = column(["About a \x1cfth of the e\x1bort was \x10wasted\x11 on pages 5\x159."], 72, 700)
        self.assertEqual(
            documents.read("a.pdf", make_pdf([page])).text,
            "About a fifth of the effort was \u201cwasted\u201d on pages 5\u20139.",
        )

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
            documents.read("a.pdf", make_pdf([page])).text,
            "We thank Nuñez and Addison-Wesley for the dx^2 = 4 and the ds^2 /2, and wellknown others.[3] It is big.",
        )

    def test_an_accent_before_its_letter(self):
        """An i without its dot waits for the accent that stands before it, "Quist\u00b4ı"; an apostrophe that somebody
        has typed so stays."""
        for said, read in (("Quist\u00b4ı", "Quistí"), ("Roe\u00b4s", "Roe\u00b4s"), ("kırmızı", "kırmızı")):
            line = [documents.Char(letter, 10.0, 300.0, 72.0 + 6 * n, 77.0 + 6 * n, n) for n, letter in enumerate(said)]
            self.assertEqual("".join(c.text for c in documents.accented(line)), read)
        # a hook under the letter behind it, written as the one that belongs to a letter or as a sign of its own
        for mark in ("\u0328", "\u02db"):
            line = [
                documents.Char(letter, 10.0, 300.0, left, left + 5, place)
                for letter, left, place in (
                    ("Z", 72.0, 0),
                    (" ", 78.0, documents.NOWHERE),
                    (mark, 78.0, 1),
                    ("a", 78.0, 2),
                    ("b", 84.0, 3),
                )
            ]
            self.assertEqual("".join(c.text for c in documents.accented(line)), "Ząb", ascii(mark))

    def test_entries_that_stand_apart(self):
        """A list without numbers, initials before the names, the year at the end: an entry begins after a wider space."""
        entries = [
            (
                "A. B. Smith, C. Roe, and D. E. Poe. Aspirin after a stroke, seen from the town where the",
                "trial of the first year was held. Lancet, 5:1-9, 2010.",
            ),
            ("C. Roe. Walking.", "NIPS, 2011."),
            (
                "F. Lee and G. Kim. The nurses of the trial and the families that they called up twice in a",
                "Brain, 7(1), 2012.",
            ),
            ("H. Poe. Sleep.", "2013."),
            ("K. Zola. Soil and", "barley in the north. Agronomy, 2014."),
        ]
        lines, y = [(60, 740, 12, "It helps (Smith et al., 2010)."), (60, 700, 12, "References")], 670.0
        for first, second in entries:
            lines += [(60, y, 10, first), (74, y - 12, 10, second)]
            y -= 32
        reading = documents.read("a.pdf", make_pdf([lines]))
        self.assertEqual(
            reading.text.split("References\n")[1].strip().split("\n"),
            [f"{first} {second}" for first, second in entries],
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
            documents.read("a.pdf", make_pdf([lines])).text.split("\n"),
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
            documents.read("a.pdf", make_pdf([lines])).text.split("\n")[0],
            "The winters of the north are long and hard (Abs, Berg, & Poe, 2010) and nobody who was asked there "
            "knew why (for once).",
        )

    def test_a_list_that_a_figure_interrupts(self):
        """A figure or a table at the head of a page stands after the list, whose entries go on: by their numbers, or by
        the way they are set where they have none. An appendix after the list ends it."""
        body = column(
            ["Walking helps after a stroke, as many people say who", "have tried it in the towns of the north [2, 4]."],
            72,
            740,
        )
        figure = [
            *column(["Lyon", "Turin"], 90, 740, 6.0),
            *column(["Figure 5: How people walk in the towns, and what they say of it."], 72, 700, 9.0),
        ]
        one = [
            *body,
            (72, 690, 12, "References"),
            *column(
                [
                    "[1] Roe A. Barley. Agronomy 2001;1:1-9.",
                    "[2] Poe B. Walking after a stroke, in the towns and in",
                    ">the villages of the north, where the winter is",
                ],
                72,
                670,
                8.0,
            ),
        ]
        two = [
            *figure,
            *column(
                [
                    ">long and dark. Lancet 2003;8:20-31.",
                    "[3] Lee C. Oats. Lancet 2004;3:1-9.",
                    "[4] Kim D. Rye. Lancet 2005;4:1-9.",
                ],
                72,
                670,
                8.0,
            ),
            *column(
                [
                    "Table 3: The towns.",
                    "Appendix A",
                    "1. We asked everybody in Lyon.",
                    "2. We asked everybody in Turin.",
                ],
                72,
                560,
                8.0,
            ),
        ]
        parsed = citations.parse(documents.read("figure.pdf", make_pdf([one, two])))
        self.assertEqual([one["label"] for one in parsed["sources"]], ["1", "2", "3", "4"])
        self.assertEqual(
            parsed["sources"][1]["text"],
            "Poe B. Walking after a stroke, in the towns and in the villages of the north, where the winter is "
            "long and dark. Lancet 2003;8:20-31.",
        )
        self.assertEqual([one["found"] for one in parsed["cites"]], [[1], [3]])
        names = [
            "Anna Roe and Bob Poe. Barley grows badly on the acid",
            ">soils of the north. Agronomy, 1:1-9, 2001.",
            "Carl Lee and Dora Kim. Walking after a stroke, in the",
            ">towns of the north. Lancet, 2:1-9, 2003.",
        ]
        more = [
            line.replace("Anna Roe", who).replace("Carl Lee", whom).replace("2001", year)
            for who, whom, year in (("Eve Fox", "Gus Hill", "2004"), ("Ida Jones", "Ken Long", "2005"))
            for line in names
        ]
        one = [
            *column(
                [
                    "Walking helps after a stroke (Lee and Kim, 2003; Hill",
                    "and Kim, 2003). Barley does not (Jones and Poe, 2005).",
                ],
                72,
                740,
            ),
            (72, 690, 12, "References"),
            *column(names, 72, 670, 9.0),
        ]
        for head in (figure, [(72, 750, 10, "12 References")]):  # a running title is no new list
            parsed = citations.parse(documents.read("names.pdf", make_pdf([one, [*head, *column(more, 72, 670, 9.0)]])))
            self.assertEqual(
                [one["text"][:9] for one in parsed["sources"]],
                ["Anna Roe ", "Carl Lee ", "Eve Fox a", "Gus Hill ", "Ida Jones", "Ken Long "],
            )
            self.assertEqual([one["found"] for one in parsed["cites"]], [[1], [3], [4]])
        about = [
            line
            for name in ("MMLU", "ASDiv", "AQuA", "CSQA")
            for line in (
                f"{name} (Roe et al., 2020) is a set of questions, which",
                ">we have asked in Lyon (Poe, 2001).",
            )
        ]
        parsed = citations.parse(
            documents.read(
                "appendix.pdf",
                make_pdf(
                    [[*one, *column(more, 72, 622, 9.0)], [(72, 740, 12, "A  Data sets"), *column(about, 72, 700, 9.0)]]
                ),
            )
        )
        # an appendix that cites is no list
        self.assertEqual(
            [one["text"][:9] for one in parsed["sources"] if one["listed"]][1:],
            ["Carl Lee ", "Eve Fox a", "Gus Hill ", "Ida Jones", "Ken Long "],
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
        reading = documents.read("heads.pdf", make_pdf(pages))
        self.assertEqual(
            [one["text"] for one in citations.parse(reading)["sources"]][1],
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
        self.assertEqual(documents.read("table.pdf", table).text.count("Boat and harbour"), 3)

    def test_addresses_behind_a_list(self):
        """Mathematicians print where they work behind the references, in letters as large and lines as far apart: that
        is no part of the last one."""
        listed = [
            (72, 300, 12, "References"),
            *column(
                [
                    "[1] A. Roe, On boats, J. Ponds 5 (2010), 1-9.",
                    "[2] B. Quist, On the lakes of the north and the people who",
                    ">live on them, J. Ponds 7 (2012), 10-19.",
                ],
                72,
                280,
            ),
        ]
        towns = [
            (84, 238, 10, "School of Ponds, University of the North, Harbour Road 5, 12345"),
            (72, 226, 10, "Lakeside, Northland"),
            (84, 214, 10, "Email address: roe@ponds.example"),
        ]
        body = column(
            [
                "Boats stay in the harbour in winter [1], and so do the",
                "people who live on them, as everybody knows there [2].",
            ],
            72,
            700,
        )
        for pages in (
            [[*body, *listed, *towns]],
            [[*body, *listed], [(x, y + 480, size, said) for x, y, size, said in towns]],
        ):
            parsed = citations.parse(documents.read("towns.pdf", make_pdf(pages)))
            self.assertEqual(
                [one["text"] for one in parsed["sources"]],
                [
                    "A. Roe, On boats, J. Ponds 5 (2010), 1-9.",
                    "B. Quist, On the lakes of the north and the people who live on them, J. Ponds 7 (2012), 10-19.",
                ],
            )

    def test_what_stands_close_to_a_list(self):
        """The first entry right under a large heading; a footnote below the list, in smaller letters; an appendix set
        closer than the list; and a digit that is a character of its own, which is no number of a line."""
        lines = column(
            [
                "Walking helps after a stroke [2]. There were as many as",
                "10\u00b2   people who said so in the towns of the north.",
            ],
            72,
            740,
        )
        close = [
            *lines,
            (72, 690, 12, "8. REFERENCES"),
            *column(
                [
                    "[1] Roe A. Barley. Agronomy 2001;1:1-9.",
                    "[2] Poe B. Walking. Lancet 2003;8:20-31.",
                    "[3] Lee C. Oats. Lancet 2004;3:1-9.",
                ],
                76,
                684,
                8.0,
            ),
            *column(["^{7} The towns were Lyon and Turin."], 72, 60, 6.5),
        ]
        parsed = citations.parse(documents.read("close.pdf", make_pdf([close])))
        self.assertEqual(
            ([one["text"] for one in parsed["sources"]], parsed["cites"][0]["found"]),
            (
                [
                    "Roe A. Barley. Agronomy 2001;1:1-9.",
                    "Poe B. Walking. Lancet 2003;8:20-31.",
                    "Lee C. Oats. Lancet 2004;3:1-9.",
                ],
                [1],
            ),
        )
        entries = [
            (72, 670 - 34 * n - 11 * k, 9.0, line)
            for n in range(9)
            for k, line in enumerate(
                (
                    f"Roe{n}, Anna, Poe, Bob, and Lee, Carl. The barley of the north, a study of",
                    "Lyon, Turin and what the people of the towns say. Agronomy, 1:1-9, 2001.",
                )
            )
        ]
        appendix = column(
            [f"{n} times we asked everybody in Lyon what they eat." for n in range(40)], 72, 740, 10.0, 7.0
        )
        parsed = citations.parse(
            documents.read("apart.pdf", make_pdf([[*lines, (72, 690, 12, "References"), *entries], appendix]))
        )
        self.assertEqual(
            [one["text"][:12] for one in parsed["sources"] if one["listed"]], [f"Roe{n}, Anna, "[:12] for n in range(9)]
        )

    def test_a_list_is_judged_by_its_own_lines(self):
        """What follows it, an appendix in the same letters whose lines stand closer, tells nothing of where its entries
        begin."""
        entries = [
            line
            for n in range(9)
            for line in (
                f"Anna Roe and Bob Poe. Barley number {n} grows badly on the acid soils of the north,",
                ">where the winter is long and the summer is short. Agronomy, 1:1-9, 2001.",
            )
        ]
        listed = [
            (x, 670 - 30 * (n // 2) - 13 * (n % 2), 9.0, line)
            for n, (x, _, _, line) in enumerate(column(entries, 72, 670, 9.0))
        ]
        appendix = column(
            [
                "Appendix",
                *(f"In the town number {n} we asked everybody what they eat, and wrote it down." for n in range(60)),
            ],
            72,
            740,
            9.0,
            10.0,
        )
        parsed = citations.parse(
            documents.read(
                "a.pdf",
                make_pdf(
                    [
                        [
                            (72, 740, 9, "Barley does not grow (Roe and Poe, 2001)."),
                            (72, 690, 12, "References"),
                            *listed,
                        ],
                        appendix,
                    ]
                ),
            )
        )
        self.assertEqual(
            [one["text"] for one in parsed["sources"] if one["listed"]],
            [f"{one} {other[1:]}" for one, other in zip(entries[::2], entries[1::2])],
        )

    def test_a_list_of_numbers(self):
        """Only the next number begins an entry: not the journal at the beginning of a line, nor the number of a series,
        "(3) 13", though it is the next one. A title may be set in larger letters than the names."""
        listed = [
            "[1] Roe A, Poe B. Barley and oats on the acid soils of the north, a study of twelve towns.",
            ">Econometrica 68, 1281-1292 (2000).",
            "[2] Poe B. Walking after a stroke, in the towns and in the villages. Arch. Math.",
            ">(3) 13 (1908), 305-312.",
            "[3] Lee C. Rye and its enemies in the north, seen from the town where it is sold. Phys. Rev.",
            ">Lett. 105, 040503 (2010).",
            "[4] Kim D. Oats. Lancet 2005;4:1-9.",
        ]
        for sizes in ([9.0] * 7, [9.0, 9.0, 10.0, 9.0, 9.0, 10.0, 9.0]):
            lines = [(x, y, size, line) for (x, y, _, line), size in zip(column(listed, 72, 670, 9.0), sizes)]
            parsed = citations.parse(
                documents.read(
                    "a.pdf",
                    make_pdf([[(72, 740, 9, "Barley does not grow [1, 3]."), (72, 690, 12, "References"), *lines]]),
                )
            )
            self.assertEqual(
                [one["text"] for one in parsed["sources"]],
                [*(f"{one[4:]} {other[1:]}" for one, other in zip(listed[:6:2], listed[1::2])), listed[6][4:]],
            )

    def test_what_ends_a_list(self):
        """The heading of an appendix in small capitals, or an address far below the last entry."""
        listed = [
            "[1] Roe A. Barley. Agronomy 2001;1:1-9.",
            "[2] Poe B. Walking. Lancet 2003;8:20-31.",
            "[3] Lee C. Rye. Lancet 2004;3:1-9.",
            "[4] Kim D. Oats. Lancet 2005;4:1-9.",
        ]
        for more in (
            [(72, 610, 9.0, "A PROOFS"), (72, 598, 9.0, "We have proved that barley grows.")],
            [(72, 600, 9.0, "Department of Barley, University of the North"), (72, 588, 9.0, "roe@barley.example")],
        ):
            parsed = citations.parse(
                documents.read(
                    "a.pdf",
                    make_pdf(
                        [
                            [
                                (72, 740, 9, "Barley does not grow [1, 3]."),
                                (72, 690, 12, "References"),
                                *column(listed, 72, 670, 9.0),
                                *more,
                            ]
                        ]
                    ),
                )
            )
            self.assertEqual([one["text"] for one in parsed["sources"]][-1], "Kim D. Oats. Lancet 2005;4:1-9.")

    def test_entries_parted_by_nothing_but_space(self):
        """No line moved, every line full: the space between them alone tells."""
        entries = [
            (
                "Smith and Roe. Aspirin after a stroke, seen from the town where the first trial of all was held, a",
                "longer view of what the families said and ate in all the years, the Lancet and its supplement, 2010",
            ),
            (
                "Roe and Poe. The nurses of the trial and the families that they called up twice a year, and what they",
                "were told when they did so in the winter and in the summer, Brain and its supplement, volume 7, 2012",
            ),
            (
                "Lee and Kim. Soil and barley in the north of the country, where the winter is long and the summer is",
                "short, and what grows there all the same, from the Agronomy and its supplement, volume 3, 2014, 2015",
            ),
            (
                "Zola and Kim. Sleep and what it does to those who sleep, seen from the bed and from the chair by it,",
                "in two small towns, with a view of the river, in Sleep and its supplement, volume 5, pages 1-9, 2016",
            ),
        ]
        lines, y = [(60, 740, 12, "References")], 710.0
        for first, second in entries:
            lines += [(60, y, 10, first), (60, y - 12, 10, second)]
            y -= 32
        self.assertEqual(
            documents.read("a.pdf", make_pdf([lines])).text.split("References\n")[1].strip().split("\n"),
            [f"{first} {second}" for first, second in entries],
        )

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
            parsed = citations.parse(documents.read("a.pdf", make_pdf(pages)))
            self.assertEqual(
                [one["text"] for one in parsed["sources"] if one["listed"]],
                [f"{one} {other[1:]}" for one, other in zip(listed[::2], listed[1::2])],
                first,
            )

    def test_the_list_of_a_supplement(self):
        """It has a heading of its own, which says whose list it is."""
        first, second = (
            [
                "[1] Roe A. Barley. Agronomy 2001;1:1-9.",
                "[2] Poe B. Walking. Lancet 2003;8:20-31.",
                "[3] Lee C. Rye. Lancet 2004;3:1-9.",
            ],
            ["Fox E. Oats. Lancet 2005;4:1-9.", "Hill G. Moss. Reeds 2006;7:3-8.", "Jones I. Hay. Reeds 2007;8:1-2."],
        )
        for heading in ("References \u2013 Supplementary", "Supplementary References", "References for the Appendix"):
            pages = [
                [
                    (72, 740, 9, "Barley does not grow [1, 3]."),
                    (72, 690, 12, "References"),
                    *column(first, 72, 670, 9.0),
                ],
                [
                    (72, 740, 12, "Supplement"),
                    (72, 720, 9, "Moss does (Hill, 2006)."),
                    (72, 690, 12, heading),
                    *column(second, 72, 670, 9.0),
                ],
            ]
            self.assertEqual(
                [one["text"][:4] for one in citations.parse(documents.read("a.pdf", make_pdf(pages)))["sources"]],
                ["Roe ", "Poe ", "Lee ", "Fox ", "Hill", "Jone"],
                heading,
            )

    def test_a_pdf_in_two_columns(self):
        reading = documents.read("article.pdf", ARTICLE)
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
        reading = documents.read("article.pdf", ARTICLE)
        start = reading.text.index("The air holds")
        found = reading.rectangles(start, reading.text.index("Telemundo") - 1)
        self.assertEqual([r[0] for r in found], [0, 0, 0])
        for (_, left, top, right, bottom), (x, y) in zip(found, ((None, 676), (54, 664), (320, 700))):
            if x is not None:
                self.assertAlmostEqual(left, x / 612, places=2)
            self.assertAlmostEqual(bottom, 1 - (y - 2.2) / 792, delta=0.002)  # a lowered 2 reaches below its line
            self.assertAlmostEqual(bottom - top, 10 / 792, delta=0.002)
        self.assertGreater(found[0][1], 0.3)  # it begins in the middle of a line
        turned = documents.read(
            "t.pdf", make_pdf([[(100, 700, 10, "A page that is shown turned by a quarter.")]], rotate=90)
        )
        ((_, left, top, right, bottom),) = turned.rectangles(0, len(turned.text))
        self.assertGreater(bottom - top, 10 * (right - left))  # the line runs down the page as it is shown
        self.assertEqual(reading.page_of(reading.text.index("Roman")), 1)

    def test_letters_of_mathematics_and_other_characters_in_two_halves(self):
        """A PDF holds a mathematical letter or an emoji as a character beyond Unicode's first plane, and PDFium gives
        it in two halves: they are one character again, a mathematical letter is the plain one, a raised number after it
        is a power and no source, and half a character alone is replaced."""
        pdf = make_pdf(
            [
                column(
                    [
                        "We show that the class ~{P} differs from ~{NP} on a row of",
                        "~{n} lamps.^{1} The bound ~{n}^{2} holds, and a sentence ends well~{!} Half",
                        "a letter~{?} stands in this one.",
                    ],
                    54,
                    700,
                )
                + TWO_ENTRIES
            ]
        )
        self.assertEqual(
            documents.read("lamps.pdf", pdf).text.split("\n")[0],
            "We show that the class P differs from NP on a row of n lamps.[1] The bound n^2 holds, and a "
            "sentence ends well\U0001f600 Half a letter\ufffd stands in this one.",
        )

    def test_a_power_is_not_the_number_of_a_source(self):
        pdf = make_pdf(
            [
                column(
                    [
                        "The search took 10^{9} steps on an area of 4 cm^{2}, for n^{2} and (n - 1)^{2} squares,",
                        "at a rate of 10^{-9} a step, as was shown.^{2} Smith (2019)^{1} agrees with the tissue^{1,2}",
                        "data of that year.",
                    ],
                    54,
                    700,
                )
                + TWO_ENTRIES
            ]
        )
        self.assertEqual(
            documents.read("powers.pdf", pdf).text.split("\n")[0],
            "The search took 10^9 steps on an area of 4 cm^2, for n^2 and (n - 1)^2 squares, at a rate of "
            "10^-9 a step, as was shown.[2] Smith (2019)[1] agrees with the tissue[1,2] data of that year.",
        )
        self.assertEqual([entries for _, entries in cited("p.pdf", pdf)], [["Roe"], ["Doe", "Roe"]])
        for before, text, written in (
            ("2.03 \u00b7 10", "9", "^9"),
            ("of side n", "2", "^2"),
            ("T(n", "2", "^2"),
            ("4 cm", "2", "^2"),
            ("the class \U0001d441\U0001d443", "2", "^2"),
            ("(n \u2212 1)", "2", "^2"),
            ("|x|", "2", "^2"),
            ("kg", "\u22121", "^-1"),
            ("a board of 10", "5", "^5"),
            ("the node x1", "2", "^2"),
            ("12.5", "3", "^3"),
            ("a grid of 2048", "2", "^2"),
            ("COVID-19", "3", "[3]"),
            ("SARS-CoV-2", "4", "[4]"),
            ("in 2021", "2", "[2]"),
            ("(2019\u20132021", "7", "[7]"),
            ("since the 1990s", "5", "[5]"),
            ("an HDF5", "11", "[11]"),
            ("such as CP2K", "21", "[21]"),
            ("Tool v1.8.2", "12", "[12]"),
            ("Tool v2.0", "2", "[2]"),
            ("learning (RL)", "8", "[8]"),
            ("the code tiller_n", "6", "[6]"),
            ("the method of Eaton\u2019s", "4", "[4]"),
            ("the node x_n", "2", "^2"),
            ("the strain (H1N1)", "9", "[9]"),
            ("a dose of 10", "5\u20136", "^(5-6)"),
            ("up to 10", "4\u22125", "^(4-5)"),
            ("the strain H10", "5\u20136", "[5\u20136]"),
            ("since 2010", "5\u20136", "[5\u20136]"),
            ("in the tissue", "1\u22123", "[1\u22123]"),
            ("in the tissue", "18", "[18]"),
            ("the next day.", "12,13", "[12,13]"),
            ("Smith (2019)", "1", "[1]"),
            ("(see below)", "3", "[3]"),
            ("the dose ", "2", "[2]"),
            ("of side n", "2,3", "[2,3]"),
            ("The 19", "th", "th"),
            ("", "1", "[1]"),
            ("8", "n", "^n"),
            ("2", "n\u22121", "^(n-1)"),
            ("n", "1/2", "^(1/2)"),
            ("A", "T", "^T"),
            ("Roe", "n", "n"),
            ("12.40", "a", "a"),
            ("the 2", "nd", "nd"),
        ):
            self.assertEqual(documents.raised(before, text), written, (before, text))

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
            documents.read("m.pdf", apart).text.split("\n"),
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
                    documents.read("m.pdf", pdf).text,
                    r"\b(?:%s)\b" % "|".join(map(str, numbers)),
                    (at, start, step, own),
                )
                self.assertEqual(
                    [entries for _, entries in cited("m.pdf", pdf)], [["Ric"], ["J. "]], (at, start, step, own)
                )

    def test_the_small_digits_of_formulas(self):
        """Word's font of formulas has raised and lowered digits, which its files call letters of Oriya: "H2O" had one
        of them in its middle. Where somebody writes Oriya they are letters."""

        def page(text):
            return documents.read(
                "m.pdf", make_pdf([column([text, "The boats of the ponds are made of it."], 72, 700)])
            ).text

        self.assertIn("ice of H2O in ponds", page("ice of H~{2}O in ponds"))
        self.assertIn("ice \u0b05 of H\u0b36O in ponds", page("ice ~{a} of H~{2}O in ponds"))

    def test_a_number_that_ends_the_line_above(self):
        """The page of a reference stands on a line of its own where the one above it was full: no number of a page, and
        none of the margin, though it stands alone as they do."""
        entries = [
            "Roe, A., Fox, B., & Lee, C. 2009, Ponds of the North and of the South, 704,",
            ">1387",
            "Smith, J., Doe, K., & Poe, E. 2010, Ponds of the North and of the South, 65,",
            ">9",
            "Taylor, V., & Quist, P. 2011, Ponds of the North and of the South, 81, 12-",
            ">17",
            "Vogel, T., & Brandt, Y. 2011, Ponds of the North, doi:10.1000/pond-",
            ">51557",
            "Xu, O. 2012, The boats of the lake (Oslo: Pond Press)",
        ]
        pdf = make_pdf(
            [
                column(
                    ["The lake is deep (Roe et al. 2009; Smith et al. 2010; Xu 2012).", "", "References", "", *entries],
                    72,
                    700,
                )
                + [(300, 640, 10, "1"), (300, 40, 10, "1")]
            ]
        )
        text = documents.read("m.pdf", pdf).text
        self.assertEqual(
            [one for one in ("704, 1387", "65, 9", "12-17", "South, 81", "10.1000/pond-51557\n") if one not in text],
            [],
            text,
        )
        self.assertNotRegex(text, r"(?m)^1$")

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
        reading = documents.read("m.pdf", pdf)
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
        reading = documents.read(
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
            reading = documents.read("m.pdf", make_pdf([column(text, 72, 720, 11, 14) + column(foot, 72, 100, 8, 10)]))
            self.assertEqual([label for _, _, label, _ in reading.notes], want, foot)

    def test_links(self):
        """Where a link of the file stands in the text, and where it leads."""
        pages = [
            column(["Aspirin lowers the risk of stroke [1], and bleeding is", "described on this page."], 54, 700),
            TWO_ENTRIES,
        ]
        plain, links = documents.read("m.pdf", make_pdf(pages)), []
        for words, where in (("1", (1, 54, 628)), ("this page", "https://example.org/a")):
            ((_, left, top, right, bottom),) = plain.rectangles(
                plain.text.index(words), plain.text.index(words) + len(words)
            )
            links.append((0, (left * 612, (1 - bottom) * 792, right * 612, (1 - top) * 792), where))
        reading = documents.read("m.pdf", make_pdf(pages, links=links))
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
            reading = documents.read(
                "m.pdf", make_pdf([page], links=[(0, (54, 685, 172, top), "https://example.org/a")])
            )
            self.assertEqual([reading.text[a:b] for a, b, _ in reading.links], ["it was, before Moor, 2009,"], top)

    def test_a_picture_of_a_page(self):
        png = documents.picture(ARTICLE, 1, 306)
        self.assertEqual((png[:8], struct.unpack(">II", png[16:24])), (b"\x89PNG\r\n\x1a\n", (306, 396)))
        at = png.index(b"IDAT")
        rows = zlib.decompress(png[at + 4 : at + 4 + struct.unpack(">I", png[at - 4 : at])[0]])
        self.assertEqual(len(rows), 396 * (1 + 3 * 306))
        self.assertTrue(min(rows) < 80 < max(rows))  # ink on paper


class WordTests(unittest.TestCase):
    def test_text(self):
        body = (
            paragraph("Soul Food was directed by George Tillman Jr.", run("3,4", True), " It drew on ", "his family.")
            + paragraph("The 19", run("th", True), " century.", "<w:r><w:tab/><w:t>After a tab.</w:t></w:r>")
            + paragraph(
                "A board of 10",
                run("9", True),
                " squares, of side n",
                run("2", True),
                ", at 10",
                run("\u22129", True),
                " a step.\u00b2",
            )
        )
        reading = documents.read("a.docx", docx(body))
        self.assertEqual(
            reading.text,
            "Soul Food was directed by George Tillman Jr.[3,4] It drew on his family.\n"
            "The 19th century.\tAfter a tab.\nA board of 10^9 squares, of side n^2, at 10^-9 a step.[2]",
        )
        self.assertEqual([reading.text[a:b] for a, b in reading.raised], ["[3,4]", "[2]"])

    def test_a_list_whose_numbers_word_counts(self):
        entries = [
            "Doe J. Aspirin and stroke. A trial in 2001.",
            "Roe A, Poe B. Bleeding. A trial in 2002.",
            "Lee C. Cancer. A trial in 2003.",
        ]
        in_list = '<w:numPr><w:ilvl w:val="0"/><w:numId w:val="%d"/></w:numPr>'
        numbering = "".join(
            f'<w:abstractNum w:abstractNumId="{i}"><w:lvl w:ilvl="0"><w:start w:val="1"/><w:numFmt w:val="{form}"/></w:lvl>'
            f"</w:abstractNum>"
            for i, form in ((0, "decimal"), (1, "bullet"))
        )
        numbering += "".join(f'<w:num w:numId="{i + 1}"><w:abstractNumId w:val="{i}"/></w:num>' for i in (0, 1))
        styles = f'<w:style w:type="paragraph" w:styleId="Source"><w:pPr>{in_list % 1}</w:pPr></w:style>'
        start = paragraph("Aspirin lowers the risk [1]. Bleeding is more common [2, 3].") + paragraph("References")
        for properties in (in_list % 1, '<w:pStyle w:val="Source"/>'):
            data = docx(
                start + "".join(paragraph(entry, properties=properties) for entry in entries),
                numbering=numbering,
                styles=styles,
            )
            self.assertEqual([found for _, found in cited("m.docx", data)], [["Doe"], ["Roe", "Lee"]], properties)
        bullets = docx(
            paragraph("One.", properties=in_list % 1)
            + paragraph("References")
            + paragraph("Doe J. 2001.", properties=in_list % 2),
            numbering=numbering,
        )
        self.assertEqual(documents.read("m.docx", bullets).text, "One.\nReferences\nDoe J. 2001.")

    def test_a_table(self):
        def cell(*inside):
            return "<w:tc>" + "".join(paragraph(one) for one in inside) + "</w:tc>"

        rows = [["Work", "Patients"], ["Peto [1]", "Twelve towns"], ["Doe [2]", "Older patients"]]
        body = (
            paragraph("Before the table.")
            + "<w:tbl>"
            + "".join("<w:tr>" + "".join(cell(one) for one in row) + "</w:tr>" for row in rows[:2])
            + "<w:tr>"
            + cell("Doe [2]")
            + cell("Older patients", "in two towns")
            + "</w:tr></w:tbl>"
            + paragraph("After it.")
        )
        reading = documents.read("a.docx", docx(body))
        self.assertEqual(
            reading.text,
            "Before the table.\nWork | Patients\nPeto [1] | Twelve towns\nDoe [2] "
            "| Older patients in two towns\nAfter it.",
        )
        self.assertEqual(
            [(reading.text[a:b], said) for a, (b, said) in reading.rows.items()],
            [
                ("Work | Patients", ""),
                ("Peto [1] | Twelve towns", "Work | Patients"),
                ("Doe [2] | Older patients in two towns", "Work | Patients"),
            ],
        )
        frame = documents.read("a.docx", docx("<w:tbl><w:tr>" + cell("A box around text.") + "</w:tr></w:tbl>"))
        self.assertEqual((frame.text, frame.rows), ("A box around text.", {}))

    def test_notes(self):
        mark = '<w:r><w:%sReference w:id="%d"/></w:r>'
        notes = (
            '<w:footnote w:id="0"/><w:footnote w:id="2">'
            + paragraph("<w:r><w:footnoteRef/></w:r>", " Doe J. Aspirin and stroke. Lancet 2001.")
            + "</w:footnote>"
        )
        end = '<w:endnote w:id="5">' + paragraph("Roe A. Bleeding.") + paragraph("BMJ 2002.") + "</w:endnote>"
        reading = documents.read(
            "m.docx",
            docx(
                paragraph("It lowers the risk.", mark % ("footnote", 2), " It bleeds.", mark % ("endnote", 5)),
                footnotes=notes,
                endnotes=end,
            ),
        )
        self.assertEqual(reading.text[: reading.end], "It lowers the risk.[1] It bleeds.[1]")
        self.assertEqual(
            [(reading.text[a:b], reading.text[slice(*reading.notes[n][:2])].strip()) for a, b, n in reading.marks],
            [("[1]", "Doe J. Aspirin and stroke. Lancet 2001."), ("[1]", "Roe A. Bleeding. BMJ 2002.")],
        )

    def test_what_reference_managers_write(self):
        """Zotero, Mendeley (its fields and its newer boxes) and EndNote (its record in the field, or packed beside it)."""
        item = {
            "itemData": {
                "title": "Aspirin <i>and</i> stroke",
                "author": [{"family": "Doe", "given": "Jane"}],
                "issued": {"date-parts": [["2001", 5]]},
                "container-title": "Lancet",
                "volume": 5,
                "page": "1-9",
                "DOI": "10.1000/ONE",
            },
            "locator": "7",
        }
        zotero = "ADDIN ZOTERO_ITEM CSL_CITATION " + json.dumps({"citationItems": [item]})
        record = (
            "<EndNote><Cite><Pages>7</Pages><record><contributors><authors><author>Doe, "
            "Jane</author></authors></contributors><titles><title>"
            "<style>Aspirin and stroke</style></title><secondary-title>Lancet</secondary-title></titles><pages>1-"
            "9</pages><volume>5</volume>"
            "<dates><year>2001</year></dates><electronic-resource-num>10.1000/one</electronic-resource-num></reco"
            "rd></Cite></EndNote>"
        )
        packed = base64.b64encode(record.encode()).decode()
        nested = (
            '<w:r><w:fldChar w:fldCharType="begin"/></w:r><w:r><w:instrText> ADDIN EN.CITE </w:instrText></w:r>'
            f'<w:r><w:fldChar w:fldCharType="begin"><w:fldData>{packed[:50]}\n{packed[50:]}</w:fldData></w:fldChar></w:r>'
            '<w:r><w:instrText> ADDIN EN.CITE.DATA </w:instrText></w:r><w:r><w:fldChar w:fldCharType="end"/></w:r>'
            '<w:r><w:fldChar w:fldCharType="separate"/></w:r>'
            + run("(Doe, 2001)")
            + '<w:r><w:fldChar w:fldCharType="end"/></w:r>'
        )
        box = (
            '<w:sdt><w:sdtPr><w:tag w:val="MENDELEY_CITATION_v3_'
            + base64.b64encode(json.dumps({"citationItems": [item]}).encode()).decode()
            + '"/></w:sdtPr><w:sdtContent>'
            + run("(Doe, 2001)")
            + "</w:sdtContent></w:sdt>"
        )
        for name, inside in {
            "Zotero": field(zotero, "(Doe, 2001)"),
            "Mendeley": field("ADDIN CSL_CITATION " + json.dumps({"citationItems": [item]}), "(Doe, 2001)"),
            "Mendeley's box": box,
            "EndNote": field(" ADDIN EN.CITE " + record, "(Doe, 2001)"),
            "EndNote, packed": nested,
        }.items():
            reading = documents.read("m.docx", docx(paragraph("It lowers the risk ", inside, ".")))
            self.assertEqual(reading.text, "It lowers the risk (Doe, 2001).", name)
            ((a, b, sources),) = reading.links
            self.assertEqual((reading.text[a:b], len(sources)), ("(Doe, 2001)", 1), name)
            self.assertEqual(
                {k: sources[0][k] for k in ("title", "year", "doi", "page")},
                {"title": "Aspirin and stroke", "year": "2001", "doi": "10.1000/one", "page": "7"},
                name,
            )
            self.assertRegex(
                sources[0]["text"],
                r"^Doe,? J\w*\. Aspirin and stroke\. Lancet\. 2001;5:1-9\. doi:10\.1000/one\.$",
                name,
            )
        broken = documents.read(
            "m.docx",
            docx(paragraph("It lowers the risk ", field("ADDIN ZOTERO_ITEM CSL_CITATION {broken", "(Doe, 2001)"), ".")),
        )
        self.assertEqual((broken.text, broken.links), ("It lowers the risk (Doe, 2001).", []))

    def test_the_list_that_a_reference_manager_wrote_and_an_address(self):
        listed = (
            '<w:r><w:fldChar w:fldCharType="begin"/></w:r><w:r><w:instrText>ADDIN ZOTERO_BIBL {} '
            "CSL_BIBLIOGRAPHY</w:instrText></w:r>"
            '<w:r><w:fldChar w:fldCharType="separate"/></w:r>'
        )
        body = (
            paragraph(
                "It lowers the risk (Doe, 2001). It is on ",
                f'<w:hyperlink xmlns:r="x" r:id="a">{run("this page")}</w:hyperlink>'.replace('xmlns:r="x" ', ""),
                ".",
            )
            + paragraph(listed, "Doe J. Aspirin and stroke. Lancet 2001.")
            + paragraph("Roe A. Bleeding. BMJ 2002.", '<w:r><w:fldChar w:fldCharType="end"/></w:r>')
        )
        data = docx(body, rels='<Relationship Id="a" Target="https://example.org/a"/>')
        reading = documents.read("m.docx", data)
        self.assertEqual(
            reading.text[slice(*reading.listed)], "Doe J. Aspirin and stroke. Lancet 2001.\nRoe A. Bleeding. BMJ 2002."
        )
        self.assertEqual(
            [(reading.text[a:b], what) for a, b, what in reading.links], [("this page", "https://example.org/a")]
        )
        self.assertEqual([found for _, found in cited("m.docx", data)], [["Doe"], ["htt"]])


class JoinedTests(unittest.TestCase):
    def test_an_address_that_a_line_has_cut(self):
        """It goes on without a space, and with its hyphen; the sentence after an address does not."""
        for one, other, whole in (
            ("See https://doi.org/", "10.1000/xyz for it.", "See https://doi.org/10.1000/xyz for it."),
            ("https://example.org/some-", "path and more", "https://example.org/some-path and more"),
            ("doi:10.1007/978-3-", "540-1234", "doi:10.1007/978-3-540-1234"),
            ("www.example.org/a_", "b_c.html.", "www.example.org/a_b_c.html."),
            ("See https://example.org/", "Accessed in May.", "See https://example.org/ Accessed in May."),
            ("See https://example.org/", "in May.", "See https://example.org/ in May."),
            ("either/", "or2", "either/ or2"),
            ("an exam-", "ple", "an example"),
            ("doi:10.1016/j.po", "nd.2021.108171", "doi:10.1016/j.pond.2021.108171"),
            ("doi:10.1016/j.pond", ".2021.108171.", "doi:10.1016/j.pond.2021.108171."),
            ("doi:10.1016/j.pond.2021.108171", "in May.", "doi:10.1016/j.pond.2021.108171 in May."),
        ):
            text, at = documents.settled(
                *documents.joined((one, [0] * len(one)), (other, [0] * len(other))), Counter(), Counter()
            )
            self.assertEqual((text, len(at)), (whole, len(text)))

    def test_a_hyphen_at_the_end_of_a_line(self):
        """It stays where the document itself writes the word with it, inside its lines, and after a capital."""
        lines = [
            "This is a well-known rule, and the NP-",
            "complete case is no exam-",
            "ple of it. The well-",
            "known rule and the state of the",
            "art are one, in the long-term",
            "view and in the long-",
            "term plan. The nonlinear",
            "case, or non-",
            "linear as some say, is the last.",
        ]
        reading = documents.read("a.pdf", make_pdf([column(lines, 54, 730)]))
        self.assertEqual(
            reading.text,
            "This is a well-known rule, and the NP-complete case is no example of it. The well-known rule and "
            "the state of the art are one, "
            "in the long-term view and in the long-term plan. The nonlinear case, or nonlinear as some say, is "
            "the last.",
        )
        self.assertEqual(len(reading.at), len(reading.text))
        self.assertEqual(
            [
                len(reading.rectangles(reading.text.index(word), reading.text.index(word) + len(word)))
                for word in ("NP-complete", "example", "well-known")
            ],
            [2, 2, 1],
        )

    def test_a_hyphen_in_a_longer_word(self):
        """Beside another hyphen it is the word's own, unless the document writes the two parts as one elsewhere."""
        lines = [
            "The method is an individual-",
            "participant-data analysis of trials, step-by-",
            "step, for a town whose evi-",
            "dence-based rules say so. There is evidence, and the popu-",
            "lation knows of it. Break-",
            "fast is at eight.",
        ]
        reading = documents.read("a.pdf", make_pdf([column(lines, 54, 730)]))
        self.assertEqual(
            reading.text,
            "The method is an individual-participant-data analysis of trials, step-by-step, for a town whose "
            "evidence-based rules say so. There is evidence, and the "
            "population knows of it. Breakfast is at eight.",
        )
        self.assertEqual(len(reading.at), len(reading.text))
        # at the beginning of a paragraph
        self.assertEqual(
            documents.settled(f"Break{documents.MAYBE}fast", [0] * 10, Counter(), Counter())[0], "Breakfast"
        )


class OtherTests(unittest.TestCase):
    def test_text(self):
        self.assertEqual(
            documents.read("a.txt", "\ufeffParis is a city.\r\nSo is Kyiv.".encode("utf-8")).text,
            "Paris is a city.\nSo is Kyiv.",
        )
        cyrillic = "Київ є столицею України."
        self.assertEqual(documents.read("a.txt", cyrillic.encode("cp1251")).text, cyrillic)
        self.assertEqual(
            documents.read(
                "a.txt", "A caf\ufb01 of \ufb01ne co\ufb00ee.\u00b9\u00b2 On 5 cm\u00b2.".encode("utf-8")
            ).text,
            "A caffi of fine coffee.[12] On 5 cm^2.",
        )  # a ligature is its letters
        self.assertEqual(
            documents.read(
                "a.txt", "There are 8\u207f of them, 10\u207b\u2079 of all, as is known.\u2079".encode("utf-8")
            ).text,
            "There are 8^n of them, 10^-9 of all, as is known.[9]",
        )
        self.assertEqual(
            documents.read("a.docx", docx(paragraph("There are 8\u207f, 10\u207b\u2079 of all.\u2079"))).text,
            "There are 8^n, 10^-9 of all.[9]",
        )

        # as LibreOffice writes it
        def higher(text):
            return f'<w:r><w:rPr><w:position w:val="8"/><w:sz w:val="19"/></w:rPr><w:t>{text}</w:t></w:r>'

        self.assertEqual(
            documents.read(
                "a.docx", docx(paragraph("There are 10", higher("5"), " cells, as is known.", higher("2")))
            ).text,
            "There are 10^5 cells, as is known.[2]",
        )

    def test_word_on_the_web(self):
        """It names its parts document2.xml and footnotes2.xml, and says so in the file."""
        whole = docx(
            paragraph("It helps.", '<w:r><w:footnoteReference w:id="2"/></w:r>'),
            footnotes=f'<w:footnote w:id="2">{paragraph("Smith A. Aspirin. Lancet 2001;1:1.")}</w:footnote>',
        )
        kind, moved = "http://schemas.openxmlformats.org/officeDocument/2006/relationships", io.BytesIO()
        with zipfile.ZipFile(io.BytesIO(whole)) as old, zipfile.ZipFile(moved, "w") as new:
            new.writestr(
                "_rels/.rels",
                f'<Relationships><Relationship Type="{kind}/officeDocument" Target="/word/document2.xml" Id="r1"/></Relationships>',
            )
            new.writestr(
                "word/_rels/document2.xml.rels",
                f'<Relationships><Relationship Type="{kind}/footnotes" Target="footnotes2.xml" Id="r1"/></Relationships>',
            )
            for part in ("document", "footnotes"):
                new.writestr(f"word/{part}2.xml", old.read(f"word/{part}.xml"))
        reading = documents.read("a.docx", moved.getvalue())
        self.assertEqual(reading.text, documents.read("a.docx", whole).text)
        self.assertIn("Smith A. Aspirin.", reading.text)

    def test_a_long_file_keeps_nobody_waiting(self):
        """While a source of many pages is read, the window still gets the pictures of the manuscript."""
        real, long = (
            documents.page_lines,
            make_pdf([[(72, 720, 10.0, f"This is page {n} of a long book.")] for n in range(60)]),
        )
        with mock.patch("sayswhere.documents.page_lines", lambda *more: time.sleep(0.02) or real(*more)):
            reading = threading.Thread(target=documents.read, args=("long.pdf", long))
            reading.start()
            time.sleep(0.1)
            documents.picture(ARTICLE, 0, 100)
            self.assertTrue(reading.is_alive())
            reading.join()

    def test_what_is_refused(self):
        for name, data, why in (
            ("empty.txt", b"  \n", "no text"),
            ("picture.bin", b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR", "neither"),
            ("broken.pdf", b"%PDF-1.4\nnothing of a PDF follows", "not a PDF"),
            ("other.docx", b"PK\x03\x04 not a zip at all", "not a DOCX"),
            ("blank.pdf", make_pdf([[]]), "no text"),
        ):
            with self.assertRaisesRegex(documents.DocumentError, why, msg=name):
                documents.read(name, data)
        other = io.BytesIO()
        with zipfile.ZipFile(other, "w") as archive:
            archive.writestr("mimetype", "something else")
        with self.assertRaisesRegex(documents.DocumentError, "not a DOCX"):
            documents.read("other.zip", other.getvalue())
        self.assertIn("wordprocessingml", W)


if __name__ == "__main__":
    unittest.main()
