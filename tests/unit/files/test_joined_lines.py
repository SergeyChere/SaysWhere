# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Words and addresses that the end of a line has cut."""

import unittest
from collections import Counter

from sayswhere import files
from sayswhere.files.pdf.joining import MAYBE, joined, settled
from tests.support.files import column, make_pdf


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
            text, at = settled(*joined((one, [0] * len(one)), (other, [0] * len(other))), Counter(), Counter())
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
        reading = files.read("a.pdf", make_pdf([column(lines, 54, 730)]))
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
        reading = files.read("a.pdf", make_pdf([column(lines, 54, 730)]))
        self.assertEqual(
            reading.text,
            "The method is an individual-participant-data analysis of trials, step-by-step, for a town whose "
            "evidence-based rules say so. There is evidence, and the "
            "population knows of it. Breakfast is at eight.",
        )
        self.assertEqual(len(reading.at), len(reading.text))
        # at the beginning of a paragraph
        self.assertEqual(settled(f"Break{MAYBE}fast", [0] * 10, Counter(), Counter())[0], "Breakfast")


if __name__ == "__main__":
    unittest.main()
