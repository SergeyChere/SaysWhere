# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Where a list of references ends, by the words of a line: a sentence, the name of a section, or more of an entry."""

import unittest

from sayswhere.files.ending import End, belongs
from sayswhere.files.sections import is_outside
from sayswhere.files.speaking import speaks, stands_alone


class EndingTests(unittest.TestCase):
    def test_a_sentence(self):
        for line in (
            "The boats were let go in the evening, and looked at in the morning.",
            "In 2021, we began once more with twenty of them.",
            "Forty boats of glass sink in the first night",
            "M.R. was paid by the Bay.",
            "\u201cWe have never seen so many boats,\u201d said one of them in 2021.",
            "Ponds (https://ponds.example.org) is a program for those who build boats.",
            "Die Boote wurden im Winter 2021 von Hand gebaut.",
        ):
            self.assertTrue(speaks(line), line)

    def test_names_and_titles_are_no_sentence(self):
        for line in (
            "Roe A, Brandt Y. What the ducks have seen in winter. J Ponds 2001;4:14-19.",
            "van der Berg P. Boats that sink in the night. J Ponds 2002;5:1-9.",
            "He XD, Zhou XY (2011) Boats of paper and those who build them. J Ponds 21:203-231.",
            "Was, Gary S. 2016. Boats and ponds. Oslo Press.",
            "The boats development team. (2020). Boats, a program. https://boats.example.org",
            "Office of the Lakes and Ponds. What is known of boats. Oslo; 2010.",
            "https://boats.example.org/paper",
        ):
            self.assertFalse(speaks(line), line)

    def test_what_no_entry_begins_with(self):
        for line in (
            "Acknowledgements",
            "ACKNOWLEDGMENTS: We thank the ducks.",
            "Authors\u2019 contributions",
            "5. Declaration of competing interests",
            "Data availability statement",
            "Fig 1. The pond",
            "S2 Table. The boats",
            "Received 3 March 2026; accepted 5 June 2026",
            "* Corresponding author: mira@bay.example.org",
            "\u2217Present address: Department of Ducks, University of the Bay",
            "Вклад авторов",
            "Конфлікт інтересів",
            "Danksagung",
            "Conflits d\u2019intérêts",
        ):
            self.assertTrue(is_outside(line), line)
        for line in (
            "Box GEP. Boats and statistics. J Ponds 1976;1:791-799.",
            "Methods of the Lake Office. Boats. Oslo; 2010.",
            "Support Boats International. Ponds. 1998.",
            "Figueroa M. Boats. J Ponds 2010;1:1-9.",
        ):
            self.assertFalse(is_outside(line), line)

    def test_a_heading_and_an_address_stand_alone(self):
        for line in ("The second winter", "6. Outlook", "2 Institute of Ducks, University of the Bay, Oslo"):
            self.assertTrue(stands_alone(line), line)
        self.assertFalse(stands_alone("J Ponds 2001;4:14-19."))

    def test_more_of_an_entry(self):
        """The more the page says that an entry has ended, the less a line may be."""
        whole, names = "Roe A. Boats of paper. J Ponds 2001;4:14-19.", "Roe A, Brandt Y, & others. (2001)."
        for said, line, up_to in (
            (whole, "The boats of the second winter were built by hand.", End.OPEN),
            (whole, "Reprinted: Oslo Press, 2010.", End.MAYBE),
            (names, "Boats that sink in the first night. J Ponds, 4, 14-19.", End.LIKELY),
            ("Roe A. Boats of", "paper. J Ponds 2001;4:14-19.", End.SURE),
            ("Roe A. Boats of paper.", "J Ponds 2001;4:14-19.", End.SURE),
            (f"{whole} Available from:", "https://boats.example.org/paper", End.SURE),
            (f"{whole} https://doi.org/10.", "1000/paper", End.SURE),
            (whole, "Accessed 5 May 2019.", End.SURE),
            (whole, "https://boats.example.org/of-the-authors", End.LIKELY),
        ):
            self.assertEqual([end for end in End if belongs(said, line, end)], list(End)[: up_to + 1], (said, line))
        for line in ("Acknowledgements", "Fig 1. The pond", "mira@bay.example.org"):
            self.assertFalse(any(belongs(whole, line, end) for end in End), line)
        address = (
            "Roe A. Boats, 2001. https://boats.example.org/of-paper_ en"  # a space has parted it, and joins nothing
        )
        self.assertFalse(belongs(address, "The boats of the second winter were built by hand.", End.SURE))
        capitals = "Roe, A., Quist, B.: Boats, Ponds, and Lakes. Oslo University Press (2001)"
        self.assertFalse(belongs(capitals, "ducks, a program for those who build boats", End.SURE))


if __name__ == "__main__":
    unittest.main()
