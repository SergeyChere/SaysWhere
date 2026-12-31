# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Tables of a PDF, row by row and cell by cell."""

import unittest

from sayswhere import files
from tests.support.files import column, make_pdf, table
from tests.support.manuscripts import cited

LISTED = [(72, 300, 12, "References")] + column(
    [
        "1. Peto R. Aspirin in twelve towns. J Neurol 2018.",
        "2. Doe J. Low doses. Lancet 2020.",
        "3. Kim D. Diet and vessels. Nutrients 2012.",
    ],
    72,
    280,
)


class PdfTableTests(unittest.TestCase):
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

        reading = files.read("a.pdf", page(*table([head, *rows])))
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
        reading = files.read("a.pdf", page(*table([head]), *cells))
        self.assertEqual(
            [reading.text[a:b] for a, (b, _) in reading.rows.items()][1:],
            [
                "Peto [1] | Daily aspirin lowered the risk of a second stroke | 12.40",
                "Doe [2] | Low doses did as much | 3.75",
                "Kim [3] | Vessels were wider, and nobody can say why | 7.15",
            ],
        )
        reading = files.read("a.pdf", page(*table(rows)))
        self.assertEqual([said for _, said in reading.rows.values()], [""] * 3)
        # as wide as two cells
        short = files.read(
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
        groups = files.read("a.pdf", page(*table([head, rows[0], rows[1], ("Diet and vessels",), rows[2], rows[0]])))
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
            reading = files.read("a.pdf", make_pdf([[*page, *listed]]))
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
        self.assertEqual(files.read("a.pdf", make_pdf([numbered])).text, " ".join(line[3] for line in lines))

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
        reading = files.read("a.pdf", make_pdf([[*side_by_side, *points, *formulas]]))
        self.assertEqual(reading.rows, {})
        self.assertIn("\u2022 walls stop the light,\n", reading.text)


if __name__ == "__main__":
    unittest.main()
