# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The people of a reference beside those of the record: the same though written otherwise, and others."""

import unittest

from sayswhere.references.comparing.comparison import compare
from sayswhere.references.comparing.differences import differs, heavy, same_hands
from tests.support.comparing import BOATS, SAID, CompareCase


class ComparingPeopleTests(CompareCase):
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


if __name__ == "__main__":
    unittest.main()
