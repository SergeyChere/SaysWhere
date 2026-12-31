# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""What kind of a work a reference names: a paper, one in another language, one that is not out."""

import unittest

from sayswhere.references.reading.kinds import abroad, is_paper, never_listed, unfinished


class KindTests(unittest.TestCase):
    def test_what_is_a_paper(self):
        for entry in (
            "Roe A. Paper boats. J Ponds 2021;3:4-9.",
            "Ann Roe. Paper boats of the north. In ICLR, 2021.",
            "Ann Roe. Paper boats of the north. arXiv:2201.00077, 2022.",
            "Ann Roe. Paper boats of the north. Ann. Stat., 2021.",
            "Ann Roe. Paper boats of the north. Ponds, 14(7), 2024.",
            "Ann Roe. Paper boats of the north. In I C L R, 2024.",
        ):
            self.assertTrue(is_paper(entry), entry)
        for entry in (
            "Ann Roe. Paper boats of the north. Oslo University Press, 2021.",
            "Ann Roe. Paper boats of the north. PhD thesis, University of Oslo, 2021.",
            "Ponds. Boats. https://ponds.example/boats. Accessed: 2025-04-18.",
            "Ann Roe. Paper boats of the north, 2021.",
            "Ann Roe. Paper boats of the north, volume 2. John Wiley & Sons, 2005.",
            "Ann Roe. Tables of boats, volume 126. National Institute of Ponds, Oslo, 1992.",
            "Ann Roe. Proceedings and other words of the law. 2021.",
            "Roe A. Paper boats of the north. In: Lee B, ed. A book of boats. Oslo: Moss; 2009:470-505.",
            "Ann Roe. Paper boats of the north. Ponds blog, 1(8):9, 2019.",
        ):
            self.assertFalse(is_paper(entry), entry)

    def test_what_is_in_another_language(self):
        """A title shows it by its little words or its letters, or the reference says so."""
        for title in (
            "Los barcos de papel que cruzan un lago",
            "Die Boote aus Papier auf dem See",
            "Bateaux de papier sur les lacs gelés",
            "Barcos de papel: notas para a travessia",
            "Papierowe łodzie na jeziorze",
            "Бумажные лодки на озере",
            "Paper boats of the north (in Russian)",
            "Paper boats of the north [Article in Chinese]",
            "Paper boats[J]",
        ):
            self.assertTrue(abroad(f"Roe A, Lee B. {title}. J Ponds 2021;3:4-9."), title)
        self.assertTrue(
            abroad(
                "Ann Roe and Bo Lee, Boats of ice, no. 363-364, 2014, Travaux de Roe sur la glace et les lacs "
                "des pays froids, pp. 167-212."
            )
        )
        self.assertFalse(
            abroad("Ann Roe and Bo Lee. Boats of ice. Annales de la glace et des lacs du pays 2014;3:4-9.")
        )
        for title in (
            "Paper boats of the north",
            "De novo boats",
            "Van der Waals boats",
            "El Niño and the boats of Peru",
            "TNF-α and β cells",
            "Boats in Chinese ponds",
            "E-boats: an e-book",
            "Röntgen pictures of boats",
        ):
            self.assertFalse(abroad(f"Roe A, Lee B. {title}. J Ponds 2021;3:4-9."), title)

    def test_names_are_no_words(self):
        """An initial is none, nor the "et" of "et al.", where the reference has no title."""
        for entry in (
            "Züchner, S., Roe, O., & Lee, Z. 2011, J Ponds, 413, 461",
            "Berg, S. J. van der, Götz, Y., et al. 2019, J Ponds, 629, 134",
        ):
            self.assertFalse(abroad(entry), entry)

    def test_what_is_not_printed_yet(self):
        for more in (
            "J Ponds, in press, 2024.",
            "Accepted for publication in J Ponds, 2024.",
            "To appear in Proc. of the ACM on Ponds, 2024.",
            "J Ponds 2021;3(suppl):4 [abstract].",
            "J Ponds 2021;3:4. Abstract P2-07.",
            "Poster, Congress of Ponds, 2021.",
            "Submitted to ICLR 2025, under review.",
            "J. Ponds (2021) (manuscript P1234567).",
        ):
            self.assertTrue(never_listed(f"Roe A, Lee B. Paper boats of the north. {more}"), more)
        # and no title
        self.assertTrue(
            never_listed(
                "Roe A, Lee B, Pilar Quist, Yuki Brandt, Fox C and PONDS contributors 2021 accepted by J. Ponds Lett."
            )
        )
        for entry in (
            "Roe A, Lee B. Paper boats of the north. J Ponds 2021;3:4-9.",
            "Roe A, Lee B. The poster in press and abstracts presented at meetings. J Ponds 2021;3:4-9.",
            "Roe A, Lee B. Paper boats of the north. Manuscript Studies 2021;3:4-9.",
        ):
            self.assertFalse(never_listed(entry), entry)

    def test_what_was_never_filled_in(self):
        for entry, blank in (
            ("Roe A. Boats. arXiv preprint arXiv:2407.XXXX, 2024.", "2407.XXXX"),
            ("Firstname Lastname and others. Boats, 2023.", "Firstname"),
            ("A. Roe and John Doe. Boats. 2025.", "John Doe"),
            ("Roe A. Boats. arXiv:2301.00000, 2023.", "arXiv:2301.00000"),
            ("Roe A. Boats. J Ponds, 9:2314. Placeholder; replace with a source.", "Placeholder"),
            ("Roe A. Boats of class XXX. arXiv:2201.00077.", "XXX"),
            ("Doe J. Boats for John. J Ponds 2021;3:4.", ""),
            (
                "[Duplicate of Ref. 3 \u2014 remove and merge the citations in the text]",
                "[Duplicate of Ref. 3 \u2014 remove and merge the citations in the text]",
            ),
            ("Roe A. Boats. J Ponds 2021;3:4 [check the pages].", "[check the pages]"),
            (
                "Roe A. Boats. J Ponds (2025). (Note: Add volume and pages if it is printed in an issue.)",
                "(Note: Add volume and pages if it is printed in an issue.)",
            ),
            ("Roe A. How to check the volume of a pond (check volume 2). J Ponds 2021;3:4.", "(check volume 2)"),
            ("Roe A. Boats [Review of the book Ponds that merge]. J Ponds 2021;3:4 [in Russian].", ""),
            ("Roe A. Boats (complete works). J Ponds 2021;3:4 (note: in Russian).", ""),
        ):
            self.assertEqual(unfinished(entry), blank, entry)


if __name__ == "__main__":
    unittest.main()
