# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Who has signed a reference."""

import unittest

from sayswhere.references.reading.authors import authors_of, families, signer
from sayswhere.references.reading.people import people_in
from sayswhere.references.reading.titles import title_at, title_in


class PeopleTests(unittest.TestCase):
    def test_who_signs_first(self):
        for entry, family in (
            ("Lindqvist M, Brandt Y. Paper boats. J Ponds 2021.", "Lindqvist"),
            ("M. J. Lindqvist and Y. Brandt. Paper boats of the north. Ponds, 2021.", "Lindqvist"),
            ("Mira J Lindqvist. Paper boats of the north. 2021.", "Lindqvist"),
            ("Lindqvist, Mira, and Yuki Brandt. 2009. Paper boats. Oslo Press.", "Lindqvist"),
            ("World Pond Organization. Paper boats of the north. 2021.", ""),
        ):
            self.assertEqual(signer(entry, title_in(entry)), family, entry)

    def test_initials_that_look_like_a_degree(self):
        """ "MD", "DR", "JR" and "II" behind a family name alone are initials, as medicine writes them. They were
        dropped, and two people became one, whom the work does not have."""
        for said, people in (
            ("Smith DR, Jones AB, Lee K.", ["Smith DR", "Jones AB", "Lee K"]),
            ("Jones AB, Smith JR.", ["Jones AB", "Smith JR"]),
            ("Ivanov II, Lee K, Petrov IV.", ["Ivanov II", "Lee K", "Petrov IV"]),
            ("Smith, MD, Jones, AB.", ["Smith, MD", "Jones, AB"]),
            ("Smith II, John A., Roe, B.", ["Smith II, John A", "Roe, B"]),
            ("Smith Jr., J. A., Roe, B.", ["Smith Jr, J. A", "Roe, B"]),
            ("John Smith, MD, PhD, and Ann Roe, MD.", ["John Smith", "Ann Roe"]),
            ("Ann Roe MD, Bo Lee PhD.", ["Ann Roe MD", "Bo Lee PhD"]),
        ):
            self.assertEqual([one.said for one in people_in(said)[0]], people, said)
        self.assertEqual([one.initials for one in people_in("Smith DR, Ivanov II, Lee K.")[0]], ["DR", "II", "K"])

    def test_many_initials(self):
        for said in ("Quist J.D.B.J., Roe A.", "J.D.B.J. Quist, A. Roe"):
            self.assertEqual(
                [(one.words, one.initials) for one in people_in(said)[0]], [(["Quist"], "JDBJ"), (["Roe"], "A")], said
            )

    def test_a_particle_of_two_words(self):
        """The first of them has a capital where the name begins a list: "Van den Quist, P." is no Mr. Van."""
        for said in ("Van den Quist, P. and Roe, A.", "P. van den Quist and A. Roe"):
            self.assertEqual([one.words for one in people_in(said)[0]], [["Quist"], ["Roe"]], said)

    def test_others_that_are_glued_to_a_name(self):
        """ "J. Quistet al.", where a file has no space before slanted letters; "Janet Al-Roe" has a name of her own."""
        people, more = people_in("M. Lindqvist, Y. Brandt, J. Quistet al., ")
        self.assertEqual(([one.said for one in people], more), (["M. Lindqvist", "Y. Brandt", "J. Quist"], True))
        self.assertEqual(
            [one.said for one in people_in("Janet Al-Roe and M. Brandt.")[0]], ["Janet Al-Roe", "M. Brandt"]
        )

    def test_the_people_before_a_title_in_quotation_marks(self):
        for entry in (
            "Lindqvist, Mira and Quist, Ian (1987). \u201cBoats of the north and their makers\u201d. In: Ponds "
            "and Lakes 5, pp. 1\u20139.",
            'Lindqvist, Mira and Quist, Ian, "Boats of the north and their makers," Ponds and Lakes 5, 1-9 (1987).',
        ):
            self.assertEqual(
                [one.said for one in authors_of(entry, *title_at(entry))[0]], ["Lindqvist, Mira", "Quist, Ian"], entry
            )

    def test_short_family_names_in_capitals(self):
        """ "XU, P. H." is Xu, though three capitals look like initials; "Smith, JR, Roe, A." is still Smith."""
        for said, people in (
            ("XU, P. H., FOX, J. T., LINDQVIST, M. and ROE, Z. ", ["XU, P. H", "FOX, J. T", "LINDQVIST, M", "ROE, Z"]),
            ("Smith, JR, Roe, A., Lee, AB, C. Fox", ["Smith, JR", "Roe, A", "Lee, AB", "C. Fox"]),
        ):
            self.assertEqual([one.said for one in people_in(said)[0]], people, said)

    def test_the_names_to_ask_for(self):
        for entry, names in (
            ("Lindqvist M, Brandt YT, Müller O, Xu L. Paper boats. J Ponds 2021.", ["lindqvist", "brandt", "muller"]),
            ("Mira Lindqvist. Paper boats of the north. 2021.", ["mira lindqvist"]),
            ("Lindqvist, M. (2021). Paper boats of the north. Ponds.", ["lindqvist"]),
            (
                "Ponds Team, Mira Lindqvist, and Yuki van der Brandt. Paper boats of the north. 2021.",
                ["lindqvist", "brandt"],
            ),
            ("World Pond Organization. Paper boats of the north. 2021.", []),
        ):
            self.assertEqual(families(entry, title_in(entry)), names, entry)


if __name__ == "__main__":
    unittest.main()
