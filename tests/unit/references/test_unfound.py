# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""What the person is told of a reference that nobody has: who else cites it, what stands in its place, the closest
work."""

import unittest

from sayswhere.references.telling.wording import near
from tests.support.telling import ASKED, BOATS, PEOPLE, SAID, ToldCase


class UnfoundTests(ToldCase):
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


if __name__ == "__main__":
    unittest.main()
