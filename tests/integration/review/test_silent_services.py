# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""What the person sees of services that do not answer."""

import unittest

from sayswhere.review.report import report
from tests.support.cases import TEXT, ReviewCase


class SilentServicesTests(ReviewCase):
    def test_a_service_that_does_not_answer(self):
        """The reference is called neither right nor wrong; it is said in the list and in the report, and asked again
        when the manuscript is opened the next time."""
        self.services.failing = {"/crossref/": [403] * 99}
        document = self.home.add(
            "short.txt",
            b"Aspirin helps [1]. Walking helps [2].\n\nReferences\n\n1. Peto R. Aspirin and stroke: a trial. J "
            b"Neurol 2018;5:1-9. doi:10.1000/good\n"
            b"2. Virtanen O. Soil acidity and the growth of barley in northern Finland. Agronomy 1999;3:44-50.\n",
        )
        self.read(document)
        told = [document.state()["sources"][key] for key in document.paper.entries]
        self.assertEqual(
            [(one["outcome"], one["wrong"], one["unreached"][:8]) for one in told],
            [("read", [], "Crossref"), ("error", [], "Crossref")],
        )
        self.assertIn("Not fully checked, for a service did not answer: 2", report(document))
        self.services.failing = {}
        document = self.begun().document(document.id)
        self.read(document)
        self.assertEqual([one["unreached"] for one in document.state()["sources"].values()], ["", ""])
        self.assertNotIn("Not fully checked", report(document))

    def test_one_of_several_services_does_not_answer(self):
        """What the others do not have may be there: nothing is said against the reference, nothing of it is kept, and
        all are asked again when the manuscript is opened the next time."""
        self.services.failing = {"/arxiv": [403] * 99, "/datacite": [403] * 99}
        document = self.home.add(
            "short.txt",
            b"Boats of paper cross a lake [1].\n\nReferences\n\n1. Lindqvist M, Brandt Y, Fernsby O, Quist P, "
            b"Ostrom R. Paper boats that cross a lake by themselves. In ICLR, 2022.\n",
        )
        self.read(document)
        (told,), (key,) = document.state()["sources"].values(), document.paper.entries
        self.assertEqual(
            (told["outcome"], told["wrong"], told["unreached"], told["unfound"][:51]),
            ("not-found", [], "arXiv did not answer", "Not found at Crossref, Europe PMC or Open Library: c"[:51]),
        )
        self.assertIn("Not fully checked, for a service did not answer: 1", report(document))
        self.assertFalse((document.folder / "sources" / f"{key}.json").exists())
        self.services.failing = {}
        document = self.begun().document(document.id)
        self.read(document)
        (told,) = document.state()["sources"].values()
        self.assertEqual(
            (told["outcome"], told["wrong"], told["unreached"], told["unfound"], told["slips"]),
            ("read", [], "", "", []),
        )

    def test_what_may_be_read_tomorrow(self):
        """The day's allowance of OpenAlex is used up: what was read instead is shown and not kept, so that the next
        opening of the manuscript asks again."""
        document = self.home.add("short.txt", TEXT.encode())
        self.read(document)
        i, one = self.check(document, "walking helps")
        file = document.folder / "sources" / f"{one['source']}.json"
        file.unlink()
        for item, kept in (
            ({"outcome": "allowance"}, False),
            ({"outcome": "read", "part": "abstract", "without": "allowance", "sentences": []}, False),
            ({"outcome": "closed"}, True),
        ):
            document.kept(one["source"], item)
            self.assertEqual(file.is_file(), kept, item)


if __name__ == "__main__":
    unittest.main()
