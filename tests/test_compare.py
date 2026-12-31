# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""References beside the records of their works: names and titles that are the same though they are written otherwise, and what
differs."""

import itertools
import random
import time
import unittest

from sayswhere.references.comparing.comparison import compare
from sayswhere.references.comparing.differences import differs, heavy, same_hands
from sayswhere.references.comparing.journals import elsewhere, may_be_one
from sayswhere.references.comparing.spelling import is_misspelt
from sayswhere.text.distance import apart

BOATS = {
    "title": "Paper boats that cross a lake by themselves",
    "people": ["Lindqvist, Mira", "Brandt, Yuki T.", "de la Quist, Pilar", "Müller, Otto", "Ostrom, Xiao-Ming"],
    "year": 2021,
}
SAID = "Paper boats that cross a lake by themselves"


class CompareTests(unittest.TestCase):
    def told(self, people: str, title: str = SAID, more: str = "J Ponds 2021;3:4-9.", work: dict = BOATS) -> dict:
        return compare(work, f"{people} {title}. {more}")

    def test_one_list_of_authors_in_many_forms(self):
        for people in (
            "Lindqvist M, Brandt YT, de la Quist P, Müller O, Ostrom XM.",
            "Lindqvist, M., Brandt, Y. T., de la Quist, P., Müller, O., & Ostrom, X.-M. (2021).",
            "M. Lindqvist, Y. T. Brandt, P. de la Quist, O. Mueller, and X.-M. Ostrom.",
            "Mira Lindqvist, Yuki T. Brandt, Pilar de la Quist, Otto Müller, and Xiaoming Ostrom.",
            "Lindqvist, Mira, Yuki Brandt, Pilar de la Quist, Otto Muller, and Xiao Ming Ostrom. 2021.",
            "Mira Lindqvist, Yuki Brandt, et al.",
            "Lindqvist M, et al.",
            "Lindqvist Mira, Brandt Yuki, Quist Pilar de la, Müller Otto, Ostrom Xiao-Ming.",
            "LINDQVIST M, BRANDT Y, DE LA QUIST P, MUELLER O, OSTROM X.",
            "Lindqvist, M., Brandt, Y., de la Quist, P., Müller, O., Ostrom, X.:",
            "Ponds Consortium.",
        ):
            told = self.told(people)
            self.assertFalse(differs(told), (people, told))
        self.assertFalse(
            differs(
                compare(
                    BOATS,
                    "Paper boats that cross a lake by themselves / M. Lindqvist, Y. Brandt, P. de la Quist, O. "
                    "Müller, X.-M. Ostrom // Ponds. \u2013 2021. \u2013 3. \u2013 C. 4-9.",
                )
            )
        )

    def test_how_an_author_is_called(self):
        """One with another first name who has the place of an author in the list, from its beginning or its end, or
        beside somebody whom both know, is that author; one with a common family name who stands elsewhere is somebody
        else."""
        work = {**BOATS, "people": ["Berg, Wei", "Xu, Min", "Berg, Bo", "Fox, Cy", "Quist, Ada", "Lindqvist, Mira"]}
        for people, called in (
            ("Otto Berg, Min Xu, et al.", ["Berg, Wei"]),
            ("Min Xu, Cy Fox, Ada Quist, and Klara Lindqvist.", ["Lindqvist, Mira"]),
            ("Min Xu, Otto Berg, Cy Fox, and Mira Lindqvist.", ["Berg, Bo"]),
            ("Wei Berg, Min Xu, Ada Quist, Mira Lindqvist, and Otto Berg.", [""]),
        ):
            told = self.told(people, work=work)
            self.assertEqual((told["called"], len(told["names"])), (called, 1), people)

    def test_authors_behind_the_title(self):
        """With nothing between them, or at the very end: they are named. Others who stand there are not its authors."""
        for entry in (
            f"{SAID} Mira Lindqvist, Yuki Brandt, and Otto Müller, J. Ponds 3, 4 \u2013 Published 20 March 2021",
            f"{SAID} Mira Lindqvist, Yuki Brandt J. Ponds 3, 4 (2021)",
            f"\u201c{SAID}\u201d. Journal of Ponds 3, 4 (2021); https://ponds.example/boats Mira Lindqvist, Yuki Brandt, and Otto Müller.",
        ):
            self.assertFalse(differs(compare({**BOATS, "kind": "article"}, entry)), entry)
        self.assertTrue(
            compare({**BOATS, "kind": "article"}, f"{SAID}, Wei Zhou and Bo Berg, J. Ponds 3, 4 (2021)")["unsigned"]
        )

    def test_joe_and_joseph(self):
        self.assertFalse(
            differs(
                self.told(
                    "Joe Lindqvist and Mira Brandt.", work={**BOATS, "people": ["Lindqvist, Joseph", "Brandt, Mira"]}
                )
            )
        )

    def test_short_and_long_first_names(self):
        work = {**BOATS, "people": ["Thomas Lindqvist", "David Brandt", "Li Xu", "Aleksandr Petrov"]}
        self.assertFalse(differs(self.told("Tom Lindqvist, Dave Brandt, Xu Li, and Alexander Petrov.", work=work)))
        self.assertEqual(
            self.told("Tim Lindqvist, Dave Brandt, Li Xu, and Alexander Petrov.", work=work)["names"], ["Tim Lindqvist"]
        )

    def test_an_initial_with_a_mark_on_it(self):
        """ "Ö. Quist" is "Omer Quist" of a service that leaves the marks out, and "O. Quist" is "Ömer Quist"."""
        for said, people in (
            ("Ö. Quist and M. Brandt.", ["Quist, Omer", "Brandt, Mira"]),
            ("O. Quist and M. Brandt.", ["Quist, Ömer", "Brandt, Mira"]),
        ):
            self.assertFalse(differs(self.told(said, work={**BOATS, "people": people})), said)

    def test_a_particle_with_a_capital(self):
        """ "C. Van Der Ven" is "Cornelly van der Ven", and "Van" is not the first name; "Di Wu" has one."""
        work = {**BOATS, "people": ["van der Quist, Pilar", "de Brandt, Yuki", "Di Lindqvist", "Wu, Da Xiang"]}
        for people in (
            "P. Van Der Quist, Y. T. De Brandt, D. Lindqvist, D. Wu.",
            "Van Der Quist P, De Brandt YT, Lindqvist D, Wu D.",
            "Pilar Van Der Quist, Yuki De Brandt, Di Lindqvist, and Da Xiang Wu.",
            "Pilar van der Quist, Yuki de Brandt, Di Lindqvist, and D. X. Wu.",
        ):
            self.assertFalse(differs(self.told(people, work=work)), people)
        self.assertEqual(
            self.told("O. Van Der Quist, Juan De Brandt, Di Lindqvist, and Otto Wu.", work=work)["names"],
            ["O. Van Der Quist", "Juan De Brandt", "Otto Wu"],
        )

    def test_how_many_others_are_too_many(self):
        """One of two, two of three, and two of sixteen; one of three and two of seventeen are a small remark."""
        for others, of, much in (
            (1, 2, True),
            (1, 3, False),
            (2, 3, True),
            (2, 16, True),
            (2, 17, False),
            (3, 17, True),
            (1, 1, True),
        ):
            self.assertEqual(heavy({"others": ["Zhou W"] * others, "of": of}), much, (others, of))

    def test_a_particle_that_is_glued(self):
        """ "DelQuist" is "Del Quist", if the first name agrees."""
        work = {**BOATS, "people": ["Del Quist, Gianluigi", "Berg, Roberto"]}
        self.assertFalse(differs(self.told("DelQuist G and Berg R.", work=work)))
        self.assertTrue(differs(self.told("DelQuist O and Berg R.", work=work)))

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

    def test_two_family_names(self):
        """ "Pilar Quist Brandt" signs as "P. Quist" as well, and "Yuki T. Brandt" is still nobody else."""
        work = {**BOATS, "people": ["Pilar Quist Brandt", "Otto Fernsby Xu", "Mira Lindqvist"]}
        for people in (
            "Pilar Quist, Otto Fernsby, and Mira Lindqvist.",
            "P. Quist, O. Fernsby Xu, and M. Lindqvist.",
            "Quist Brandt P, Xu O, Lindqvist M.",
        ):
            self.assertFalse(differs(self.told(people, work=work)), people)
        self.assertEqual(self.told("Y. Quist, O. Fernsby, and M. Lindqvist.", work=work)["names"], ["Y. Quist"])
        # and here the first name stands for the family
        work = {**BOATS, "people": ["Lindqvist, Mira", "Pilar, Quist J."]}
        self.assertFalse(differs(self.told("M. Lindqvist and P. Quist.", work=work)))
        self.assertTrue(
            heavy(self.told("M. Lindqvist and O. Quist.", work=work))
            or self.told("M. Lindqvist and O. Quist.", work=work)["names"]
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

    def test_another_initial(self):
        """One of two with the family name of an author and another initial is a small thing, for Alfred may be called
        Fred, and so is one whose first name is written out as another; two are not, nor is the only one who is named.
        """
        work = {**BOATS, "people": ["Lindqvist, Mira", "Brandt, Fred"]}
        for people, much in (
            ("M. Lindqvist and A. Brandt.", False),
            ("K. Lindqvist and A. Brandt.", True),
            ("K. Lindqvist, et al.", True),
            ("Mira Lindqvist and Alma Brandt.", False),
            ("Klara Lindqvist and Alma Brandt.", True),
            ("M. Lindqvist and A. Xu.", True),
        ):
            told = self.told(people, work=work)
            self.assertEqual((heavy(told), differs(told)), (much, True), people)

    def test_other_people(self):
        """The title of a real paper with others beside its first author, as language models write it; with nobody of
        its own; and with one name too many in a long list, which may be a slip."""
        told = self.told("Mira Lindqvist, Wei Zhou, Yuki Fernsby, Hilda Berg, and Xiaoming Ostrom.")
        self.assertEqual(
            (told["others"], told["met"], told["of"], heavy(told), same_hands(told)),
            (["Wei Zhou", "Yuki Fernsby", "Hilda Berg"], 2, 5, True, False),
        )
        self.assertEqual(
            self.told("Mira Lindqvist, Jun Brandt, Pilar de la Quist, Karl Müller, and Xiaoming Ostrom.")["names"],
            ["Jun Brandt", "Karl Müller"],
        )
        alone = self.told("Wei Zhou.")
        self.assertEqual((alone["others"], heavy(alone)), (["Wei Zhou"], True))
        one = self.told("Mira Lindqvist, Yuki Brandt, Pilar de la Quist, Otto Müller, Xiaoming Ostrom, and Wei Zhou.")
        self.assertEqual((one["others"], heavy(one), same_hands(one)), (["Wei Zhou"], False, True))
        for people, spelt, written in (
            ("Mira Lindqvst, Yuki Brand,", ["Mira Lindqvst", "Yuki Brand"], ["Lindqvist, Mira", "Brandt, Yuki T."]),
            ("Mira Lindqvist, Yuki Brand,", ["Yuki Brand"], ["Brandt, Yuki T."]),
        ):
            told = self.told(f"{people} Pilar de la Quist, Otto Müller, and Xiaoming Ostrom.")
            self.assertEqual((told["spelt"], told["written"], differs(told)), (spelt, written, True), people)
        self.assertEqual(self.told("Mira Lindqvist and Yuki Brandt.")["missing"], 3)
        # another alphabet: it cannot be told
        self.assertFalse(differs(self.told("Wei Zhou.", work={**BOATS, "people": ["Мира Линдквист"]})))

    def test_a_name_that_is_written_in_two_ways(self):
        """In the letters of the Slavs and in those of England, in one word and in two; or a record has it in the code
        of old Windows."""
        for ours, theirs in (
            ("L. Novich", "Novič, Lea"),
            ("L. Novič", "Novich, Lea"),
            ("L. Zhabin", "Žabin, Lea"),
            ("L. McQuist", "Mc Quist, Lea"),
            ("L. Šquist", "\x8aquist, Lea"),
        ):
            self.assertFalse(
                differs(self.told(f"M. Lindqvist and {ours}.", work={**BOATS, "people": ["Lindqvist, Mira", theirs]})),
                ours,
            )
        self.assertEqual(
            self.told("M. Lindqvist and L. Novick.", work={**BOATS, "people": ["Lindqvist, Mira", "Novič, Lea"]})[
                "spelt"
            ],
            ["L. Novick"],
        )

    def test_a_team_and_those_in_it(self):
        """A record may name a team before its people, or a team alone, which is compared with nobody."""
        team = {**BOATS, "people": ["Ponds Team", *BOATS["people"]]}
        self.assertFalse(
            differs(
                self.told(
                    "Mira Lindqvist, Yuki Brandt, Pilar de la Quist, Otto Müller, and Xiaoming Ostrom.", work=team
                )
            )
        )
        self.assertEqual(
            self.told("Ponds Team, Mira Lindqvist, Wei Zhou, and Hilda Berg.", work=team)["others"],
            ["Wei Zhou", "Hilda Berg"],
        )
        self.assertFalse(
            differs(self.told("Mira Lindqvist and Yuki Brandt.", work={**BOATS, "people": ["Ponds Team"]}))
        )

    def test_a_record_with_one_author_of_many(self):
        """So it is with books, and with some old papers."""
        book, old = (
            {**BOATS, "kind": "book", "people": ["Mira Lindqvist"]},
            {**BOATS, "people": ["Lindqvist, M."], "year": 2003},
        )
        self.assertFalse(differs(self.told("Mira Lindqvist and Yuki Brandt.", work=book)))
        self.assertTrue(heavy(self.told("Wei Zhou.", work=book)))
        self.assertFalse(differs(self.told("Mira Lindqvist and Yuki Brandt.", more="J Ponds 2003;3:4-9.", work=old)))
        self.assertEqual(
            self.told("Mira Lindqvist and Yuki Brandt.", work={**old, "year": 2021})["others"], ["Yuki Brandt"]
        )

    def test_names_that_are_glued_together(self):
        """To their initials, as many journals print them, or to each other, as they come out of a PDF."""
        for people in (
            "M.Lindqvist, Y.T.Brandt, P.de la Quist, O.Müller, X.-M.Ostrom.",
            "Lindqvist M.andBrandt Y.T. et al.",
            "M.LindqvistandY.Brandt et al.",
        ):
            self.assertFalse(differs(self.told(people)), people)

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

    def test_the_year(self):
        self.assertEqual(self.told("Lindqvist M, et al.", more="J Ponds 2015;3:4-9.")["year"], 2021)
        self.assertNotIn("year", self.told("Lindqvist M, et al.", more="J Ponds 2022;3:4-9."))
        # shown in 2021, and printed in 2023
        printed = {**BOATS, "kind": "article", "journal": "Journal of Ponds", "volume": "31", "pages": "1040-1064"}
        for more, year in (
            ("J Ponds 2023;31:1040-64.", None),
            ("J Ponds (2023), no. 2, 1040-1064.", None),
            ("J Ponds 2024;31:1040-64.", 2021),
            ("J Ponds 2023;31:1140-64.", 2021),
            ("J Ponds, 2023.", 2021),
        ):
            self.assertEqual(self.told("Lindqvist M, et al.", more=more, work=printed).get("year"), year, more)
        # it is not of a year before it was sent in, unless it stood elsewhere first
        preprint = {**BOATS, "kind": "preprint", "ids": {"arxiv": "2104.00077"}}
        for more, year in (
            ("2020.", 2021),
            ("arXiv:2104.00077, 2020.", 2021),
            ("In ICLR, 2020.", None),
            ("J Ponds 2020;3:4-9.", None),
            ("2025.", None),
            ("2027.", 2021),
        ):
            self.assertEqual(self.told("Lindqvist M, et al.", more=more, work=preprint).get("year"), year, more)
        # another archive may have it registered later, and the first numbers of January were sent in in December
        for ids in ({"doi": "10.1000/boats"}, {"arxiv": "2101.00077"}):
            self.assertNotIn("year", self.told("Lindqvist M, et al.", more="2020.", work={**preprint, "ids": ids}))
        # arXiv would have it, if it was seen before
        self.assertEqual(
            self.told("Lindqvist M, et al.", more="2018.", work={**BOATS, "journal": "Journal of Ponds"}).get("year"),
            2021,
        )
        # the record of a file, or of a reprint
        self.assertNotIn(
            "year",
            self.told("Lindqvist M, et al.", more="Oslo: Moss; 2000.", work={**BOATS, "kind": "book", "anew": True}),
        )

    def test_another_journal(self):
        """It is told only where nothing agrees: a journal has short names, or the first letters of its long one, and a
        volume or a page that is the same says that it is the same place."""
        work = {**BOATS, "journal": "Annals of Boats and Ponds | Ann Boats Ponds", "volume": "12", "pages": "120-31"}
        for more, told in (
            ("Kites Today 2021;3:4-9.", ["Annals of Boats and Ponds 12:120-31", "Kites Today"]),
            ("Kites Today, vol. 3, pp. 4-9, 2021.", ["Annals of Boats and Ponds 12:120-31", "Kites Today"]),
            ("Ann Boats 2021;3:4-9.", None),
            ("ABP 2021;3:4-9.", None),
            ("Kites Today 2021;12:4-9.", None),
            ("Kites Today 2021;3:120-9.", None),
            ("Kites Today, 2021.", None),
            ("Kites Today 2021;3.", None),
            ("In Proceedings of the Kite Conference, pages 4-9, 2021.", None),
            ("arXiv:2104.00077, 2021.", None),
            ("Вестник 2021;3:4-9.", None),
        ):
            self.assertEqual(
                self.told("Lindqvist M, Brandt Y, de la Quist P, Müller O, Ostrom X.", more=more, work=work).get(
                    "place"
                ),
                told,
                more,
            )
        # the proceedings of a conference
        self.assertEqual(
            elsewhere({**work, "volume": ""}, f"Lindqvist M. {SAID}. Kites Today 2021;3:4-9."),
            ["Annals of Boats and Ponds 120-31", "Kites Today"],
        )
        # which is printed somewhere else later, or it is not known where
        for one in ({"kind": "preprint"}, {"volume": "", "pages": ""}, {"volume": "", "pages": "n/a"}, {"journal": ""}):
            self.assertNotIn(
                "place", self.told("Lindqvist M, et al.", more="Kites Today 2021;3:4-9.", work={**work, **one})
            )
        for name, other, so in (
            ("J. Res.", "Journal of Research", True),
            ("Phys Rev Lett", "Physical Review Letters", True),
            ("BMJ", "British Medical Journal", True),
            ("Science", "Nature", False),
            ("Annual Review of Ponds", "Annual Review of Kites", False),
        ):
            self.assertEqual((may_be_one(name, other), may_be_one(other, name)), (so, so), name)
        for name, other, sure in (
            ("Phys. Rev. B", "Physical Review B", True),
            ("Phys. Rev. B", "Phys. Rev. D", False),
            ("Nature", "Nature Communications", False),
            ("J Ponds", "The Journal of Ponds", True),
            ("MNRAS", "Monthly Notices of the Royal Astronomical Society", True),
        ):
            self.assertEqual((may_be_one(name, other), may_be_one(name, other, sure=True)), (True, sure), name)

    def test_another_volume_or_page(self):
        """Of the journal that has the paper: that is told, unless both may be right. A page may stand inside the paper,
        a copy of it begins with page 1, a journal that has turned to numbers has them beside its pages, a volume may be
        called by its year, and that journal of the physicists has counted its volumes twice."""
        work = {
            **BOATS,
            "kind": "article",
            "journal": "Annals of Boats and Ponds | Ann Boats Ponds",
            "volume": "42",
            "pages": "6106-6109",
        }
        both = {"volume": "42", "page": "6106-6109"}
        for more, one, told in (
            ("Ann Boats Ponds 2021;43:5527-5530.", {}, both),
            ("Ann Boats Ponds 2021;42:5527-5530.", {}, {"page": "6106-6109"}),
            ("Ann Boats Ponds 2021;43:6106-6109.", {}, {"volume": "42"}),
            ("Ann Boats Ponds 2021;42:6106.", {}, {}),
            ("Ann Boats Ponds 2021;42:6108.", {}, {}),
            ("Ann Boats Ponds 2021;42:1-4.", {}, {}),
            ("Ann Boats Ponds 2021;42:107250.", {}, {}),
            ("Ann Boats Ponds 2021;43:5527-5530.", {"kind": "book"}, {}),
            ("Ann Boats Ponds 2021;43:5527-5530.", {"pages": ""}, {}),
            ("Ann Boats Ponds 2021;5:70-79.", {"volume": "2021", "pages": "70"}, {}),
            ("Ann. Phys. 2021;17:891-921.", {"journal": "Annalen der Physik", "volume": "322", "pages": "891-921"}, {}),
            ("Ann Boats Ponds 2021;52:6106-6109.", {"volume": "52-53"}, {}),
        ):
            said = self.told(
                "Lindqvist M, Brandt Y, de la Quist P, Müller O, Ostrom X.", more=more, work={**work, **one}
            )
            self.assertEqual(
                ({key: said[key] for key in ("volume", "page") if key in said}, differs(said)),
                (told, bool(told)),
                (more, one),
            )
        # another journal is told as such
        self.assertNotIn(
            "volume", self.told("Lindqvist M, et al.", more="Ponds and Lakes 2021;43:5527-5530.", work=work)
        )

    def test_a_title_without_an_end(self):
        """Some records hold a whole abstract where the title should be."""
        started = time.monotonic()
        self.told("Lindqvist M, et al.", work={**BOATS, "title": "Paper boats that cross a lake " * 3000})
        self.assertLess(time.monotonic() - started, 2)


if __name__ == "__main__":
    unittest.main()
