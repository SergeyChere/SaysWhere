# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""A work whose people stand otherwise in the reference, or not at all."""

import unittest

from sayswhere.references.comparing.differences import differs, heavy
from tests.support.cases import WorksCase
from tests.support.stand_ins.records import record


class PeopleTests(WorksCase):
    def test_other_authors(self):
        """The title of a real paper with other people beside its first author: it is the paper that is meant, however
        it is found, and what differs is told."""
        self.services.known["10.1000/ponds"] = {
            **record("Glass boats on a frozen pond", "Lindqvist", 2021),
            "author": [
                {"family": "Lindqvist", "given": "Mira"},
                {"family": "Brandt", "given": "Yuki"},
                {"family": "Ostrom", "given": "Ravi"},
            ],
        }
        for entry in (
            "Lindqvist M, Zhou W, Berg H. Glass boats on a frozen pond. J Neurol 2021;5:1-9.",
            "Lindqvist M, Zhou W, Berg H. Glass boats on a frozen pond. J Neurol 2021;5:1-9. doi:10.1000/ponds",
        ):
            work = self.resolved(entry)
            self.assertEqual(
                (work["found"], work["ids"]["doi"], work["differs"]["others"], heavy(work["differs"]), work["people"]),
                (
                    True,
                    "10.1000/ponds",
                    ["Zhou W", "Berg H"],
                    True,
                    ["Lindqvist, Mira", "Brandt, Yuki", "Ostrom, Ravi"],
                ),
                entry,
            )
        work = self.works.known(
            {"arxiv": "2201.00077"},
            "Lindqvist M, Zhou W, Berg H. Paper boats that cross a lake by themselves. arXiv:2201.00077",
        )
        self.assertEqual((work["differs"]["others"], work.get("other")), (["Zhou W", "Berg H"], False))

    def test_a_reference_that_names_nobody(self):
        """Its long title is that of one work, whoever has signed that, and it is told that none of them is named; a
        title of a few words is that of many works, and so is that of a page of the web. An office that stands before
        the title is somebody."""
        self.services.known.update(
            {
                "10.1000/census": record(
                    "Pondcentral 2021: boats of paper and new counts of frogs",
                    "Lindqvist",
                    2021,
                    "Journal of Ponds",
                    "J Ponds",
                    "49",
                    "212-20",
                ),
                "10.1000/short": record("Counts of frogs", "Lindqvist", 2021),
            }
        )
        work = self.resolved(
            "Pondcentral 2021: boats of paper and new counts of frogs. Journal of Ponds, 49:212-220, 2021."
        )
        self.assertEqual(
            (work["found"], work["ids"], work["differs"]), (True, {"doi": "10.1000/census"}, {"unsigned": True})
        )
        for entry in (
            "Counts of frogs. Journal of Reeds, 7:30-41, 2021.",
            "Pondcentral 2021: boats of paper and new counts of frogs. Accessed 12 May 2021.",
            "World Pond Organization. Pondcentral 2021: boats of paper and new counts of frogs. Journal of "
            "Ponds, 49:212-220, 2021.",
        ):
            self.assertFalse(self.resolved(entry)["found"], entry)

    def test_a_name_that_has_lost_a_letter(self):
        """The files of one publisher have a space without a break where a letter with an accent was: "Mu oz"."""
        people = [
            {"family": "Mu\u00a0oz", "given": "Octavio"},
            {"family": "N\u00a0jera-Ca\u00a0ada", "given": "Ram\u00a0n"},
            {"family": "van\u00a0der\u00a0Quist", "given": "Pilar"},
            {"family": "Dem\u00a0yan", "given": "Bohdan I"},
        ]
        self.services.known["10.1000/spins"] = {
            **record("Kernels of the boats of ponds", "", 2003, "J Ponds", "J Ponds", "36", "4677"),
            "author": people,
        }
        for named, right in (
            ("O. Muñoz, R. Nájera-Cañada, P. van der Quist, and B. I. Dem\u2019yan", True),
            ("O. Moss, R. Lee, P. van der Berg, and B. I. Dent", False),
        ):
            work = self.resolved(
                f"{named}. Kernels of the boats of ponds. J Ponds, 36(16):4677, 2003. doi: 10.1000/spins."
            )
            self.assertEqual(differs(work["differs"]), not right, named)

    def test_a_record_without_an_author(self):
        """The volume of the conference, a chapter called by a few words of the title, a law of another year: none of
        them is the work."""
        self.services.known.update(
            {
                f"10.1000/{n}": {**record(title, "", 2021), "author": []}
                for n, title in enumerate(
                    (
                        "Proceedings of the 5th Conference on Ponds",
                        "Ponds of the north",
                        "Rules for boats on ponds of the north",
                    )
                )
            }
        )
        for entry in (
            "Mira Lindqvist. How paper boats cross the ponds of the north. In Proceedings of the 5th Conference "
            "on Ponds, 2021.",
            "World Pond Organization. Rules for boats on ponds of the north, 1998.",
        ):
            self.assertFalse(self.resolved(entry)["found"], entry)
        self.assertEqual(
            self.resolved("World Pond Organization. Rules for boats on ponds of the north, 2021.")["ids"],
            {"doi": "10.1000/2"},
        )
        # all its words are there, in another order, and some in the name of the journal
        self.services.known["10.1000/words"] = {
            **record("Pond Boats: Modelling for Early Spring", "", 2021),
            "author": [],
        }
        self.assertFalse(
            self.resolved(
                "Lindqvist M, Brandt Y. Boats on a pond: early systems for spring. Environmental Modelling "
                "2021;140:105005."
            )["found"]
        )

    def test_a_name_in_two_scripts(self):
        """A publisher gives it in Latin letters and in Chinese ones at once."""
        self.services.known["10.1000/script"] = {
            **record(
                "Boats in the plasma of a pond",
                "",
                2024,
                "Pond Science and Technology",
                "Pond Sci. Technol.",
                "26",
                "104001",
            ),
            "author": [
                {"family": "LU \u8def", "given": "Mira \u5174\u5f3a"},
                {"family": "GAO \u9ad8", "given": "Yuki"},
            ],
        }
        work = self.resolved("Lu M, Gao Y 2024 Pond Science and Technology 26 104001")
        self.assertEqual((work["ids"], work["people"]), ({"doi": "10.1000/script"}, ["LU, Mira", "GAO, Yuki"]))


if __name__ == "__main__":
    unittest.main()
