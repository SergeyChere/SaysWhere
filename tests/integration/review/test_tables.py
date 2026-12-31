# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""A table of the manuscript."""

import unittest

from sayswhere.review.answers import CONFIRMS
from sayswhere.review.report import report
from tests.support.cases import ReviewCase
from tests.support.files import column, make_pdf


class TableTests(ReviewCase):
    def test_a_table(self):
        """A phrase is shown and printed word for word, with the head of its table. Numbers alone say nothing that could
        be checked: they are no check, neither to come nor in a measurement nor in the report."""
        rows = [("Peto R (2018)", "Risk of stroke", "0.8"), ("Virtanen O (1999)", "Growth of barley", "1.2")]
        numbers = [("[1]", "12.4", "3"), ("[2]", "0.5", "7")]
        cells = [
            (x, 640 - 14 * n, 10, cell)
            for n, row in enumerate([("Work", "Of what", "Change"), *rows])
            for x, cell in zip((40, 200, 330), row)
        ]
        cells += [(x, 560 - 14 * n, 10, cell) for n, row in enumerate(numbers) for x, cell in zip((40, 200, 330), row)]
        listed = column(
            [
                "References",
                "",
                "1. Peto R. Aspirin and stroke: a trial. J Neurol 2018;5:1-9. doi:10.1000/good",
                "2. Virtanen O. Soil acidity and the growth of barley in northern Finland. Agronomy 1999;3:44-50.",
            ],
            40,
            400,
            9,
            13,
        )
        document = self.home.add(
            "table.pdf",
            make_pdf(
                [
                    [
                        *column(
                            ["Many adults take aspirin every day [1], and barley grows in the north [2]."], 40, 720
                        ),
                        *cells,
                        *listed,
                    ]
                ]
            ),
        )
        self.read(document)
        i, one = self.check(document, "Risk of stroke")
        view = document.view(i, one["source"])
        self.assertEqual(
            ([view[k] for k in ("text", "head", "mute")], view["places"][0]["text"][:35]),
            (
                ["Peto R (2018) | Risk of stroke | 0.8", "Work | Of what | Change", False],
                "Daily aspirin lowered the risk of s",
            ),
        )
        mute = [i for i, phrase in enumerate(document.paper.phrases) if phrase["cites"] and document.paper.mute[i]]
        self.assertEqual([document.paper.wording(i)["text"] for i in mute], ["[1] | 12.4 | 3", "[2] | 0.5 | 7"])
        self.assertEqual(
            (
                document.shown()["phrases"][mute[0]]["mute"],
                "places" in document.view(mute[0], document.checks.of(mute[0])[0]["source"]),
            ),
            (True, False),
        )
        self.answer(document, "Risk of stroke", CONFIRMS, place=view["places"][0]["n"])
        text = report(document)
        self.assertIn(
            "4 checks, each of a phrase and one source of it: 1 confirmed, 0 not confirmed, 0 not found among "
            "the places shown, 3 not looked at. 2 more citations stand beside numbers alone",
            text,
        )
        self.assertIn("<span class=of>Work | Of what | Change</span><br>Peto R (2018) | Risk of stroke | 0.8<br>", text)
        self.assertNotIn("12.4", text)
        self.assertRaisesRegex(ValueError, "there are 1$", document.measure)


if __name__ == "__main__":
    unittest.main()
