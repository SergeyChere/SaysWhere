# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""`python -m sayswhere services`: whether the real services still answer as they did."""

import contextlib
import io
import unittest
from unittest import mock

from sayswhere.commands import services as command
from tests.support.cases import LONG, ReaderCase
from tests.support.sites import CONTACT, HTML, html, near_web
from tests.support.stand_ins.records import JATS, TEI, notice, record


class ServicesTests(ReaderCase):
    def test_the_check_of_the_real_services(self):
        """The command that asks the real ones, here on stand-ins that know its works: when all is well, and when one is
        silent."""
        why, deep, withdrawn = "10.1371/journal.pmed.0020124", "10.1038/nature14539", "10.1016/s0140-6736(97)11096-0"
        self.services.known.update(
            {
                why: record(
                    "Why most published research findings are false",
                    "Ioannidis",
                    2005,
                    "PLoS Medicine",
                    "PLoS Med",
                    "2",
                    "e124",
                ),
                deep: record("Deep learning", "LeCun", 2015, "Nature", "Nature", "521", "436-444"),
                withdrawn: record(
                    "Ileal-lymphoid-nodular hyperplasia",
                    "Wakefield",
                    1998,
                    "The Lancet",
                    "The Lancet",
                    "351",
                    "637-641",
                    **{"updated-by": [notice("retraction", 2010, 2, 1)]},
                ),
            }
        )
        self.services.known["10.1007/978-3-030-81465-6"] = {
            **record("Human Perception of Visual Information", "Quist", 2021, "", "", "", ""),
            "type": "book",
            "ISBN": ["9783030814649"],
        }
        self.services.editions["ISBN:9780980200447"] = {"title": "Slow reading", "publish_date": "2009"}
        self.services.full[why], self.services.kept[why] = JATS, TEI
        self.services.journals = [
            {
                "title": "PLoS Medicine",
                "ISSN": ["1549-1676"],
                "breakdowns": {"dois-by-issued-year": [[2005, 400]]},
            }
        ]
        self.services.books = [
            {
                "key": "/works/OL1W",
                "title": "Introduction to Algorithms",
                "author_name": ["Thomas H. Cormen"],
                "first_publish_year": 1990,
            }
        ]
        self.services.preprints["1706.03762"] = ("Attention is all you need", ["Ashish Vaswani"], 2017)
        self.site.routes["/html/1706.03762"] = (200, HTML, html("Attention", body=LONG))
        said = []
        for silent in ({}, {"/handles/": [403] * 9}):
            self.services.failing, out = silent, io.StringIO()
            self.services.issues = {"1549-1676 2005": [self.services.known[why]]}
            with (
                mock.patch("sayswhere.home.settings", return_value={"email": CONTACT, "openalex_key": "a-key"}),
                mock.patch("sayswhere.sources.finder.ARXIV", self.site.base),
                mock.patch.object(command, "Works", lambda email, key: self.services.works(openalex_key=key)),
                mock.patch("sayswhere.sources.reader.Web", lambda contact: near_web()),
                contextlib.redirect_stdout(out),
            ):
                said.append((command.main(), [line.split(" (")[0] for line in out.getvalue().splitlines()]))
        self.assertEqual((said[0][0], [line[:6] for line in said[0][1]]), (0, ["ok    "] * 16), said[0][1])
        self.assertEqual(
            (said[1][0], [n for n, line in enumerate(said[1][1]) if line.startswith("FAILED")]), (1, [5, 6]), said[1][1]
        )
        self.assertIn("doi.org answered with an error", said[1][1][6])


if __name__ == "__main__":
    unittest.main()
