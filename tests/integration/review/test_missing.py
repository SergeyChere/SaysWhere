# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Works that several of the sources cite, and the manuscript does not."""

from sayswhere.catalogues.missing import often_cited
from sayswhere.review.report import report
from tests.support.cases import ReviewCase
from tests.support.manuscripts import on_ponds


class MissingTests(ReviewCase):
    def boats(self):
        document = self.home.add("boats.txt", on_ponds(self.services.known).encode())
        self.read(document)
        return document

    def test_what_several_of_them_cite(self):
        """Three at least. One that stands on the list without a DOI is none of these, nor what a work cites to which a
        wrong DOI leads."""
        document = self.boats()
        keys = [key for key, one in document.library.sources.items() if one["label"] in "1234"]
        glass = {
            "title": "Glass boats on a frozen pond",
            "people": "Lindqvist",
            "year": 1998,
            "journal": "Journal of Ponds",
            "link": "https://doi.org/10.1000/glass",
            "by": keys,
        }
        self.assertEqual(document.library.missing(), {"lists": 4, "works": [glass]})

    def test_the_nearest_sources_count_more(self):
        """Those that share the most of their lists with the manuscript."""
        far = {f"far{n}": ["old", *(f"other{n}{k}" for k in range(20))] for n in range(4)}
        near = {f"near{n}": ["new", "far0", "far1", "far2"] for n in range(3)}
        found = often_cited({**far, **near}, {*far, *near})
        self.assertEqual(found, [("new", [*near]), ("old", [*far])])

    def test_crossref_names_them_once(self):
        """One for which it does not answer is asked for the next time. Nothing but the DOIs goes out."""
        document, asked = self.boats(), len(self.services.hits)
        self.services.failing["/crossref/works/10.1000/glass"] = [500] * 9
        self.assertEqual(document.library.missing()["works"], [])
        self.services.failing.clear()
        self.home.reader.finder.works.wake()
        self.assertEqual(len(document.library.missing()["works"]), 1)
        paths = self.services.paths()[asked:]
        self.assertTrue(all(path.startswith("/crossref/works/10.1000/") for path in paths), paths)
        document.library.missing()
        self.assertEqual(len(self.services.paths()[asked:]), len(paths))

    def test_a_book_that_they_cite_as_well(self):
        """No service has it, and two of the other sources cite it: that is told to whoever looks it up."""
        text = on_ponds(self.services.known) + "7. Berg H. Boats of the north. Oslo; 1950.\n"
        document = self.home.add("boats.txt", text.replace("Ducks see much [6].", "Berg was first [7].").encode())
        self.read(document)
        i, one = self.check(document, "Berg was first")
        told = "check it by hand. [1], [2] cite it as well: \u201cBerg H (1950) Boats of the north. Oslo.\u201d"
        for said in (document.view(i, one["source"]), document.state()["sources"][one["source"]]):
            self.assertTrue(said["unfound"].endswith(told), said["unfound"])
        self.assertIn("[1], [2] cite it as well", report(document))

    def test_without_an_e_mail(self):
        self.home.set("", "")
        document = self.home.add("boats.txt", on_ponds(self.services.known).encode())
        self.assertEqual(document.library.missing(), {"lists": 0, "works": []})
        self.assertEqual(self.services.hits, [])
