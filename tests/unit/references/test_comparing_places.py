# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The year, the journal, the volume and the page of a reference beside those of the record."""

import unittest

from sayswhere.references.comparing.differences import differs
from sayswhere.references.comparing.journals import elsewhere, may_be_one
from tests.support.comparing import BOATS, SAID, CompareCase


class ComparingPlacesTests(CompareCase):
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


if __name__ == "__main__":
    unittest.main()
