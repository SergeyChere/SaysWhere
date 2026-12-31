# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The numbers of a reference: a DOI, a number of arXiv or PubMed, whatever a line has cut of it."""

import unittest

from sayswhere.references.reading.isbn import isbn_in
from sayswhere.references.reading.numbers import identifiers, link_of, mended


class NumberTests(unittest.TestCase):
    def test_identifiers(self):
        for entry, ids in (
            (
                "Smith J. Lancet 2020. https://doi.org/10.1016/S0140-6736(20)30183-5.",
                {"doi": "10.1016/s0140-6736(20)30183-5"},
            ),
            (
                "Doe J. Nature 2001 (doi:10.1038/35012345). PMID: 12345678; PMCID: PMC7654321",
                {"doi": "10.1038/35012345", "pmid": "12345678", "pmcid": "PMC7654321"},
            ),
            ("https://arxiv.org/abs/2104.12345v6", {"arxiv": "2104.12345"}),
            ("https://doi.org/10.48550/arXiv.2104.12345", {"arxiv": "2104.12345"}),
            ("https://pubmed.ncbi.nlm.nih.gov/31415926/", {"pmid": "31415926"}),
            ("A book of 2001, pages 10.1 to 12.", {}),
        ):
            self.assertEqual(identifiers(entry), ids)
        self.assertEqual(link_of({"pmcid": "PMC111"}), "https://pmc.ncbi.nlm.nih.gov/articles/PMC111/")

    def test_a_doi_in_an_address_or_with_more_behind_it(self):
        """Taken as it stands there it would not exist, and a right reference would be told as wrong."""
        for said in (
            "https://boats.example/doi/10.1000/pond.777/abstract",
            "https://boats.example/doi/full/10.1000/pond.777?scroll=top&needAccess=true",
            "https://boats.example/doi/pdf/10.1000/pond.777?download=true",
            "https://boats.example/article/10.1000/pond.777#Sec2",
            "https://boats.example/article/10.1000/pond.777/meta",
            "https://doi.org/10.1000%2Fpond.777",
            "doi:10.1000/pond.777.Epub 2021 Mar 29",
            "doi:10.1000/pond.777;PMID:",
            "doi:10.1000/pond.777PMID: ",
            "doi:10.1000/pond\u200b.777.",
            "https://doi.org/10.1000/pond.777.",
        ):
            self.assertEqual(identifiers(said).get("doi"), "10.1000/pond.777", said)
        for said, doi in (
            ("https://doi.org/10.1016/S0140-6736%2820%2930183-5", "10.1016/s0140-6736(20)30183-5"),
            ("doi:10.1007/978\u20133\u2013540\u20101234_5", "10.1007/978-3-540-1234_5"),
            (
                "doi:10.1002/(SICI)1097-0258(19980430)17:8<857::AID-SIM777>3.0.CO;2-E.",
                "10.1002/(sici)1097-0258(19980430)17:8<857::aid-sim777>3.0.co;2-e",
            ),
            (
                "10.1002/(SICI)1097(1998)17:8&lt;857::AID-SIM777&gt;3.0.CO;2-#",
                "10.1002/(sici)1097(1998)17:8<857::aid-sim777>3.0.co;2-#",
            ),
            (
                "doi: 10.1000/1520-0493(2001)129\u27e80569:BTAL\u27e92.0.CO;2",
                "10.1000/1520-0493(2001)129<0569:btal>2.0.co;2",
            ),
            ("10.1000/0012-9658(2001)082[0290:BOTP]2.0.CO;2, 2001.", "10.1000/0012-9658(2001)082[0290:botp]2.0.co;2"),
            ("https://www.biorxiv.org/content/10.1101/2020.01.02.123456v1.full.pdf", "10.1101/2020.01.02.123456"),
            ("doi:10.26434/chemrxiv-2021-abcde-v2", "10.26434/chemrxiv-2021-abcde-v2"),
            ("doi:10.21203/rs.3.rs-123456/v1", "10.21203/rs.3.rs-123456/v1"),
        ):
            self.assertEqual(identifiers(said).get("doi"), doi, said)

    def test_the_number_of_a_book(self):
        """With thirteen digits, however it is written. Its last digit tells whether the others are right."""
        for said, isbn in (
            ("Roe A. Boats. Oslo: Moss; 1998. ISBN: 978-0306406157", "9780306406157"),
            ("ISBN 0-306-40615-2 (hardback)", "9780306406157"),
            ("urn:isbn:9780306406157", "9780306406157"),
            ("ISBN-13: 978\u20110\u2011306\u201140615\u20117", "9780306406157"),
            ("ISBN 0-8044-2957-X", "9780804429573"),
            ("Print ISBN 978-0-306-40615-8, e-book 978 0 306 40615 7", "9780306406157"),  # a wrong digit in the first
            ("ISBN 0-306-40615-3", ""),
            ("Call 0306406152 for boats", ""),
            ("9780306406158", ""),
        ):
            self.assertEqual(isbn_in(said), isbn, said)

    def test_a_number_of_arxiv_that_stands_alone(self):
        """As particle physicists write it: in brackets, or at the end, with nothing to say what it is. A DOI may end so
        as well."""
        for said, number in (
            ("JHEP 10 (2021) 190, [2104.12345].", "2104.12345"),
            ("Phys. Lett. B 81 (2021) 13, [2104.12345v2]. [Erratum: Phys.Lett.B 81, 333 (2021)].", "2104.12345"),
            ("J. Ponds D74 (2006) 015007, [hep-ph/0603188].", "hep-ph/0603188"),
            ("2104.12345.", "2104.12345"),
            ("2104.12345 [hep-ph]", "2104.12345"),
            ("astro-ph/9903123", "astro-ph/9903123"),
            ("J. Ponds 5 (2010) 1999.12345.", None),
            ("J. Ponds 5, 2104.123 (2021).", None),
            ("doi:10.1000/film. 2104.12345.", None),
        ):
            self.assertEqual(
                identifiers(f"M. Lindqvist and Y. Brandt, Boats of the ponds, {said}").get("arxiv"), number, said
            )

    def test_numbers_that_a_line_has_cut(self):
        for said in (
            "ArXiv, abs/2405.02345, 2024.",
            "CoRR, abs/2405.02345, 2024.",
            "CoRR abs/2405.02345 (2024)",
            "arXiv, 2405.02345, 2024.",
            "arXiv preprint 2405.02345, 2024.",
            "arXiv preprint arXiv:2405.02345, 2024.",
        ):
            self.assertEqual(identifiers(f"Roe A. Sleep. {said}"), {"arxiv": "2405.02345"}, said)
        self.assertEqual(identifiers("Roe A. Sleep. arXiv, 2024. J Ponds 2023.1234:5"), {})
        for entry, ids in (
            ("Tarr R. A long walk. arXiv:math/ 0211159, 2002.", {"arxiv": "math/0211159"}),
            ("Roe A. Sleep. arXiv:2104. 12345 [cs]", {"arxiv": "2104.12345"}),
            ("Roe A. Sleep. doi: 10.48550/arXiv. 2104. 12345 .", {"arxiv": "2104.12345"}),
            ("Roe A. Sleep. URL https://arxiv.org/ abs/2104.12345", {"arxiv": "2104.12345"}),
            ("doi:10.48550/arXiv", {}),
        ):
            self.assertEqual(identifiers(entry), ids)
        for entry, doi, whole in (
            (
                "Bell J. Boards. Disc Math 2009. doi:10.1016/j.disc. 2007.12.043.",
                "10.1016/j.disc",
                "10.1016/j.disc.2007.12.043",
            ),
            ("doi: 10.1007/978-3- 540-1234_5, p. 7", "10.1007/978-3-", "10.1007/978-3-540-1234_5"),
            ("doi:10.1000/one. Accessed in May.", "10.1000/one", ""),
            ("doi:10.1000/one", "10.1000/one", ""),
            ("Roe A. Sleep. 2004.", "10.1000/one", ""),
        ):
            self.assertEqual(mended(entry, doi), whole, entry)


if __name__ == "__main__":
    unittest.main()
