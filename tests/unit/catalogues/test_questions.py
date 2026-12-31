# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The words of a reference that go out to the catalogues, and the title of a record that comes back."""

import unittest

from sayswhere.catalogues.questions import phrases, sent
from sayswhere.catalogues.services.titles import in_words


class QuestionTests(unittest.TestCase):
    def test_the_words_that_go_out(self):
        """No more than 400 characters: of a reference with a long list of authors the first of them and the title, not
        the list alone."""
        people = ", ".join(
            f"{first} {family}"
            for first in ("Ann", "Bo", "Cy", "Dee", "Eli")
            for family in ("Lindqvist", "Brandt", "Fernsby", "Ostrom", "Quist", "Berg")
        )
        said = sent(f"{people}, and Wei Zhou. Paper boats that cross a lake by themselves. J Ponds 2021;3:4-9.")
        self.assertTrue(
            said.startswith("Ann Lindqvist, Ann Brandt")
            and said.endswith("\u2026 Paper boats that cross a lake by themselves. J Ponds 2021;3:4-9.")
            and len(said) <= 400,
            said,
        )
        self.assertEqual(sent("Roe A.  Paper boats.\nJ Ponds 2021."), "Roe A. Paper boats. J Ponds 2021.")
        self.assertEqual(
            (phrases("Paper boats of the north"), phrases("Paper boats that cross a lake by themselves")),
            (
                ["Paper boats of the north"],
                ["Paper boats that cross a lake by themselves", "Paper boats that cross", "a lake by themselves"],
            ),
        )
        self.assertEqual(
            (phrases("Let\u2019s cross the lake"), phrases("A lake isn't a pond for paper boats")),
            (["cross the lake"], ["a pond for paper boats"]),
        )

    def test_the_title_of_a_record(self):
        """What is left in it of HTML and of LaTeX says nothing: "its title has \u201cmathcal\u201d as well"."""
        for given, title in (
            ("&lt;title&gt;Boats of paper&lt;/title&gt;", "Boats of paper"),
            ("Boats &amp;amp; Ponds", "Boats & Ponds"),
            ("The boats of<i>E. coli</i>in ponds", "The boats of E. coli in ponds"),
            ("Boats of n&lt;sup&gt;&amp;#x00BD;&lt;/sup&gt; metres", "Boats of n\u00bd metres"),
            ("Boats on H<sub>2</sub>O<sup>1</sup>", "Boats on H2O1"),
            ("An $\\mathcal{O}$-boat of $\\sqrt{n}$ metres", "An O -boat of n metres"),
            ("$\\log n$ boats", "log n boats"),
            ("de Rham-&thinspace;Witt", "de Rham- Witt"),
            ("\\square u+u_t=|u|^{1+\\varepsilon} on $H^2$", "u+ut=|u|^ 1+ε on H2"),
            ("a file_name", "a file_name"),
            ("Boats of $$\\upgamma \\upgamma b\\overline{b}$$ and \\(\\Lambda_b\\)", "Boats of γ γ b b and Λb"),
            (
                "Boats in\n$$\\gamma WW^*$$\nγ\n<mi>W</mi>\nW\n\u2217 and\n$$pp$$\npp ponds at $$\\sqrt{s}$$ s "
                "$$=13$$ = 13 TeV",
                "Boats in γ W W \u2217 and pp ponds at s = 13 TeV",
            ),
            ("The $s$ ships", "The s ships"),
            ("Boats with p < 0.05 and n > 7", "Boats with p < 0.05 and n > 7"),
            ("TNF-$\\alpha$ boats", "TNF- α boats"),
        ):
            self.assertEqual(in_words(given), title, given)


if __name__ == "__main__":
    unittest.main()
