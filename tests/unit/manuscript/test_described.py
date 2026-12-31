# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Sources that are described where they are cited: an address, a number, a title."""

import unittest

from sayswhere import files, manuscript
from tests.support.files import column, make_pdf
from tests.support.manuscripts import NAMED, names, read


class DescribedTests(unittest.TestCase):
    def test_addresses_and_numbers(self):
        reading, parsed = read(
            "See https://example.org/a_(b). It is so (doi:10.1000/xyz.12). It is so (PMID: 1234567). It is so, "
            "arXiv:2104.12345v2." + NAMED
        )
        self.assertEqual(
            [reading.text[slice(*c["at"])] for c in parsed["cites"]],
            ["https://example.org/a_(b)", "doi:10.1000/xyz.12", "PMID: 1234567", "arXiv:2104.12345v2"],
        )
        self.assertEqual(
            [parsed["sources"][c["found"][0]]["ids"] for c in parsed["cites"]],
            [{}, {"doi": "10.1000/xyz.12"}, {"pmid": "1234567"}, {"arxiv": "2104.12345"}],
        )
        listed = "\n\nReferences\n1. Doe J. A thing. Nature 2001. doi:10.1000/XYZ.12"
        # the entry with that number
        self.assertEqual(names("It is so (https://doi.org/10.1000/xyz.12)." + listed), ["Doe"])

    def test_the_number_of_a_preprint(self):
        """Of any server that numbers its preprints: the entry with that number is meant. A server that is only spoken
        of is none."""
        listed = (
            "\n\nReferences\n\nHen A. How to count eggs. J Farms 2019;1:1-9.\n\nOwl B. The growth of a barn. "
            "farmXiv:2612.00012, version 1, 12 December 2026.\n"
        )
        for said in (
            "the preprint of Owl (farmXiv:2612.00012) appeared",
            "On the preprint of Owl (farmXiv:2612.00012, 12 December 2026).",
            "It grows (farmXiv: 2612.00012v2) every year.",
            "It grows, see FarmXiv:2612.00012.",
        ):
            self.assertEqual(names(said + listed), ["Owl"], said)
        for said in ("It grows, says farmXiv: a server for farms.", "It grows, says arXiv: the first of them."):
            self.assertEqual(names(said + listed), [], said)
        # another number: a source that no list has
        reading, parsed = read("It shrinks (farmXiv:2612.0001) as well." + listed)
        self.assertEqual([parsed["sources"][c["found"][0]]["text"] for c in parsed["cites"]], ["farmXiv:2612.0001"])

    def test_a_description(self):
        for written in (
            "Roe E, Lancet 2020;395:497-506",
            "Roe E. Aspirin and stroke in older people. Lancet 2020",
            "R. Roe, J. Neurol. 5, 1 (2018)",
            "Roe E, Poe B. Walking at night. BMJ 2020;5(2):7",
        ):
            reading, parsed = read(f"It is so ({written}), as was said." + NAMED)
            self.assertEqual([parsed["sources"][c["found"][0]]["text"] for c in parsed["cites"]], [written])
        self.assertEqual(names("It is so (Doe J, Nature 2001;1:1)." + NAMED), ["Doe"])  # the list has it

    def test_a_title_that_speaks(self):
        """An entry of the list is looked up though its title is a sentence, or names a conference in brackets; a
        paragraph of the manuscript that was taken for an entry is not sent anywhere, whatever stands in it."""
        for entry in (
            "Mole DG, Burrow JM. The absence of a tunnel is not a tunnel of absence. J Soil 1995;311:485.",
            "Knot H., Thread T. G., Loop G. J. Drawings of trees: finding one is easy, finding the best is hard. "
            "J. Drawn Graphs 36(5), 2008, 594\u2013596 (after a second source).",
            "[12] T. Owl, What is it like to be a hen?, Barn Rev. 83(4), 435 (1974).",
            "Owl, T., & Hen, K. (2019). Not what they say but how. Barnyard Press.",
            "Mole K. Pieces that do not attack. 6th ed. Oslo; 2013.",
            "Mole K. Pieces that do not attack. Farm Press; 2013.",
            "Mole, R. A. (1988). The training of moles: It\u2019s not what you think it is. The Farm "
            "Psychologist, 43(3), 151\u2013160",
            "Fox, Susanne A, Olaf RP Goose, and Andy Hen. 2009. \u201cSmall is good, but not in the barn.\u201d "
            "Farm Letters 12 (6): 538\u201349.",
            "Hen, Y., & Lun, X. (Feb. 2020). A way of counting eggs in four baskets. Journal of Farm "
            "Engineering, 17(1), 016048.",
            "Hen, Y., & Lun, X. (Forthcoming 2018). A way of counting eggs out of grouped baskets. International "
            "Journal of Farms.",
            "Hen, L., & Fox, J. A. (2023). Coordinates of a farmyard with lattices. In E. W. Goose & J. Owl "
            "(Eds.), 39th Symposium on Farms (FaCG 2023) (Vol. 258, pp. 57:1\u201357:20).",
            "Сова И. И. Как не надо считать яйца. Ферма. 2015. Т. 5, \u2116 2. С. 3\u20139.",
        ):
            self.assertTrue(manuscript.is_reference(entry), entry)
        for entry in (
            "Olaf Goose, Andy Hen, Susanne Fox, and Kai Mole. Building a list of the arguments of hens. In "
            "Proceedings of the Eleventh Conference on Farms (FARM 2018), Oslo, Norway, May 2018.",
            "Olaf Goose and Andy Hen. Clucking is not explanation. In Proceedings of the 2019 Conference of the "
            "Society of Barns, 2019.",
            "Olaf Goose, Andy Hen, and Kai Mole. HenNet: Counting eggs with a net. Available at Barn 48.",
            "O. Goose, A. Hen, K. Mole. Counting the 24 hens on a cluster of farms. Technical Report "
            "FARM-IS-2004-6, University of Farms.",
            "Olaf Goose. This hen is the best, and she's not happy about it, 2022. URL",
            # signed with the whole names
            "Olaf H Goose. On trying to count hens in the barns in which they live. In Farms From the Outside, "
            "pages 159\u2013177. Barnhouse, 2013.",
        ):
            self.assertTrue(manuscript.is_reference(entry), entry)
        for prose in (
            "Henhouse (Hen et al. 2016) is a package for building barns without wood, nails or paint. As barns "
            "grow, so do they.",
            "In Hen et al. (2020), we have shown that this was so, and that it is not so in 12 of the barns that "
            "we have seen.",
            "I thank Olaf H. Goose, Andy M. Hen, and Susanne T. Fox for their input on the decisions that were "
            "made in 2018.",
            "Olaf Goose gratefully acknowledges the support of the Farm Foundation, which has paid for this work "
            "since 2018.",
            "Olaf Goose, Andy Hen, and Kai Mole. The authors have no conflict of interest that they know of.",
        ):
            self.assertFalse(manuscript.is_reference(prose), prose)
        for prose in (
            "We thank the farmers, who were asked in 2019, and it is not clear that they had been told of this.",
            "The hens were kept in the dark for 12 days, and this was not known to the staff until 2018.",
            "J. Owl was supported by the grant 12(3) of 2019, which had no part in this work; A. Hen was not "
            "paid, and they have both seen the text.",
            "Owl J. and Hen K. were the first who saw in 2018 that this may be so, and we have shown here that it is.",
            "The EGG methods have been reported previously (Hen, Fox, et al., 2018). They were used as they are.",
            "The barn (March et al., 2017) was opened by the farmers in September 2018, before the eggs.",
            "The API can be used from any language; we use two of them here, with the code of others (Hen, "
            "2021), which is open.",
        ):
            self.assertFalse(manuscript.is_reference(prose), prose)

    def test_a_title(self):
        self.assertEqual(names("In \u201cWalking at home\u201d it is said." + NAMED), ["Müller"])
        reading, parsed = read("In the paper \u201cAttention is all we need here\u201d it is said." + NAMED)
        self.assertEqual(
            [parsed["sources"][c["found"][0]]["text"] for c in parsed["cites"]], ["Attention is all we need here"]
        )
        # once, not twice
        self.assertEqual(names("As \u201cWalking at home\u201d (Müller, 2019) says." + NAMED), ["Müller"])

    def test_addresses_that_are_no_sources(self):
        """The page of an author at ORCID, a licence, the number that a form has not got yet, and the number of the
        manuscript itself on its first page: none of them is cited. One in the text is, also on that page."""
        first = [
            (72, 740, 14, "Boats of paper on the acid lakes"),
            *column(["Ann Roe https://orcid.org/0000-0001-2345-6789", "DOI: 10.1000/boats.1"], 72, 700),
            *column(
                [
                    "We made boats and let them go, as others did (doi:10.1000/kites).",
                    "The way to fold them is told at https://ponds.example/fold and we",
                    "have done so.",
                ],
                72,
                640,
            ),
            *column(
                [
                    "Ann Roe. 2021. Boats of paper on the acid lakes. In Ponds 21, 8 pages. "
                    "https://doi.org/10.1000/boats.1"
                ],
                72,
                560,
                8,
            ),
            *column(
                [
                    "\u00a9 2021 The author. ISBN 978-1-4503-0000-0. https://doi.org/10.1145/XXXXXXX.XXXXXXX",
                    "This work has the licence https://creativecommons.org/licenses/by/4.0/",
                ],
                72,
                500,
                8,
            ),
        ]
        parsed = manuscript.parse(
            files.read(
                "a.pdf",
                make_pdf(
                    [
                        first,
                        [
                            (
                                72,
                                740,
                                10,
                                "They go far, as we have said before: doi:10.1000/boats.1 tells how far they "
                                "went in all.",
                            )
                        ],
                    ]
                ),
            )
        )
        self.assertEqual(
            [one["text"] for one in parsed["sources"]],
            ["doi:10.1000/kites", "https://ponds.example/fold", "doi:10.1000/boats.1"],
        )


if __name__ == "__main__":
    unittest.main()
