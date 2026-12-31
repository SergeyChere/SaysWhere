# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The journal, the volume and the page of a reference."""

import unittest

from sayswhere.references.reading.kinds import is_bare
from sayswhere.references.reading.places import in_full, journal_in, place_alone, place_in


class PlaceTests(unittest.TestCase):
    def test_what_says_not_where_it_is(self):
        """People, a title and a year, and no more: no book, report or page of the web looks like that."""
        for entry in (
            "M. Lindqvist, Y. Brandt. Paper boats of the north. 2021.",
            'M. Lindqvist, et al., "Paper boats of the north," 2021.',
            "Mira Lindqvist and Yuki Brandt. Paper boats of the north, 2021b.",
        ):
            self.assertTrue(is_bare(entry), entry)
        for entry in (
            "M. Lindqvist, Y. Brandt. Paper boats of the north. Oslo Press, 2021.",
            "Mira Lindqvist. Paper boats of the north, June 2021.",
            "Paper boats of the north. 2021.",
            "Mira Lindqvist. Paper boats of the north. 2021.",
            "M. Lindqvist, Y. Brandt. Paper boats of the north. 13, 2021.",
            "M. Lindqvist, Y. Brandt. Paper boats of the north, Oslo Books. 2021.",
            "M. Lindqvist, Y. Brandt. Paper boats of the north. 2021. https://ponds.example/boats",
        ):
            self.assertFalse(is_bare(entry), entry)

    def test_the_journal(self):
        """Its name as it is written, with the year of the reference: neither a page nor a volume is one. A publisher or
        a place may stand there as well, which no service has among its journals; what is none for sure is not asked
        for."""
        ponds = "Journal of Ponds, Lakes, and Rivers"
        for entry, journal in (
            (f"Lindqvist, M., & Brandt, Y. (1998). Boats of the north. {ponds}, 3(2), 40\u201355.", ponds),
            (f"Lindqvist M, Brandt Y. Boats of the north. {ponds} 1998;3(Pt 2):1997-2005.", ponds),
            (f"Lindqvist, M. (1998). Boats of the north. {ponds}.", ponds),
            (
                f"M. Lindqvist, \u201cBoats of the north,\u201d {ponds}, vol. 3, no. 2, pp. 1997\u20132005, May 1998.",
                ponds,
            ),
            (f"Lindqvist, Mira. \u201cBoats of the North.\u201d {ponds} 3, no. 2 (1998): 40\u201355.", ponds),
            (f"Lindqvist M. Boats of the north // {ponds}. \u2013 1998. \u2013 Vol. 3.", ponds),
            ("Lindqvist M, Brandt Y. Boats of the north. J. Pond. Mater., 230 (1998) 78-83.", "J. Pond. Mater"),
            ("Lindqvist M. Boats of the north. Oslo: Moss; 1998.", "Oslo: Moss"),
        ):
            self.assertEqual(journal_in(entry), (journal, 1998), entry)
        for entry in (
            "Lindqvist M. Boats of the north. In: Brandt Y, ed. Ponds. Oslo: Moss; 1998.",
            "Lindqvist M. Boats of the north. Oslo University Press, 1998.",
            "Lindqvist M. Boats of the north. PhD thesis, Oslo, 1998.",
            "Lindqvist M. Boats of the north. May 1998.",
            "Lindqvist M. Boats of the north. Available at https://ponds.example/1998",
            "Lindqvist M. Boats of the north. J Ponds.",
            "Lindqvist M. Boats of the north. J Ponds 1998;3:4, reprinted 2004.",
            "Lindqvist M. Boats of the north. bioRxiv, 2021.",
            "Boats",
            "",
        ):
            self.assertEqual(journal_in(entry), ("", 0), entry)

    def test_the_volume_and_the_page(self):
        for behind, place in (
            ("J Ponds 2004;44(3):123-30.", ("44", 123)),
            ("J Ponds 2004;44(1-2):123-30.", ("44", 123)),
            ("J Ponds 2004;44:119.", ("44", 119)),
            ("J. Ponds, vol. 44, no. 3, pp. 123\u2013130, May 2004.", ("44", 123)),
            ("Journal of Ponds 44, no. 3 (2004): 123\u201330.", ("44", 123)),
            ("Journal of Ponds 44.3 (2004): 123-130.", ("44", 123)),
            ("Ponds 44, 686-689 (2004).", ("44", 686)),
            ("J. Ponds 44 (2004) 1-9.", ("44", 1)),
            ("J. Pond. Chem. 276, 4063 (2004).", ("276", 4063)),
            ("J Ponds. 2004 May 4;44(3):2004-2015.", ("44", 2004)),
            ("J Ponds 2004;44(Suppl 1):S12-S19.", ("44", 12)),
            ("Ponds. \u2013 2004. \u2013 Vol. 44, \u2116 3. \u2013 P. 123-130.", ("44", 123)),
            ("ACM Trans. Ponds 40, 4, Article 12 (July 2004), 14 pages.", ("40", 0)),
            ("J Ponds 2004;14(5):e0217. doi:10.1000/pond-2004-14", ("14", 0)),
            ("Journal of Ponds, 2004.", ("", 0)),
            ("Oslo University Press, 2004.", ("", 0)),
            ("Ponds. Rev. Lett. 38, 026501 (2004).", ("38", 26501)),
            ("Ponds Rev. A, 75:013406, Jan 2004.", ("75", 13406)),
            ("J. Ponds 17, 1 (2004), 013010.", ("17", 13010)),
            ("Biol Ponds, 14(5), 05 2004.", ("14", 0)),
        ):
            self.assertEqual(place_in(f"Lindqvist M, Brandt Y. Boats of the north. {behind}"), place, behind)
        self.assertEqual(
            place_in("Lindqvist, M., & Brandt, Y. (2004). Boats of the north. Journal of Ponds, 44(3), 123\u2013130."),
            ("44", 123),
        )
        self.assertEqual(
            place_in(
                "Lindqvist M A, Brandt Y and Quist R 2016 Compiling boats for the ponds of the north New J. "
                "Phys. 18 063029"
            ),
            ("18", 63029),
        )

    def test_the_place_of_a_reference_without_a_title(self):
        """In the ways of astronomers, who shorten the names of their journals to letters, and of physicists."""
        for entry, place in (
            ("Quist, P., Roe, A., et al. 2023,ApJ, 947, 84.", ("The Astrophysical Journal", 2023, "947", 84)),
            ("Quist, P. & Roe, A. 2020a, A&A, 641, A6", ("Astronomy & Astrophysics", 2020, "641", 6)),
            (
                "Quist, P. 2015, MNRAS, 446, 2, 1567",
                ("Monthly Notices of the Royal Astronomical Society", 2015, "446", 1567),
            ),
            ("P. Quist and A. Roe, Pond Rev. B 97, 035107 (2018).", ("Pond Rev. B", 2018, "97", 35107)),
            ("Quist P et al. 2007 Pond. Boats 47 S128", ("Pond. Boats", 2007, "47", 128)),
            ("P. Quist, The Pond Teacher 56, 170, 2018", ("The Pond Teacher", 2018, "56", 170)),
            ("Quist, P. 2023, in Ponds of the North, ed. A. Roe", ("", 0, "", 0)),
            ("Quist, P. 2023, arXiv:2301.00077", ("", 0, "", 0)),
        ):
            self.assertEqual(place_alone(entry), place, entry)
        self.assertEqual(
            in_full("Quist AN, Roe SCI. AN introduction to ponds. ApJ 2023;947:84."),
            "Quist AN, Roe SCI. AN introduction to ponds. ApJ 2023;947:84.",
        )


if __name__ == "__main__":
    unittest.main()
