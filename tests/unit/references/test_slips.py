# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Small differences and mistakes of the pen, which the person is told in small letters."""

import unittest

from sayswhere.references.comparing.comparison import compare
from sayswhere.references.telling.wording import near, offered
from tests.support.telling import ASKED, BOATS, PEOPLE, SAID, ToldCase


class SlipTests(ToldCase):
    def test_small_differences(self):
        for entry, small in (
            (
                f"{PEOPLE} {SAID.replace('lake', 'river')} J Ponds 2021;3:4-9.",
                "its title has \u201clake\u201d, not \u201criver\u201d",
            ),
            (
                f"{PEOPLE} {SAID.replace('Paper ', 'Small paper ')} J Ponds 2021;3:4-9.",
                "its title does not have \u201cSmall\u201d",
            ),
            (
                f"{PEOPLE} {SAID.replace('Paper boats', 'Boats')} J Ponds 2021;3:4-9.",
                "its title has \u201cPaper\u201d as well",
            ),
            (f"Lindqvist M, Brandt Y. {SAID} J Ponds 2021;3:4-9.", "3 of its authors are not named"),
            (f"{SAID} J Ponds 2021;3:4-9.", "none of its authors is named"),
            (f"{PEOPLE} {SAID} J Ponds 2016;3:4-9.", "it is of 2021"),
        ):
            self.assertEqual(self.found(entry), ([], [small], ""), entry)
        for people, small in (
            ("Lindqvst M, Brandt Y, Fernsby O, Quist P, Ostrom R.", ["Lindqvst M is spelt Mira Lindqvist there"]),
            (
                "Lindqvst M, Brand Y, Fernsby O, Quist P, Ostrom R.",
                ["Lindqvst M is spelt Mira Lindqvist there", "Brand Y is spelt Yuki Brandt there"],
            ),
            (
                "Lindqvst M, Brand Y, Fersby O, Quist P, Ostrom R.",
                ["Lindqvst M, Brand Y, Fersby O are spelt otherwise there"],
            ),
        ):
            self.assertEqual(self.found(f"{people} {SAID} J Ponds 2021;3:4-9."), ([], small, ""), people)
        elsewhere = {**BOATS, "journal": "Annals of Kites | Ann Kites", "volume": "12", "pages": "120-31"}
        self.assertEqual(
            self.found(f"{PEOPLE} {SAID} J Ponds 2021;3:4-9.", elsewhere),
            ([], ["the services have it in Annals of Kites 12:120-31, not in J Ponds"], ""),
        )
        here = {**BOATS, "kind": "article", "journal": "Journal of Ponds", "volume": "12", "pages": "120-31"}
        for place, small in (
            ("3:44-9", ["the services have it in volume 12 and on page 120-31"]),
            ("3:120-31", ["the services have it in volume 12"]),
            ("12:44-9", ["the services have it on page 120-31"]),
            ("12:120-31", []),
        ):
            self.assertEqual(self.found(f"{PEOPLE} {SAID} J Ponds 2021;{place}.", here), ([], small, ""), place)

    def test_mistakes_of_the_pen(self):
        """In the title: the work is told, and that the reference has it with mistakes; with other people it is none of
        theirs. The others that may be meant are told as well."""
        said = (
            "arXiv has \u201cPaper boats that cross a lake by themselves\u201d by Mira Lindqvist, Yuki Brandt, Otto "
            "Fernsby and 2 others, 2021; the reference gives this title with mistakes"
        )
        entry, near_ = (
            "{} Papr boats that corss a lake by thmselves. J Ponds 2021;3:4-9.",
            {
                "at": "arXiv",
                "title": BOATS["title"],
                "people": BOATS["people"][:3],
                "more": 2,
                "year": 2021,
                "kind": "",
                "take": "arXiv:2101.00077",
                "misspelt": True,
            },
        )
        for people, told in ((PEOPLE, ([], [said], "")), ("Zhou W, Berg H.", ([f"{said}, other authors"], [], ""))):
            one = {**near_, "differs": compare(BOATS, entry.format(people))}
            self.assertEqual(
                self.told(entry.format(people), outcome="not-found", found=False, why=ASKED, near=one), told, people
            )
        self.assertEqual(
            offered(
                {
                    "near": one,
                    "also": [
                        {
                            "at": "Crossref",
                            "title": "Glass boats",
                            "people": ["Fox, Cy"],
                            "more": 0,
                            "year": 2020,
                            "take": "10.1000/glass",
                        }
                    ],
                }
            ),
            [
                {"says": f"{said}, other authors", "take": "arXiv:2101.00077"},
                {"says": "Crossref has \u201cGlass boats\u201d by Cy Fox, 2020 as well", "take": "10.1000/glass"},
            ],
        )
        self.assertEqual(offered({}), [])
        self.assertEqual(
            near({"near": {**near_, "signed": True, "differs": {"title": [[BOATS["title"], "Ships of ice"]]}}}),
            "arXiv has another title of the same people, \u201cPaper boats that cross a lake by themselves\u201d "
            "by Mira Lindqvist, Yuki Brandt, Otto Fernsby and 2 others, 2021",
        )


if __name__ == "__main__":
    unittest.main()
