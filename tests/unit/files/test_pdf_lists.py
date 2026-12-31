# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The list of references of a PDF: where it begins, where each entry does, and where it ends."""

import textwrap
import unittest

from sayswhere import files, manuscript
from tests.support.files import column, make_pdf
from tests.support.manuscripts import BEHIND, BOATS


class PdfListTests(unittest.TestCase):
    def test_entries_that_stand_apart(self):
        """A list without numbers, initials before the names, the year at the end: an entry begins after a wider
        space."""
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
        reading = files.read("a.pdf", make_pdf([lines]))
        self.assertEqual(
            reading.text.split("References\n")[1].strip().split("\n"),
            [f"{first} {second}" for first, second in entries],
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
        parsed = manuscript.parse(files.read("figure.pdf", make_pdf([one, two])))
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
            parsed = manuscript.parse(files.read("names.pdf", make_pdf([one, [*head, *column(more, 72, 670, 9.0)]])))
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
        parsed = manuscript.parse(
            files.read(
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
            parsed = manuscript.parse(files.read("towns.pdf", make_pdf(pages)))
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
        parsed = manuscript.parse(files.read("close.pdf", make_pdf([close])))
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
        parsed = manuscript.parse(
            files.read("apart.pdf", make_pdf([[*lines, (72, 690, 12, "References"), *entries], appendix]))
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
        parsed = manuscript.parse(
            files.read(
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
            parsed = manuscript.parse(
                files.read(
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
            parsed = manuscript.parse(
                files.read(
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

    def test_the_text_behind_a_list(self):
        """In the letters of the list, as Word prints it, and right below the last entry: only the words, a short line
        above, or the place at the edge tells that the list has ended."""
        for form in ("{}. {}", "[{}] {}", "{1}"):
            for indent in (0, 18):
                lines = [(72, "Boats sink in the first night."), (72, "References")]
                for n, one in enumerate(BOATS, 1):
                    first, *more = textwrap.wrap(form.format(n, one), 60)
                    lines += [(72, first), *((72 + indent, line) for line in more)]
                for name in BEHIND.keys() - {"Russian"}:  # the fonts of these PDFs have no such letters
                    page = lines + [(72, line) for line in BEHIND[name].split("\n")]
                    page = [(x, 740 - 14 * i, 11, line) for i, (x, line) in enumerate(page)]
                    parsed = manuscript.parse(files.read("m.pdf", make_pdf([page])))
                    entries = [one["text"] for one in parsed["sources"] if one["listed"]]
                    self.assertEqual(entries, BOATS, (form, indent, name))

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
            files.read("a.pdf", make_pdf([lines])).text.split("References\n")[1].strip().split("\n"),
            [f"{first} {second}" for first, second in entries],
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
                [one["text"][:4] for one in manuscript.parse(files.read("a.pdf", make_pdf(pages)))["sources"]],
                ["Roe ", "Poe ", "Lee ", "Fox ", "Hill", "Jone"],
                heading,
            )


if __name__ == "__main__":
    unittest.main()
