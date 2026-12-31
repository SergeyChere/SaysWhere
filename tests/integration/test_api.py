# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""What other programs may call. Its names and what it gives are a promise: a test here is added to, and not changed."""

import unittest

from sayswhere import api
from tests.support.cases import WorksCase
from tests.support.files import make_pdf
from tests.support.manuscripts import BOATS

GOOD = "Peto R. Aspirin and stroke: a trial. J Neurol 2018;5:1-9. doi:10.1000/good"
TOLD = {  # a reference -> what is told of it
    GOOD: api.CONFIRMED,
    GOOD.replace("a trial", "a great trial"): api.DIFFERS,
    "Roe A. A study that was withdrawn. J Neurol 2015;5:1-9. doi:10.1000/retracted": api.WRONG,
    "Fabricated A. Low-dose aspirin equals high dose. Lancet 2021. doi:10.9999/no-such-2021": api.WRONG,
    "Nobody N. A book that no one registered anywhere at all. Helsinki; 1950.": api.NOT_FOUND,
    "Office of the Lakes. What is known of boats. https://boats.example.org/known": api.NOT_FOUND,
    "We thank the nurses.": api.NOT_ASKED,
}


class ApiTests(WorksCase):
    def setUp(self):
        super().setUp()
        self.asked = api.References("tests@example.org", works=self.works)

    def test_what_is_told_of_a_reference(self):
        told = self.asked.check(TOLD)
        self.assertEqual({one["reference"]: one["verdict"] for one in told}, TOLD)
        self.assertEqual([one["reference"] for one in told], [*TOLD])  # in their order
        self.assertEqual({one["verdict"] for one in told} - set(api.VERDICTS), set())
        good, _, withdrawn, *_ = told
        self.assertEqual((good["why"], good["meant"]), ([], []))
        self.assertEqual(
            good["work"],
            {
                "title": "Aspirin and stroke: a trial",
                "people": ["Peto"],
                "year": 2018,
                "ids": {"doi": "10.1000/good"},
                "link": "https://doi.org/10.1000/good",
            },
        )
        self.assertTrue(withdrawn["why"][0].startswith("Retraction"))
        for one in told[1:]:
            self.assertTrue(all(one["why"]) and one["why"], one)

    def test_a_service_that_does_not_answer(self):
        """Then nothing is known, and nothing is said against the reference."""
        self.services.failing["/crossref"] = [500] * 9
        (told,) = self.asked.check([GOOD])
        self.assertEqual((told["verdict"], told["work"]), (api.NOT_ANSWERED, None))
        self.assertIn("Crossref", told["why"][0])

    def test_a_work_by_its_title(self):
        found = self.asked.find("Soil acidity and the growth of barley in northern Finland")
        self.assertEqual((found["verdict"], found["work"]["year"]), (api.CONFIRMED, 1999))
        self.assertEqual(self.asked.find("What the ducks have never seen")["verdict"], api.NOT_FOUND)

    def test_a_work_by_its_number(self):
        self.assertEqual(api.numbers("https://doi.org/10.1000/good"), {"doi": "10.1000/good"})
        self.assertEqual(api.numbers("Boats of glass"), {})
        (told,) = self.asked.check(["10.1000/good"])
        self.assertEqual((told["verdict"], told["work"]["title"]), (api.CONFIRMED, "Aspirin and stroke: a trial"))

    def test_the_entries_of_a_file(self):
        text = "\n".join(["Boats sink in the first night.", "References", *BOATS, "Acknowledgements", "We thank Roe."])
        self.assertEqual(api.entries("boats.txt", text.encode()), BOATS)

    def test_the_places_of_a_file_of_ones_own(self):
        """With the page of the file and the number that is printed on it. Nothing goes out."""
        said = ("The ducks sleep in winter.", "Boats of glass sink in the first night.", "Nobody knows why.")
        pages = [[(72, 700, 12, one), (300, 40, 10, str(n))] for n, one in enumerate(said, 45)]
        source = api.Source("boats.pdf", make_pdf(pages))
        first = source.places("Glass boats sink at night", 1)
        self.assertEqual(first, [{"text": "Boats of glass sink in the first night.", "page": 2, "printed": "46"}])
        text = api.Source("boats.txt", b"Boats of glass sink in the first night.").places("glass boats")
        self.assertEqual((text[0]["page"], text[0]["printed"]), (None, ""))
        self.assertEqual(self.services.hits, [])


if __name__ == "__main__":
    unittest.main()
