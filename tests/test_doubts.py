# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""What the person is told of a reference itself: what is wrong with it, what is a little otherwise, what is to be looked up by
hand; each reference in one of these at most, and in words that say who was asked and what the answer was."""

import unittest

from sayswhere.references.comparing.comparison import compare
from sayswhere.references.telling.doubts import slips, unfound, wrong_with
from sayswhere.references.telling.mixing import mixed_up
from sayswhere.references.telling.wording import near, offered, signed

BOATS = {
    "title": "Paper boats that cross a lake by themselves",
    "people": ["Lindqvist, Mira", "Brandt, Yuki", "Fernsby, Otto", "Quist, Pilar", "Ostrom, Ravi"],
    "year": 2021,
}
PEOPLE, SAID = "Lindqvist M, Brandt Y, Fernsby O, Quist P, Ostrom R.", "Paper boats that cross a lake by themselves."
ASKED = "not at Crossref, arXiv, Europe PMC or Open Library"


class DoubtsTests(unittest.TestCase):
    def told(self, entry: str, **more) -> tuple[list[str], list[str], str]:
        """Of a reference and what is known of it: what is wrong, what is a little otherwise, what is to be looked up by
        hand."""
        return wrong_with(more, entry), slips(more, entry), unfound(more, entry)

    def found(self, entry: str, work: dict = BOATS) -> tuple:
        return self.told(
            entry, outcome="read", found=True, title=work["title"], people=work["people"], differs=compare(work, entry)
        )

    def closest(self, entry: str, work: dict = BOATS, take: str = "arXiv:2101.00077") -> tuple:
        one = {
            "at": "arXiv" if take else "OpenAlex",
            "title": work["title"],
            "people": work["people"][:3],
            "more": max(0, len(work["people"]) - 3),
            "year": work["year"],
            "kind": work.get("kind", ""),
            "take": take,
            "differs": compare(work, entry),
        }
        return self.told(entry, outcome="not-found", found=False, why=ASKED, near=one)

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

    def test_what_nobody_has(self):
        """A paper that no service has is told; a book, a report or a page may well be nowhere. So may an old paper, or
        one of a conference whose papers are seldom registered, and what says not even where it stands, unless OpenAlex
        was asked too. Nothing is told where a service did not answer."""
        nowhere = "No work with this title was found at Crossref, arXiv, Europe PMC or Open Library"
        for entry in (f"{PEOPLE} {SAID} J Ponds 2021;3:4-9.", f"Mira Lindqvist and Yuki Brandt. {SAID} In ICLR, 2023."):
            self.assertEqual(self.told(entry, outcome="not-found", found=False, why=ASKED), ([nowhere], [], ""), entry)
            self.assertEqual(
                self.told(entry, outcome="not-found", found=False, why=ASKED, missed=["arXiv"])[0], [], entry
            )
        old, small, bare, law = (
            f"Mira Lindqvist and Yuki Brandt. {SAID} In NIPS, 2014.",
            f"{PEOPLE} {SAID} J Ponds 1999;3:4-9.",
            f"Mira Lindqvist and Yuki Brandt. {SAID} 2023.",
            f"{PEOPLE} {SAID} Oslo Law Rev 2021;3:4-9.",
        )
        for entry in (
            old,
            small,
            bare,
            law,
            f"{PEOPLE} {SAID} Boats and tableaux (Oslo, 1988), Vol. Math. Boats, vol. 19, Springer, New York, 1990, pp. 46-58.",
            f"Mira Lindqvist and Yuki Brandt. {SAID} In British Machine Vision Conference, 2018.",
            f"Mira Lindqvist and Yuki Brandt. {SAID} In 30th USENIX Security Symposium, 2021.",
            f"Mira Lindqvist and Yuki Brandt. {SAID} Oslo Press, 2021.",
            f"Mira Lindqvist. {SAID} PhD thesis, 2021.",
            f"Mira Lindqvist. {SAID} https://ponds.example/boats, 2021.",
        ):
            self.assertEqual(
                self.told(entry, outcome="not-found", found=False, why=ASKED),
                (
                    [],
                    [],
                    f"Not found {ASKED[4:]}: check it by hand. Many books, reports, web sites and papers in other languages are not there",
                ),
                entry,
            )
        # archives that none of them knows
        for entry in (f"{PEOPLE} {SAID} certXiv:2612.00063, 2026.", f"{PEOPLE} {SAID} viXra:2612.0063, 2026."):
            self.assertEqual(self.told(entry, outcome="not-found", found=False, why=ASKED)[0], [], entry)
        # what stands at an address of its own is to be looked at there
        for link, wrong in (("https://ponds.example/j/39.htm", []), ("https://openreview.net/forum?id=S1", [nowhere])):
            self.assertEqual(
                self.told(
                    f"{PEOPLE} {SAID} J Ponds 2021;3:4-9. {link}", outcome="address", found=True, link=link, why=ASKED
                )[0],
                wrong,
                link,
            )
        # a journal of which the services have only some papers: this does not pass in silence
        link = "http://jmlr.org/papers/v23/1.html"
        some = {"at": "Crossref", "name": "Journal of Ponds", "year": 2021, "papers": 3, "all": False}
        # and a page of the web is there to be opened
        for entry, hand in (
            (f"{PEOPLE} {SAID} J Ponds 2021;3:4-9. {link}", "Not found at"),
            (f"Lindqvist M. {SAID} {link}, 2021.", ""),
        ):
            wrong, _, by_hand = self.told(entry, outcome="address", found=True, link=link, why=ASKED, journal=some)
            self.assertEqual((wrong, by_hand[:12]), ([], hand), entry)
        for entry, wrong in ((old, 0), (small, 0), (law, 0), (bare, 1)):
            self.assertEqual(
                len(
                    self.told(
                        entry,
                        outcome="not-found",
                        found=False,
                        why="not at Crossref, arXiv, OpenAlex, Europe PMC or Open Library",
                    )[0]
                ),
                wrong,
                entry,
            )
        # what is not printed yet nobody has, and of papers in other languages the services have few
        for entry in (
            f"{PEOPLE} {SAID} J Ponds 2021;3:4-9. (in Finnish)",
            f"{PEOPLE} {SAID} J Ponds, in press, 2024.",
            f"{PEOPLE} Los barcos de papel que cruzan un lago. J Ponds 2021;3:4-9.",
        ):
            wrong, _, hand = self.told(
                entry,
                outcome="not-found",
                found=False,
                why="not at Crossref, arXiv, OpenAlex, Europe PMC or Open Library",
            )
            self.assertEqual((wrong, hand[:12]), ([], "Not found at"), entry)

    def test_who_else_cites_it(self):
        """A paper from before December 2022 cannot have it from a language model: nothing is held against the
        reference, and the person is told where to look. A later one is a clue as well, and no more. Where it gives the
        work other authors, that is told."""
        entry, nowhere = (
            f"{PEOPLE} {SAID} J Ponds 2021;3:4-9.",
            "No work with this title was found at Crossref, arXiv, Europe PMC or Open Library",
        )
        one = {
            "at": "Europe PMC",
            "papers": 25,
            "since": "2021-12-01",
            "title": "A history of ponds",
            "people": ["Fox, Cy", "Hill, Gus"],
            "more": 0,
            "link": "https://doi.org/10.1000/ponds",
        }
        said = (
            "25 papers at Europe PMC cite it, the oldest of {}: \u201cA history of ponds\u201d by Cy Fox and Gus Hill"
        ).format

        def told(**more):
            return self.told(entry, outcome="not-found", found=False, why=ASKED, cited={**one, **more})

        self.assertEqual(told(), ([], [], f"Not found {ASKED[4:]}: check it by hand. {said(2021)}"))
        self.assertEqual(told(since="2024-02-01"), ([f"{nowhere}. {said(2024)}"], [], ""))
        self.assertEqual(
            told(since="2024-02-01", papers=1)[0],
            [
                f"{nowhere}. 1 paper at Europe PMC cites it, of 2024: \u201cA history of ponds\u201d by Cy Fox and Gus Hill"
            ],
        )
        self.assertEqual(
            told(differs={"others": ["Lindqvist M", "Brandt Y"], "met": 0, "of": 2}, signed=["Zhou, W.", "Berg, H."])[
                0
            ],
            [
                f"{nowhere}. {said(2021)}",
                "Other papers cite a work with this title by W. Zhou and H. Berg. The reference names others: "
                "Lindqvist M, Brandt Y",
            ],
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

    def test_what_the_journal_has(self):
        """That nobody has a paper tells something if a service has the others of its journal and year, and nothing if
        it has not. What stands in its place is told as well."""
        others = {"at": "Crossref", "name": "The Journal of Ponds", "year": 1999, "papers": 61, "all": True}
        there = {
            "volume": "3",
            "page": 4,
            "title": "Roads around a lake",
            "people": ["Quist, Pilar", "Ostrom, Ravi"],
            "more": 0,
        }
        said = (
            "No work with this title was found at Crossref, arXiv, Europe PMC or Open Library, though Crossref has "
            "61 papers that The Journal of Ponds printed in 1999"
        )
        for entry in (f"{PEOPLE} {SAID} J Ponds 1999;3:4-9.", f"{PEOPLE} {SAID} Journal of Ponds, 1999."):
            for more, behind in (
                ({}, ""),
                (
                    there,
                    "; page 4 of its volume 3 is in \u201cRoads around a lake\u201d by Pilar Quist and Ravi Ostrom",
                ),
                ({**there, "people": []}, "; page 4 of its volume 3 is in \u201cRoads around a lake\u201d"),
                ({"volume": "3", "volumes": ["11", "12"]}, ", in volume 11 and 12, not 3"),
            ):
                self.assertEqual(
                    self.told(entry, outcome="not-found", found=False, why=ASKED, journal={**others, **more}),
                    ([said + behind], [], ""),
                    entry,
                )
        wrong, _, hand = self.told(
            f"{PEOPLE} {SAID} J Ponds 2021;3:4-9.",
            outcome="not-found",
            found=False,
            why=ASKED,
            journal={**others, "year": 2021, "papers": 0, "all": False},
        )
        self.assertEqual((wrong, hand[:12]), ([], "Not found at"))

    def test_the_closest_work(self):
        """The very title with other people or of another year; or another title of the same people: a preprint may have
        been renamed since."""
        other = self.closest(f"Zhou W, Berg H. {SAID} J Ponds 2021;3:4-9.")
        self.assertEqual(
            other,
            (
                [
                    "arXiv has a work with this title by Mira Lindqvist, Yuki Brandt, Otto Fernsby and 2 others, "
                    "2021; the reference gives other authors"
                ],
                [],
                "",
            ),
        )
        self.assertEqual(
            self.closest(f"{PEOPLE} {SAID} J Ponds 2001;3:4-9."),
            (
                [],
                [
                    "arXiv has a work with this title by Mira Lindqvist, Yuki Brandt, Otto Fernsby and 2 others, "
                    "2021; the reference gives another year"
                ],
                "",
            ),
        )
        other = f"{PEOPLE} Boats of paper that swim over a lake by themselves. In ICLR, 2023."
        said = (
            "The closest that arXiv has is \u201cPaper boats that cross a lake by themselves\u201d by Mira "
            "Lindqvist, Yuki Brandt, Otto Fernsby and 2 others, 2021"
        )
        self.assertEqual(self.closest(other, {**BOATS, "kind": "preprint"}), ([], [said], ""))
        # one that was printed keeps its title
        self.assertEqual(
            self.closest(other),
            (["No work with this title was found at Crossref, arXiv, Europe PMC or Open Library"], [], ""),
        )
        self.assertEqual(near({}), "")
        ice = {
            "at": "Crossref",
            "title": "Ships of ice",
            "people": BOATS["people"][:3],
            "more": 2,
            "year": 2021,
            "kind": "preprint",
            "take": "10.1000/ice",
            "differs": {"title": [["Ships of ice", BOATS["title"]]]},
        }
        nowhere, said = (
            "No work with this title was found at Crossref, arXiv, Europe PMC or Open Library",
            "Crossref has another title of the same people, \u201cShips of ice\u201d by Mira Lindqvist, Yuki "
            "Brandt, Otto Fernsby and 2 others, 2021",
        )
        for where, points, kind, told in (
            ("bioRxiv, 2021", 5.5, "preprint", ([], [said], "")),
            ("bioRxiv, 2021", 3.5, "preprint", ([nowhere], [], "")),
            ("J Ponds 2021;3:4-9", 5.5, "preprint", ([nowhere], [], "")),
            ("bioRxiv, 2021", 5.5, "", ([nowhere], [], "")),
        ):
            # no word of the old title is left
            self.assertEqual(
                self.told(
                    f"{PEOPLE} {SAID} {where}.",
                    outcome="not-found",
                    found=False,
                    why=ASKED,
                    near={**ice, "signed": points, "kind": kind},
                ),
                told,
                (where, points, kind),
            )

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

    def test_a_record_without_a_number(self):
        """OpenAlex has gathered it from a page, and its authors with it: that another one stands there proves little."""
        wrong, small, _ = self.closest(
            f"{PEOPLE} {SAID} 5th International Conference on Ponds, Oslo, 2021.",
            {**BOATS, "people": ["Avenue, K. Harbour"]},
            take="",
        )
        self.assertEqual(
            (wrong, small),
            ([], ["OpenAlex has a work with this title by K. Harbour Avenue, 2021; the reference gives other authors"]),
        )

    def test_a_book_with_the_title_of_another(self):
        """That is told, and no reproach: many books are called the same."""
        wrong, small, hand = self.closest(f"Zhou W. {SAID} Oslo: Moss; 2005.")
        self.assertEqual((wrong, small, hand[:12]), ([], [], "Not found at"))

    def test_a_title_with_a_word_told_otherwise(self):
        """ "in yig" is "in yttrium iron garnet", if all the people and the year are right: the paper is not missing. If
        a third of the title is another, or one of the people, it is."""
        work = {
            **BOATS,
            "title": "Paper boats that cross a lake of the north by themselves in yttrium iron garnet",
            "kind": "article",
        }
        for people, title, nowhere in (
            (PEOPLE, "Paper boats that cross a lake of the north by themselves in yig.", False),
            (
                PEOPLE.replace("Brandt Y", "Xu O"),
                "Paper boats that cross a lake of the north by themselves in yig.",
                True,
            ),
            (PEOPLE, "Paper boats that cross a lake in yig, and what it means for the core of the pond.", True),
        ):
            wrong, small, _ = self.closest(f"{people} {title} J Ponds 2021;3:4-9.", work)
            self.assertEqual(
                (any("No work with this title" in one for one in wrong), bool(small)), (nowhere, not nowhere), title
            )

    def test_a_journal_that_nobody_has_heard_of(self):
        """None of its papers can be there, so that this one is not there says nothing; that the journal is unknown is
        told."""
        entry = f"{PEOPLE} {SAID} Oslo Factory Review 2021;3:4-9."
        self.assertEqual(
            self.told(entry, outcome="not-found", found=False, why=ASKED, unheard="Oslo Factory Review"),
            (
                [],
                [],
                f"Not found {ASKED[4:]}: check it by hand. None of them knows a journal called \u201cOslo Factory Review\u201d",
            ),
        )

    def test_a_notice_that_is_registered_twice(self):
        one = {"type": "expression_of_concern", "label": "Expression of concern", "date": "2026-06-11"}
        self.assertEqual(
            self.told(SAID, outcome="read", found=True, notices=[one, one, {**one, "date": "2026-07-01"}])[0],
            ["Expression of concern, 2026-06-11", "Expression of concern, 2026-07-01"],
        )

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
