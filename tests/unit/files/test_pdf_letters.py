# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The letters of a PDF: ligatures, accents, formulas, raised numbers."""

import unittest

from sayswhere import files
from sayswhere.files.pdf.lines import Char, accented
from sayswhere.files.reading import NOWHERE
from tests.support.files import column, make_pdf
from tests.support.manuscripts import TWO_ENTRIES, cited


class PdfLetterTests(unittest.TestCase):
    def test_the_ligatures_of_old_latex(self):
        """Fonts that are pictures of letters: the file has codes there that no other file uses."""
        page = column(["About a \x1cfth of the e\x1bort was \x10wasted\x11 on pages 5\x159."], 72, 700)
        self.assertEqual(
            files.read("a.pdf", make_pdf([page])).text,
            "About a fifth of the effort was \u201cwasted\u201d on pages 5\u20139.",
        )

    def test_an_accent_before_its_letter(self):
        """An i without its dot waits for the accent that stands before it, "Quist\u00b4ı"; an apostrophe that somebody
        has typed so stays."""
        for said, read in (("Quist\u00b4ı", "Quistí"), ("Roe\u00b4s", "Roe\u00b4s"), ("kırmızı", "kırmızı")):
            line = [Char(letter, 10.0, 300.0, 72.0 + 6 * n, 77.0 + 6 * n, n) for n, letter in enumerate(said)]
            self.assertEqual("".join(c.text for c in accented(line)), read)
        # a hook under the letter behind it, written as the one that belongs to a letter or as a sign of its own
        for mark in ("\u0328", "\u02db"):
            line = [
                Char(letter, 10.0, 300.0, left, left + 5, place)
                for letter, left, place in (
                    ("Z", 72.0, 0),
                    (" ", 78.0, NOWHERE),
                    (mark, 78.0, 1),
                    ("a", 78.0, 2),
                    ("b", 84.0, 3),
                )
            ]
            self.assertEqual("".join(c.text for c in accented(line)), "Ząb", ascii(mark))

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
            files.read("lamps.pdf", pdf).text.split("\n")[0],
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
            files.read("powers.pdf", pdf).text.split("\n")[0],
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
            self.assertEqual(files.raised(before, text), written, (before, text))

    def test_the_small_digits_of_formulas(self):
        """Word's font of formulas has raised and lowered digits, which its files call letters of Oriya: "H2O" had one
        of them in its middle. Where somebody writes Oriya they are letters."""

        def page(text):
            return files.read(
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
        text = files.read("m.pdf", pdf).text
        self.assertEqual(
            [one for one in ("704, 1387", "65, 9", "12-17", "South, 81", "10.1000/pond-51557\n") if one not in text],
            [],
            text,
        )
        self.assertNotRegex(text, r"(?m)^1$")


if __name__ == "__main__":
    unittest.main()
