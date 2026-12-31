# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The title of a reference beside that of the record."""

import itertools
import random
import time
import unittest

from sayswhere.references.comparing.comparison import compare
from sayswhere.references.comparing.differences import differs
from sayswhere.references.comparing.spelling import is_misspelt
from sayswhere.text.distance import apart
from tests.support.comparing import BOATS, SAID, CompareCase


class ComparingTitlesTests(CompareCase):
    def test_a_stroke_in_a_title(self):
        """What stands behind it is no author, "ice/Moss/Ice ponds", unless there is a space beside it, "Boats / A.
        Roe"."""
        work = {"title": "Slow boats in layers of ice", "people": ["Quist, Pilar", "Ostrom, Ravi"], "year": 2003}
        self.assertNotIn(
            "others",
            compare(
                work, "P. Quist and R. Ostrom. Slow boats in layers of ice/Moss/Ice ponds. Pond Rev. 90, 37 (2003)."
            ),
        )
        self.assertEqual(
            compare(work, "Slow boats in layers of ice / P. Quist, A. Berg // Pond Rev. 2003.")["others"], ["A. Berg"]
        )

    def test_the_author_in_the_title(self):
        """An old book has him there: "Memoir on boats, by M. Roe"; the record may name him nowhere else."""
        said = "Pilar Quist. Memoir on the boats of paper. Oslo: Moss, 1781."
        for people in (["Quist, Pilar"], []):
            self.assertFalse(
                differs(
                    compare(
                        {"title": "Memoir on the boats of paper, by M. Quist.", "people": people, "year": 1781}, said
                    )
                ),
                people,
            )
        self.assertTrue(
            differs(compare({"title": "Memoir on the boats of paper, by M. Brandt.", "people": [], "year": 1781}, said))
        )

    def test_words_of_a_title(self):
        who = "Lindqvist M, Brandt YT, de la Quist P, Müller O, Ostrom XM."
        self.assertEqual(self.told(who, "Paper boats that cross a river by themselves")["title"], [["lake", "river"]])
        self.assertEqual(self.told(who, "Iron boats that cross a lake by themselves")["title"], [["Paper", "Iron"]])
        for title in (
            "Paper-boats that cross a lake by them-selves",
            "PAPER BOATS THAT CROSS A LAKE BY THEMSELVES",
            "Paper boats that cross a lake by themselves: a study of ponds",
        ):
            self.assertFalse(differs(self.told(who, title)), title)
        # the record has more
        for title in (
            "PondNet: Paper boats that cross a lake by themselves",
            "Paper boats that cross a lake by themselves: a study of ponds",
        ):
            self.assertFalse(differs(self.told(who, work={**BOATS, "title": title})), title)
        # an article is no other title
        self.assertFalse(differs(self.told(who, "The paper boats that cross the lake by themselves")))
        for one, other in itertools.permutations(
            (
                "β-carotene and TNF-α in λ birds of the lake",
                "Beta-carotene and TNF-alpha in lambda birds of the lake",
                "$\\beta$-carotene and TNF$\\alpha$ in $\\lambda$ birds of the lake",
            ),
            2,
        ):
            self.assertFalse(differs(self.told(who, one, work={**BOATS, "title": other})), (one, other))
        birds = "Counting the birds of a city with one microphone"
        # another work of other people: nothing to compare
        self.assertEqual(self.told("Zhou W, Berg H, Xu L.", birds), {})
        self.assertEqual(self.told(who, birds)["title"], [[SAID, birds]])  # and another one of the same

    def test_trifles_of_a_title(self):
        """Words that are cut otherwise or spelt as in England, a Roman number, a letter that the record has lost, a
        formula that it has twice, and the number of a book in the Annals of Mathematics Studies."""
        for theirs, ours in (
            ("Boats of γ γ light in ponds", "Boats of γγ light in ponds"),
            ("The behavior of boats: a judgment", "The behaviour of boats: a judgement"),
            ("Boats of the ponds. II. The ice", "Boats of the ponds. 2. The ice"),
            ("Boats of N N = 2 ponds of ice", "Boats of N = 2 ponds of ice"),
            ("Die M\ufffdwen und die gro\ufffden Boote", "Die Möwen und die großen Boote"),
            ("The boats of paper and ice", "Boats of paper and ice"),
            ("Boats of b b \u2113ν\u2113ν ponds", "Boats of bblνlν ponds"),
            ("Boats of the ponds and the ice. (AM-109)", "Boats of the ponds and the ice"),
            ("Boats of the ponds and the ice. (AM-109), Volume 109", "Boats of the ponds and the ice"),
        ):
            self.assertFalse(
                differs(self.told("Lindqvist M, Brandt Y, et al.", ours, work={**BOATS, "title": theirs})),
                (theirs, ours),
            )
        for theirs, ours, told in (
            ("Boats of the ponds. II. The ice", "Boats of the ponds. 3. The ice", [["II", "3"]]),
            (
                "Boats of the characteristic weights in ponds",
                "Boats of the characterictic wights in ponds",
                [["characteristic", "characterictic"], ["weights", "wights"]],
            ),
        ):
            self.assertEqual(
                self.told("Lindqvist M, Brandt Y, et al.", ours, work={**BOATS, "title": theirs})["title"], told, ours
            )

    def test_words_beside_a_title(self):
        """The first word of the journal, where nothing parts it from the title; the number that a journal gives its
        papers; the letter of a formula that the record has not; and what is cut off by a stop in the midst of the
        title."""
        who, printed = "Lindqvist M, Brandt Y, et al.", {**BOATS, "journal": "Chaos of Ponds"}
        self.assertFalse(
            differs(
                self.told(
                    "Lindqvist M and Brandt Y 2021",
                    "Paper Boats that Cross a Lake by Themselves",
                    "Chaos 11 1-7",
                    work={**printed, "people": BOATS["people"][:2]},
                )
            )
        )
        self.assertFalse(
            differs(self.told(who, work={**printed, "title": "LX. Paper boats that cross a lake by themselves"}))
        )
        self.assertFalse(
            differs(
                self.told(
                    who,
                    "Paper boats of weight L that cross a lake by themselves",
                    work={**printed, "title": "Paper boats of weight that cross a lake by themselves"},
                )
            )
        )
        self.assertFalse(
            differs(
                self.told(
                    who,
                    "The rise of the boats b. 1.1. 7 of ponds",
                    work={**printed, "title": "The Rise of the Boats B.1.1.7 of Ponds \u2014 Oslo, 2020"},
                )
            )
        )

    def test_letters_of_formulas(self):
        """A record may have the K of a formula, U+1D43E, where the reference has a plain one."""
        for title in (
            "Milnor \U0001d43e-boats of the ponds",
            "Milnor K-boats of the ponds",
            "MILNOR K-BOATS OF THE PONDS",
        ):
            self.assertFalse(
                differs(
                    self.told(
                        "Lindqvist M, Brandt Y, et al.", "Milnor K-boats of the ponds", work={**BOATS, "title": title}
                    )
                ),
                title,
            )
        self.assertFalse(
            differs(
                self.told(
                    "Lindqvist M, Brandt Y, et al.",
                    "Boats over C((t)) and ponds",
                    work={**BOATS, "title": "Boats over \u2102((t)) and ponds"},
                )
            )
        )

    def test_letters_that_are_otherwise(self):
        """How many of them, counted as in the books, a row of the table after another."""
        drawn = random.Random(7)
        for _ in range(300):
            one, other = ("".join(drawn.choices("abc", k=drawn.randint(0, 30))) for _ in range(2))
            row = [*range(len(other) + 1)]
            for n, letter in enumerate(one, 1):
                now = [n]
                for m, their in enumerate(other, 1):
                    now.append(min(now[-1] + 1, row[m] + 1, row[m - 1] + (letter != their)))
                row = now
            self.assertEqual(apart(one, other), row[-1], (one, other))

    def test_a_title_that_is_misspelt(self):
        """A few letters of it are otherwise, or it is cut into words in other places. Another word is no mistake of the
        pen, in a short title."""
        for said, so in (
            ("Papr boats that cros a lake by themselfes", True),
            ("Pa per bo ats th at cr oss a la ke by them selves", True),
            ("Paper boats that cross a river by themselves", False),
            ("Glass boats that cross a lake by themselves", False),
            ("Boats", False),
        ):
            self.assertEqual(
                is_misspelt(
                    "Paper boats that cross a lake by themselves", f"Lindqvist M, Brandt Y. {said}. J Ponds 2021;3:4-9."
                ),
                so,
                said,
            )

    def test_a_title_without_an_end(self):
        """Some records hold a whole abstract where the title should be."""
        started = time.monotonic()
        self.told("Lindqvist M, et al.", work={**BOATS, "title": "Paper boats that cross a lake " * 3000})
        self.assertLess(time.monotonic() - started, 2)


if __name__ == "__main__":
    unittest.main()
