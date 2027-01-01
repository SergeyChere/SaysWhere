# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 SergeyChere
"""What the person is told that is wrong with a reference: other authors, another place, two that are mixed up."""

import unittest

from sayswhere.references.comparing.comparison import compare
from sayswhere.references.telling.mixing import mixed_up
from sayswhere.references.telling.wording import signed
from tests.support.telling import ASKED, BOATS, PEOPLE, SAID, ToldCase


class WrongTests(ToldCase):
    def test_who_signs(self):
        for people, more, said in (
            (["Lindqvist, Mira"], 0, "Mira Lindqvist"),
            (["Lindqvist,", "Y. Brandt"], 0, "Lindqvist and Y. Brandt"),
            (BOATS["people"][:4], 0, "Mira Lindqvist, Yuki Brandt, Otto Fernsby and Pilar Quist"),
            (BOATS["people"], 0, "Mira Lindqvist, Yuki Brandt, Otto Fernsby and 2 others"),
            (BOATS["people"][:3], 1, "Mira Lindqvist, Yuki Brandt, Otto Fernsby and 1 other"),
            ([], 0, ""),
        ):
            self.assertEqual(signed(people, more), said)

    def test_a_right_reference(self):
        self.assertEqual(self.found(f"{PEOPLE} {SAID} J Ponds 2021;3:4-9."), ([], [], ""))

    def test_other_authors(self):
        """Two of them, or a third, are more than a slip; one in a long list, a word of the title, a year are told apart
        from that."""
        wrong, small, hand = self.found(f"Lindqvist M, Zhou W, Berg H. {SAID} J Ponds 2021;3:4-9.")
        self.assertEqual(
            (wrong, small, hand),
            (
                [
                    "The work with this title is by Mira Lindqvist, Yuki Brandt, Otto Fernsby and 2 others. The "
                    "reference names others: Zhou W, Berg H"
                ],
                ["2 of its authors are not named"],
                "",
            ),
        )
        self.assertEqual(
            self.found(f"{PEOPLE[:-1]}, Zhou W. {SAID} J Ponds 2021;3:4-9."),
            ([], ["Zhou W is none of its authors, who are Mira Lindqvist, Yuki Brandt, Otto Fernsby and 2 others"], ""),
        )

    def test_another_first_name(self):
        """It is told how the record calls the author who has that place in the list."""
        self.assertEqual(
            self.found(
                f"Mira Lindqvist, Yuki Brandt, Anton Fernsby, Pilar Quist, and Ravi Ostrom. {SAID} J Ponds 2021;3:4-9."
            ),
            ([], ["Anton Fernsby is called Otto Fernsby there"], ""),
        )
        wrong, small, _ = self.found(
            f"Mira Lindqvist, Jun Brandt, Anton Fernsby, Pilar Quist, and Ravi Ostrom. {SAID} J Ponds 2021;3:4-9."
        )
        self.assertEqual(
            (wrong, small),
            (
                [
                    "The work with this title is by Mira Lindqvist, Yuki Brandt, Otto Fernsby and 2 others. The "
                    "reference names others: Jun Brandt (Yuki Brandt there), Anton Fernsby (Otto Fernsby there)"
                ],
                [],
            ),
        )

    def test_two_that_are_mixed_up(self):
        """What one reference has otherwise than its work stands in another one of the list: the people, the place, or
        the title of the work to which its number leads. One person proves nothing, for people write more than one
        paper, nor does another first name."""
        kites = {
            "title": "How paper kites are steered by children",
            "people": ["Berg, Anton", "Zhou, Wei"],
            "year": 2021,
            "journal": "Annals of Kites | Ann Kites",
            "volume": "12",
            "pages": "120-31",
        }
        boats, written = (
            {**BOATS, "journal": "Journal of Ponds | J Ponds", "volume": "3", "pages": "4-9"},
            "Berg A, Zhou W. How paper kites are steered by children. Ann Kites 2021;12:120-31.",
        )
        others = [
            ("[5]", {"people": ["Fox, Ida"]}, "Fox I. Moss. Oslo Press; 1961."),
            ("[6]", {"people": kites["people"], "title": kites["title"]}, written),
        ]

        def found(entry, **more):
            return mixed_up(
                {"title": BOATS["title"], "people": BOATS["people"], "differs": compare(boats, entry), **more},
                entry,
                others,
            )

        for entry, said in (
            (f"Berg A, Zhou W. {SAID} J Ponds 2021;3:4-9.", "the people whom it names are the authors of that one"),
            (f"{PEOPLE} {SAID} Ann Kites 2021;12:120-31.", None),
            (f"{PEOPLE} {SAID} J Ponds 2021;3:4-9.", ""),
            (f"{PEOPLE[:-1]}, Berg A. {SAID} J Ponds 2021;3:4-9.", ""),
            (f"Berg H, Zhou W. {SAID} J Ponds 2021;3:4-9.", ""),
            (f"{PEOPLE} {SAID} Kites Today 2021;7:1-3.", ""),
        ):
            self.assertEqual(
                found(entry),
                f"it may be mixed up with [6]: {said}"
                if said
                else "it may be mixed up with [6], which says the same of where it was printed"
                if said is None
                else "",
                entry,
            )
        self.assertEqual(
            found(f"{PEOPLE} {SAID} doi:10.1000/kites", title=kites["title"], other=True, differs={}),
            "it may be mixed up with [6], which has the title of that work",
        )

    def test_the_place_of_another_work(self):
        """The journal, the volume and the page that a reference gives are those of another work: of a paper that was
        found it is a slip; of one that nobody has it speaks against it, also where it is no wonder that nobody has it.
        """
        there, said = (
            {
                "volume": "3",
                "page": 4,
                "title": "Roads around a lake",
                "people": ["Quist, Pilar", "Ostrom, Ravi"],
                "more": 0,
            },
            "ts journal, volume and page are those of \u201cRoads around a lake\u201d by Pilar Quist and Ravi Ostrom",
        )
        entry = f"{PEOPLE} {SAID} J Ponds 2021;3:4-9."
        self.assertEqual(
            self.told(entry, found=True, title=BOATS["title"], people=BOATS["people"], differs={}, there=there),
            ([], [f"i{said}"], ""),
        )
        nowhere = "No work with this title was found at Crossref, arXiv, Europe PMC or Open Library"
        self.assertEqual(
            self.told(entry, outcome="not-found", found=False, why=ASKED, there=there),
            ([f"{nowhere}. I{said}"], [], ""),
        )
        self.assertEqual(
            self.told(entry.replace("2021;", "1961;"), outcome="not-found", found=False, why=ASKED, there=there),
            ([f"I{said}"], [], ""),
        )
        self.assertEqual(
            self.told(
                entry,
                outcome="not-found",
                found=False,
                why=ASKED,
                there=there,
                journal={"at": "Crossref", "name": "Journal of Ponds", "year": 2021, "papers": 2100, "all": True},
            )[0],
            [
                f"{nowhere}, though Crossref has 2100 papers that Journal of Ponds printed in 2021; page 4 of its volume 3 is in \u201cRoads around a lake\u201d by Pilar Quist and Ravi Ostrom"
            ],
        )

    def test_a_record_without_a_number(self):
        """OpenAlex has gathered it from a page, and its authors with it: that another one stands there proves
        little."""
        wrong, small, _ = self.closest(
            f"{PEOPLE} {SAID} 5th International Conference on Ponds, Oslo, 2021.",
            {**BOATS, "people": ["Avenue, K. Harbour"]},
            take="",
        )
        self.assertEqual(
            (wrong, small),
            ([], ["OpenAlex has a work with this title by K. Harbour Avenue, 2021; the reference gives other authors"]),
        )

    def test_a_notice_that_is_registered_twice(self):
        one = {"type": "expression_of_concern", "label": "Expression of concern", "date": "2026-06-11"}
        self.assertEqual(
            self.told(SAID, outcome="read", found=True, notices=[one, one, {**one, "date": "2026-07-01"}])[0],
            ["Expression of concern, 2026-06-11", "Expression of concern, 2026-07-01"],
        )
        bare = {**one, "date": ""}
        for notices, told in (([bare, one], "Expression of concern, 2026-06-11"), ([bare], "Expression of concern")):
            self.assertEqual(self.told(SAID, outcome="read", found=True, notices=notices)[0], [told])

    def test_numbers_and_notices(self):
        self.assertEqual(
            self.told(SAID, outcome="not-found", found=False, why="no such DOI"),
            (["It does not exist: no such DOI"], [], ""),
        )
        self.assertEqual(
            self.told(SAID, outcome="read", found=True, title="The birds of a city", other=True),
            (["Its number leads to another work: \u201cThe birds of a city\u201d"], [], ""),
        )
        self.assertEqual(
            self.told(SAID, outcome="read", found=True, title="The birds of a city", other="title", by="place"),
            (
                [
                    "Its journal, volume and page lead to a work of the same people with another title: "
                    "\u201cThe birds of a city\u201d"
                ],
                [],
                "",
            ),
        )
        self.assertEqual(
            self.told(
                SAID,
                outcome="read",
                found=True,
                notices=[
                    {"type": "retraction", "label": "Retraction", "date": "2019-07-26"},
                    {"type": "correction", "label": "Correction", "date": ""},
                ],
            )[0],
            ["Retraction, 2019-07-26"],
        )
        self.assertEqual(
            self.told("Roe A. Boats. arXiv:2407.XXXX, 2024.", outcome="not-found", found=False, why="not at Crossref")[
                0
            ][-1],
            "It is not finished: \u201c2407.XXXX\u201d stands in it",
        )


if __name__ == "__main__":
    unittest.main()
