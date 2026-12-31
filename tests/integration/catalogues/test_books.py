# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Books and their chapters."""

import unittest

from sayswhere.references.comparing.differences import differs
from tests.support.cases import WorksCase
from tests.support.stand_ins.records import record


class BookTests(WorksCase):
    def test_a_chapter(self):
        """Crossref has the titles of chapters with their numbers, which nobody cites."""
        self.services.known["10.1000/chapter"] = record(
            "Chapter 7. Proof Complexity and SAT Solving", "Buss", 2021, "Handbook", "Handbook", "336", "233-350"
        )
        self.assertEqual(
            self.resolved(
                "Buss S., Nordstrom J. Proof complexity and SAT solving. Handbook of Satisfiability, IOS Press, "
                "2021, 233-350."
            )["ids"].get("doi"),
            "10.1000/chapter",
        )

    def test_a_chapter_of_an_older_book(self):
        """Crossref has the number of the chapter before its title, and the year in which the file was made. Neither is
        a mistake of the reference."""
        self.services.known["10.1000/motives"] = {
            **record("5. Triangulated Categories of Ponds", "Quist", 2011, "Cycles of Ponds", "", "", "188-238"),
            "type": "book-chapter",
        }
        work = self.resolved(
            "Pilar Quist, Triangulated categories of ponds, Cycles of ponds, Ann. of Math. Stud., vol. 143, Oslo "
            "Univ. Press, 2000, pp. 188-238."
        )
        self.assertEqual(
            (work["found"], work["title"], differs(work["differs"])), (True, "Triangulated Categories of Ponds", False)
        )

    def test_a_book_of_the_same_name_by_somebody_else(self):
        """The year of a book says nothing, but who has written it does. "H." is the last word of "Quist, Adam H.", and
        not his family name."""
        self.services.known["10.1000/citrin"] = {
            **record("Deficiency of boats", "", 2017, "", "", "", ""),
            "type": "monograph",
            "author": [{"family": "Quist", "given": "Adam H."}, {"family": "Ostrom", "given": "Ravi"}],
        }
        work = self.resolved(
            "Adam, M.P., Berg, H.H., Fernsby, R.A., and Roe, B. (1993). Deficiency of boats. University of Oslo."
        )
        self.assertEqual((work["found"], work["ids"]), (False, {}))
        self.assertTrue(self.resolved("Quist AH, Ostrom R (1993). Deficiency of boats. Oslo: Moss.")["found"])

    def test_a_book(self):
        """Open Library has it, with one of its authors, and the year of the first print that it knows, which seldom is
        the first."""
        work = self.resolved("Fernsby H, Roe A. The gardener's almanac of moss. 3rd ed. Oslo Press; 1998.")
        self.assertEqual(
            (work["found"], work["by"], work["ids"], work["link"], differs(work["differs"])),
            (True, "title", {}, "https://openlibrary.org/works/OL5W", False),
        )
        self.assertTrue(self.resolved("Fernsby H. The gardener's almanac of moss. Oslo Press; 1952.")["found"])
        self.assertFalse(self.resolved("Quist P. The gardener's almanac of moss. Oslo Press; 1952.")["found"])

    def test_a_book_by_its_isbn(self):
        """Crossref has a chapter of it with the same number. What is not there may be at Open Library."""
        ours = {"ISBN": ["9780306406157"]}
        for doi, title, kind in (("10.1000/b_1", "Of glass", "book-chapter"), ("10.1000/b", "Boats", "monograph")):
            self.services.known[doi] = {**record(title, "Quist", 1998, "", "", "", ""), "type": kind, **ours}
        self.assertEqual(self.works.book("9780306406157")["ids"], {"doi": "10.1000/b"})
        self.services.editions["ISBN:9780804429573"] = {
            "title": "Ponds",
            "subtitle": "a history",
            "authors": [{"name": "Mira Lindqvist"}],
            "publish_date": "March 2009",
            "url": "https://openlibrary.org/books/OL7M/Ponds",
        }
        work = self.works.book("9780804429573")
        self.assertEqual(
            (work["found"], work["title"], work["people"], work["year"], work["link"]),
            (True, "Ponds: a history", ["Mira Lindqvist"], 2009, "https://openlibrary.org/books/OL7M/Ponds"),
        )
        self.assertEqual(self.works.book("9783161484100")["why"], "not at Crossref or Open Library")
        self.services.failing["/crossref"] = [500] * 9
        self.assertEqual(self.works.book("9783161484100")["unreached"], "Crossref answered with an error (500)")

    def test_a_reference_with_an_isbn(self):
        """The book is found by it where its title is written in another way."""
        self.services.editions["ISBN:9780804429573"] = {
            "title": "Lakes & Ponds of the North",
            "authors": [{"name": "Mira Lindqvist"}],
            "publish_date": "2009",
            "url": "https://openlibrary.org/books/OL7M",
        }
        entry = "Lindqvist M. Lakes and ponds of the north. Oslo: Moss; 2009."
        self.assertFalse(self.resolved(entry)["found"])
        self.assertTrue(self.resolved(f"{entry} ISBN 978-0-8044-2957-3")["found"])

    def test_a_chapter_with_its_number(self):
        self.services.known["10.1000/chapter"] = {
            **record("Chapter 7. Proofs that a boat can be made of paper", "Lindqvist", 2021),
            "type": "book-chapter",
        }
        work = self.resolved(
            "Lindqvist M. Proofs that a boat can be made of paper. In: Handbook of Boats, 2nd ed., 2021."
        )
        self.assertEqual(
            (work["ids"].get("doi"), work["title"], differs(work["differs"])),
            ("10.1000/chapter", "Proofs that a boat can be made of paper", False),
        )


if __name__ == "__main__":
    unittest.main()
