# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""A work by its journal, its volume and its page."""

import unittest

from sayswhere.references.reading.numbers import of_physics
from sayswhere.references.telling.doubts import slips, wrong_with
from sayswhere.references.telling.wording import near
from tests.support.cases import WorksCase
from tests.support.stand_ins.records import record


class PlaceTests(WorksCase):
    def test_a_paper_in_another_journal(self):
        """The title, the people and the year are right, and the journal, the volume and the pages are those of another
        paper. Of two prints of one work that is taken which stands where the reference says."""
        by = [{"family": "Lindqvist", "given": "Mira"}, {"family": "Brandt", "given": "Yuki"}]
        entry = "Lindqvist M, Brandt Y. Glass boats on a frozen pond in winter. {}.".format
        self.services.known["10.1000/boats"] = {
            **record("Glass boats on a frozen pond in winter", "", 2021, "Journal of Ponds", "J Ponds", "5", "1-9"),
            "author": by,
        }
        for place, told in (
            ("J Ponds 2021;5:1-9", None),
            ("Annals of Kites 2021;12:120-31", ["Journal of Ponds 5:1-9", "Annals of Kites"]),
            ("Annals of Kites 2021;5:120-31", None),
            ("Pond Studies 2021;12:120-31", None),
            # it may be the short name, and what gives no volume may be no journal
            ("Annals of Kites 2021", None),
            ("arXiv preprint, 2021", None),
        ):
            work = self.resolved(entry(place))
            self.assertEqual((work["ids"], work["differs"].get("place")), ({"doi": "10.1000/boats"}, told), place)
        self.services.known["10.1000/again"] = {
            **record(
                "Glass boats on a frozen pond in winter", "", 2021, "Annals of Kites", "Ann Kites", "12", "120-31"
            ),
            "author": by,
        }
        # and a preprint
        self.services.known["10.1000/afirst"] = {
            **record("Glass boats on a frozen pond in winter", "", 2020, "", "", "", ""),
            "type": "posted-content",
            "author": by,
        }
        for place, number in (
            ("Ann Kites 2021;12:120-31", "10.1000/again"),
            ("J Ponds 2021;5:1-9", "10.1000/boats"),
            ("Reeds 2021;7:30-1", "10.1000/boats"),
        ):
            self.assertEqual(self.resolved(entry(place))["ids"], {"doi": number})

    def test_an_article_without_a_volume(self):
        """Its publisher has registered neither the volume nor the pages: the name of its journal is known all the same.
        SSRN keeps papers that are not printed yet, and is called a journal there."""
        for journal, short, told in (
            ("Journal of Ponds", "J Ponds", "Journal of Ponds"),
            ("SSRN Electronic Journal", "SSRN Journal", None),
        ):
            self.services.known["10.1000/boats"] = {
                **record("Glass boats on a frozen pond in winter", "Lindqvist", 2021, journal, short, "", ""),
                "type": "journal-article",
            }
            for place, name in (
                ("Annals of Kites 2021;12:120-31", "Annals of Kites"),
                ("J Ponds 2021;5:1-9", None),
                ("Annals of Kites 2021", None),
            ):
                work = self.resolved(f"Lindqvist M. Glass boats on a frozen pond in winter. {place}.")
                self.assertEqual(
                    (work["found"], work["differs"].get("place")),
                    (True, [told, name] if told and name else None),
                    (journal, place),
                )

    def test_the_place_alone(self):
        """Nobody has the title, and Crossref has not found the place among the words of the reference: it is asked for
        the place alone."""
        self.services.known["10.1000/scaling"] = record(
            "Scaling between the heat of ponds and their ice",
            "Brandt",
            2021,
            "Journal of Ponds",
            "J Ponds",
            "38",
            "026501",
        )
        entry = "Lindqvist M, et al. Relationship between paper boats and the thaw. J. Ponds 38, 026501 (2021)."
        work, there = (
            self.resolved(entry),
            {
                "volume": "38",
                "page": 26501,
                "title": "Scaling between the heat of ponds and their ice",
                "people": ["Brandt,"],
                "more": 0,
            },
        )
        self.assertEqual((work["found"], work["there"]), (False, there))
        self.assertIn(
            "Its journal, volume and page are those of \u201cScaling between the heat of ponds and their "
            "ice\u201d by Brandt",
            wrong_with({"outcome": "not-found", **work}, entry)[0],
        )
        self.assertNotIn("there", self.resolved(entry.replace("38, 026501", "38, 026502")))

    def test_the_place_of_a_physicist(self):
        """Crossref does not find a paper of the American Physical Society by its page, but its DOI is made of the
        place. Of a reference without a title nothing is told if somebody whom it names may have signed that work."""
        self.services.known["10.1103/physrevb.97.035107"] = {
            **record("Slow boats in layers of ice", "Brøndt", 2018, "Physical Review B", "Phys. Rev. B", "97", ""),
            "article-number": "035107",
        }
        for people, told in (("M. Lindqvist and P. Quist", True), ("P. Quist and A. Broendt", None)):
            work = self.resolved(f"{people}, Phys. Rev. B 97, 035107 (2018).")
            self.assertEqual(
                (work["found"], work.get("there") and work["there"]["title"]),
                (False, told and "Slow boats in layers of ice"),
                people,
            )
        work = self.resolved("A. Brøndt, Phys. Rev. B 97, 035107 (2018).")
        self.assertEqual(
            (work["found"], work["by"], work["ids"], work["other"]),
            (True, "place", {"doi": "10.1103/physrevb.97.035107"}, False),
        )
        for said, doi in (
            ("Phys. Rev. Mater. 6, 063403 (2022).", "materials.6.063403"),
            ("Phys. Rev. Lett., 96(5):050403, 2006.", "lett.96.050403"),
            ("Phys. Rev. D18 (1978) 2574.", "d.18.2574"),
            ("Phys. Rev. X 9 (2019) no.4, 041017", "x.9.041017"),
            ("PRL 71, 2272-2275 (1993).", "lett.71.2272"),
            ("Phys. Rev. 140, A1133 (1965)", ".140.a1133"),
            ("Physical Review Letters 106 (2) (2011) 026803", "lett.106.026803"),
            ("Phys. Rev. B: Condens. Matter Mater. Phys. 2008, 78, 054114.", "b.78.054114"),
            ("Phys. Rev. B 83, 140501(R) (2011)", "b.83.140501"),
        ):
            self.assertEqual(of_physics(f"M. Lindqvist, {said}"), f"10.1103/physrev{doi}", said)
        self.assertEqual(
            [
                of_physics(f"M. Lindqvist, {said}")
                for said in (
                    "Rev. Mod. Phys. 52, 393 (1980)",
                    "PRX Quantum 2, 030339 (2021)",
                    "J. Ponds 41, 033101 (2012)",
                    "Phys. Rev. Lett. 95(5), July 2005.",
                )
            ],
            ["10.1103/revmodphys.52.393", "10.1103/prxquantum.2.030339", "", ""],
        )

    def test_the_place_of_other_people(self):
        """One of four whom a reference without a title names has signed the paper that stands in its place: that is a
        paper of others, and is told. Two of four may be read badly."""
        self.services.known["10.1000/waves"] = {
            **record("Waves on a frozen pond", "", 2020, "Pond Letters", "Pond Lett.", "9", "e56038"),
            "author": [
                {"family": "Fox", "given": "Ravi"},
                {"family": "Berg", "given": "Anton"},
                {"family": "Quist", "given": "Pilar"},
            ],
        }
        for people, told in (
            ("M. Lindqvist, Y. Brandt, O. Fernsby, and P. Quist", "Waves on a frozen pond"),
            ("M. Lindqvist, A. Berg, O. Fernsby, and P. Quist", None),
        ):
            work = self.resolved(f"{people}, Pond Letters 9, e56038 (2020).")
            self.assertEqual((work["found"], work.get("there") and work["there"]["title"]), (False, told), people)
        # another part of the journal, another time, another journal
        for place in (
            "Pond Letters B 9, e56038 (2020)",
            "Pond Letters 9, e56038 (1987)",
            "Letters of the Boat Society 9, e56038 (2020)",
        ):
            self.assertNotIn("there", self.resolved(f"M. Lindqvist and Y. Brandt, {place}."), place)
            self.assertNotIn(
                "there",
                self.resolved(f"M. Lindqvist and Y. Brandt. The glass boats of the north and of the south. {place}."),
                place,
            )
        self.services.known["10.1000/waves"]["page"] = "56038"
        # another paper has the same number with an L
        self.assertEqual(
            [
                ("there" in self.resolved(f"M. Lindqvist and Y. Brandt, Pond Letters 9, {page} (2020)."))
                for page in ("56038", "e56038", "L56038")
            ],
            [True, True, False],
        )
        self.services.known["10.1000/waves"].update(title=["Issue information"], author=[])
        self.assertNotIn("there", self.resolved("M. Lindqvist and Y. Brandt, Pond Letters 9, e56038 (2020)."))

    def test_what_stands_where_a_paper_is_said_to(self):
        """The journal, the volume and the page lead to a paper by others and with another title: it is told, whether
        the paper itself is found or not. Of a paper that stands there itself nothing is told, though a note begins on
        the same page; nor of page 1, where there are many, nor of another volume."""
        self.services.known["10.1000/ponds"] = record(
            "The sleep of glass frogs by a lake", "Ostrom", 2023, "Annals of Kites", "Ann Kites", "12", "120-31"
        )
        entry = "Mira Lindqvist, Yuki Brandt, Otto Fernsby, Pilar Quist, and Ravi Fox. {}. {}.".format
        ours, there = (
            "Paper boats that cross a lake by themselves",
            {
                "volume": "12",
                "page": 120,
                "title": "The sleep of glass frogs by a lake",
                "people": ["Ostrom,"],
                "more": 0,
            },
        )
        for title, place, found, told in (
            (ours, "Annals of Kites, 12, 120-131, 2023", True, there),
            ("Moss on the roofs of old houses", "Ann. Kites, 12, 120-131, 2023", False, there),
            (ours, "Annals of Kites, 13, 120-131, 2023", True, None),
            (ours, "Annals of Moss, 12, 120-131, 2023", True, None),
            (ours, "Annals of Kites, 12, 1-9, 2023", True, None),
            (ours, "In ICLR, 2023", True, None),
        ):
            work = self.resolved(entry(title, place))
            self.assertEqual((work["found"], work.get("there")), (found, told), place)
        self.services.known["10.1000/note"] = record(
            "Glass boats on a frozen pond in winter", "Lindqvist", 2023, "Annals of Kites", "Ann Kites", "12", "120"
        )
        work = self.resolved("Lindqvist M. Glass boats on a frozen pond in winter. Ann Kites 2023;12:120.")
        self.assertEqual((work["ids"], work.get("there")), ({"doi": "10.1000/note"}, None))

    def test_a_paper_that_was_printed_long_after(self):
        """arXiv has it, and Crossref knows where it was printed, some years after the one that the reference gives with
        the journal, the volume and the pages of another paper. Of a conference that Crossref does not have this says
        nothing: a journal has printed the paper once more."""
        self.services.known["10.1000/boats"] = {
            **record(
                "Paper boats that cross a lake by themselves", "", 2026, "Journal of Ponds", "J Ponds", "5", "1-9"
            ),
            "author": [
                {"family": who.split()[1], "given": who.split()[0]}
                for who in ("Mira Lindqvist", "Yuki Brandt", "Otto Fernsby", "Pilar Quist", "Ravi Ostrom")
            ],
        }
        entry = (
            "Mira Lindqvist, Yuki Brandt, Otto Fernsby, Pilar Quist, and Ravi Ostrom. Paper boats that cross a lake "
            "by themselves. {}."
        ).format
        for place, told in (
            ("Annals of Kites, 12:120-131, 2023", ["Journal of Ponds 5:1-9", "Annals of Kites"]),
            ("Journal of Ponds, 5:1-9, 2023", None),
            ("Advances in Neural Information Processing Systems, 35:120-131, 2023", None),
            ("In ICLR, 2023", None),
        ):
            work = self.resolved(entry(place))
            self.assertEqual((work["found"], work["differs"].get("place")), (True, told), place)

    def test_a_paper_of_another_year(self):
        """The title, the people, the journal, the volume and the page are right, and the year is many years off: it is
        that paper, and its year is told. Another print of it, of another place, is not taken for it by its title alone.
        """
        by = [{"family": "Lindqvist", "given": "Mira"}, {"family": "Brandt", "given": "Yuki"}]
        self.services.known["10.1000/first"] = {
            **record(
                "Glass boats on a frozen pond in winter", "", 1986, "Notes on Ponds", "Notes Ponds", "11", "14-24"
            ),
            "author": by,
        }
        self.services.known["10.1000/boats"] = {
            **record("Glass boats on a frozen pond in winter", "", 1988, "Journal of Ponds", "J Ponds", "21", "61-72"),
            "author": by,
        }
        entry = "Lindqvist M, Brandt Y. Glass boats on a frozen pond in winter. {}.".format
        work = self.resolved(entry("J Ponds 2002;21:61-72"))
        self.assertEqual(
            (work["found"], work["ids"], work["differs"].get("year"), work["differs"].get("place")),
            (True, {"doi": "10.1000/boats"}, 1988, None),
        )
        self.assertFalse(self.resolved(entry("J Ponds 2002;7:30-1"))["found"])

    def test_a_short_title_at_its_place(self):
        """A paper with a title of two words is known by its journal, its volume and its page. That title stands in the
        reference, so the work is no other, however much there is beside it: whole first names, and a remark."""
        people = [
            {"family": "Quist", "given": "Pilar"},
            {"family": "Ostrom", "given": "Ravi"},
            {"family": "Yamada", "given": "Takao"},
        ]
        self.services.known["10.1000/sheaves"] = {
            **record("Paper sheaves", "", 2016, "Compositions of Ponds", "Compos Ponds", "152", "1851-1898"),
            "author": people,
        }
        for title, other in (
            ("Paper sheaves", False),
            ("(Paper sheaves)", False),
            ("Whispering bridges across northern rivers", True),
        ):
            work = self.resolved(
                f"Pilar Quist, Ravi Ostrom, and Takao Yamada, {title}, Compos. Ponds 152 (2016), no. 9, 1851\u20131898, With two appendices by Bo Lee."
            )
            self.assertEqual((work["ids"].get("doi"), bool(work.get("other"))), ("10.1000/sheaves", other), title)

    def test_a_source_without_a_title(self):
        """By its first author, journal, year, volume and first page: all of them must agree."""
        for entry in (
            "Virtanen et al., Agronomy 1999;3:44",
            "O. Virtanen, Agron. 3, 44-50 (1999).",
            "Virtanen, Agronomy 3 (1999) 44",
        ):
            work = self.resolved(entry)
            self.assertEqual(
                (work["found"], work["ids"].get("doi"), work.get("by"), work.get("other")),
                (True, "10.1000/barley", "place", False),
                entry,
            )
        for entry in (
            "Virtanen et al., Agronomy 1999;3:45",
            "Virtanen et al., Agronomy 1999;4:44",
            "Virtanen et al., Agronomy 2009;3:44",
            "Koskinen et al., Agronomy 1999;3:44",
            "Virtanen et al., Lancet 1999;3:44",
        ):
            self.assertFalse(self.resolved(entry)["found"], entry)
        stretched = self.resolved(
            "Virtanen O. Barley cures every known disease of horses, cows and people. Agronomy 1999;3:44-50."
        )
        # the place is right and he who has signed it, and the title is another
        self.assertEqual(stretched.get("other"), "title")
        self.assertIs(
            self.resolved(
                "Virtanen O, Roe A. Barley cures every known disease of horses, cows and people. Agronomy 1999;3:44-50."
            ).get("other"),
            True,
        )

    def test_a_source_without_a_title_and_with_a_mistake(self):
        """The work is known though its page is another one, or missing, if two or more are named and all of them have
        signed it; the page is told. A work in another journal is only offered, though the author, the year, the volume
        and the page are those of the reference."""
        self.services.known["10.1000/waves"] = {
            **record("Waves on a frozen pond", "", 2001, "Pond Physics Letters", "Pond Phys. Lett.", "12", "354-358"),
            "author": [
                {"family": "Lindqvist", "given": "Mira"},
                {"family": "Brandt", "given": "Yuki"},
                {"family": "Ostrom", "given": "Ravi"},
            ],
        }
        self.services.known["10.1000/number"] = record(
            "Changes in the number of boats", "Quist", 1926, "Harbour", "Harb.", "118", "558-560"
        )
        for people, place, told in (
            ("M. Lindqvist, Y. Brandt, and R. Ostrom", "12, 345 (2001)", {"page": "354-358"}),
            ("M. Lindqvist and Y. Brandt", "12, 356 (2001)", {}),
            ("M. Lindqvist, Y. Brandt, and R. Ostrom", "12 (2001)", {}),
            ("M. Lindqvist and O. Fernsby", "12, 345 (2001)", None),
            ("M. Lindqvist", "12, 345 (2001)", None),
            ("M. Lindqvist and Y. Brandt", "13, 345 (2001)", None),
        ):
            work = self.resolved(entry := f"{people}, Pond Phys. Lett. {place}.")
            self.assertEqual((work["found"], work.get("differs")), (told is not None, told), entry)
            self.assertEqual(slips(work, entry), ["the services have it on page 354-358"] if told else [], entry)
        work = self.resolved("V. Quist, Proceedings of the Pond Society 118, 558 (1926).")
        self.assertEqual(
            (work["found"], near(work)),
            (
                False,
                "Crossref has a work of this author with the same year, volume and page in another journal, "
                "Harbour 118:558-560: \u201cChanges in the number of boats\u201d by Quist, 1926",
            ),
        )
        self.assertEqual(self.resolved("V. Quist, Proceedings of the Pond Society 118, 559 (1926).").get("near"), None)
        # the number of a paper is no page, page 1 is that of a copy, and a service has the volume before the number
        for page, said in (("107250", "345"), ("1-9", "345"), ("354-358", "107250"), ("12_345", "345")):
            self.services.known["10.1000/waves"]["page"] = page
            work = self.resolved(f"M. Lindqvist, Y. Brandt, and R. Ostrom, Pond Phys. Lett. 12, {said} (2001).")
            self.assertEqual((work["found"], work["differs"]), (True, {}), page)

    def test_a_journal_by_its_first_letters(self):
        """As astronomers write: "MNRAS", "ARA&A", and "ApJL" for the letters that stand in the journal itself."""
        for title, journal, short, volume, page, place in (
            (
                "The first ponds",
                "Monthly Notices of the Royal Astronomical Society",
                "Mon. Not. R. Astron. Soc.",
                "457",
                "3356-3371",
                "MNRAS, 457, 3356",
            ),
            (
                "The first lakes",
                "Annual Review of Astronomy and Astrophysics",
                "Annu. Rev. Astron. Astrophys.",
                "42",
                "79-118",
                "ARA&A, 42, 79",
            ),
            ("The first seas", "The Astrophysical Journal", "ApJ", "527", "L5-L8", "ApJL, 527, L5"),
        ):
            self.services.known["10.1000/first"] = record(title, "Lindqvist", 2016, journal, short, volume, page)
            self.assertEqual(
                self.resolved(f"Lindqvist, M., & Brandt, Y. 2016, {place}")["ids"], {"doi": "10.1000/first"}, place
            )


if __name__ == "__main__":
    unittest.main()
