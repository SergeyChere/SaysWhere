# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 SergeyChere
"""What other programs may call. Its names and what it gives are a promise: a test here is added to, and not changed."""

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from sayswhere import api
from tests.support.cases import ReaderCase, WorksCase
from tests.support.files import epub, make_pdf
from tests.support.manuscripts import BOATS, on_ponds, record
from tests.support.sites import CONTACT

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

    def test_why_nobody_has_it(self):
        """That a reference gives a web address is told of one that does. This one is like a preprint of its people."""
        signed = ["Mira Lindqvist", "Otto Holm", "Ann Roe"]
        self.services.preprints["1503.00002"] = ("Melting the glass of a frozen pond", signed, 2015)
        entry = "Lindqvist M, Holm O, Roe A. Melting the glass of boats into small ponds. J Ponds 2016;28:1012-1030."
        (told,) = self.asked.check([entry])
        self.assertEqual((told["verdict"], len(told["why"])), (api.NOT_FOUND, 1))
        self.assertIn("The closest that arXiv has is", told["why"][0])

    def test_whether_it_is_proof(self):
        """That nobody has a paper is none; that its number leads elsewhere is. And of a book that nobody has less can be
        said than of a paper."""
        paper = (
            "Phantom E, Ghost D. The boats that nobody has written of. In Proceedings of the Conference on Ponds, 2019."
        )
        book = "Phantom E. The sleep of boats. Moss Press, Oslo, 1950."
        for entry, verdict, nowhere, is_paper in (
            (paper, api.WRONG, True, True),
            (f"{paper} doi:10.1000/barley", api.WRONG, False, True),
            (book, api.NOT_FOUND, False, False),
            (GOOD, api.CONFIRMED, False, True),
        ):
            (told,) = self.asked.check([entry])
            self.assertEqual(
                (told["verdict"], told["nowhere"], api.is_paper(entry)), (verdict, nowhere, is_paper), entry
            )

    def test_a_number_that_was_copied(self):
        """With the journal, the volume and the pages of that work: only the title, a short one, and the people speak
        against it."""
        place = "J Neurol 2018;5:1-9. doi:10.1000/good"
        for entry, verdict in (
            (f"Holm A. On the ice of moving ponds. {place}", api.WRONG),
            (f"Peto R. Aspirin and stroke. {place}", api.CONFIRMED),
            (f"Peto R. {place}", api.CONFIRMED),
        ):
            (told,) = self.asked.check([entry])
            self.assertEqual(told["verdict"], verdict, entry)

    def test_a_service_that_does_not_answer(self):
        """Then nothing is known, and nothing is said against the reference."""
        self.services.failing["/crossref"] = [500] * 9
        (told,) = self.asked.check([GOOD])
        self.assertEqual((told["verdict"], told["work"]), (api.NOT_ANSWERED, None))
        self.assertIn("Crossref", told["why"][0])

    def test_what_a_list_leaves_out(self):
        """What was looked up to be checked is not asked for again: only the names of these works are."""
        listed = api.entries("ponds.txt", on_ponds(self.services.known).encode())
        self.asked.check(listed)
        before = len(self.services.hits)
        (one,) = self.asked.missing(listed)
        self.assertEqual((one["work"]["title"], one["by"]), ("Glass boats on a frozen pond", listed[:4]))
        self.assertEqual((one["work"]["ids"], one["work"]["year"]), ({"doi": "10.1000/glass"}, 1998))
        self.assertEqual(one["work"]["link"], "https://doi.org/10.1000/glass")
        self.assertEqual(
            {path.split("?")[0] for path in self.services.paths()[before:]},
            {"/crossref/works/10.1000/glass", "/crossref/works/10.1000/ducks"},
        )
        self.assertEqual(self.asked.missing(listed[:2]), [])

    def test_what_others_on_the_list_cite_as_well(self):
        entries = [
            *api.entries("ponds.txt", on_ponds(self.services.known).encode()),
            "Berg H. Boats of the north. Oslo; 1950.",
        ]
        told = self.asked.check(entries)[-1]
        self.assertEqual(told["verdict"], api.NOT_FOUND)
        self.assertIn("cite it as well: \u201cBerg H (1950) Boats of the north. Oslo.\u201d", told["why"][0])

    def test_a_work_by_its_title(self):
        found = self.asked.find("Soil acidity and the growth of barley in northern Finland")
        self.assertEqual((found["verdict"], found["work"]["year"]), (api.CONFIRMED, 1999))
        self.assertEqual(self.asked.find("What the ducks have never seen")["verdict"], api.NOT_FOUND)

    def test_a_title_and_no_more(self):
        """The very title goes before one that is like it, whichever comes first. For one with mistakes in it the work is
        offered that it may mean; one without what stands behind the colon is enough, and the whole title is told."""
        title = "Glass boats on a cold and frozen pond in the north"
        for doi, one in (("10.1000/near", title.replace("frozen", "pre-frozen")), ("10.1000/very", f"{title}")):
            self.services.known[doi] = record(one, "Lindqvist", 1998, "Journal of Ponds")
        told = self.asked.find(title.lower())
        self.assertEqual(
            (told["verdict"], told["work"]["ids"], told["why"]), (api.CONFIRMED, {"doi": "10.1000/very"}, [])
        )
        del self.services.known["10.1000/very"]
        told = api.References("tests@example.org", works=self.services.works()).find(title)
        self.assertEqual((told["verdict"], told["work"]["ids"]), (api.DIFFERS, {"doi": "10.1000/near"}))
        self.assertIn("pre-frozen", told["why"][0])
        lakes = "Boats of thin glass: a study of all the lakes in the cold north of Finland"
        self.services.known["10.1000/lakes"] = record(lakes, "Holm", 2001, "Journal of Ponds")
        asked = api.References("tests@example.org", works=self.services.works())
        told = asked.find("Aspirin and strokke: a trail")
        self.assertEqual((told["work"], [one["take"] for one in told["meant"]]), (None, ["10.1000/good"]))
        told = asked.find("Boats of thin glass")
        self.assertEqual((told["verdict"], told["work"]["title"]), (api.DIFFERS, lakes))

    def test_the_same_words_in_another_order(self):
        """They are the title of another work, and Crossref has that one alone."""
        self.services.known["10.1000/is"] = record("Is a boat of glass all you need?", "Holm", 2025)
        self.services.preprints["1706.00001"] = ("A boat of glass is all you need", ["Mira Lindqvist", "Ann Roe"], 2017)
        told = self.asked.find("A boat of glass is all you need")
        self.assertEqual((told["verdict"], told["work"]["year"], told["why"]), (api.CONFIRMED, 2017, []))
        del self.services.preprints["1706.00001"]
        told = api.References("tests@example.org", works=self.services.works()).find("A boat of glass is all you need")
        self.assertEqual((told["verdict"], told["work"]), (api.NOT_FOUND, None))

    def test_a_title_that_several_works_have(self):
        """What the same people have printed again is no other work, and the first print counts. But if others have a work
        with the title, none is taken, and the person says which is meant."""
        title, known = "Glass boats", self.services.known
        known["10.1000/again"] = record(title, "Lindqvist", 1997)
        known["10.1000/first"] = record(title, "Lindqvist", 1950, **{"is-referenced-by-count": 900})
        self.services.preprints["1706.00002"] = (title, ["Mira Lindqvist"], 1949)
        told = self.asked.find(title)
        self.assertEqual((told["verdict"], told["work"]["ids"]), (api.CONFIRMED, {"doi": "10.1000/first"}))
        known["10.1000/chapter"] = record(title, "Holm", 1940, **{"is-referenced-by-count": 3})
        told = api.References("tests@example.org", works=self.services.works()).find(title)
        self.assertEqual((told["verdict"], told["work"]), (api.NOT_FOUND, None))
        self.assertEqual(told["why"], ["Several works have this very title: take the one that is meant"])
        self.assertEqual([one["take"] for one in told["meant"]], ["10.1000/first", "10.1000/chapter"])
        self.assertEqual(told["meant"][0]["says"], "Crossref has a work with this title by Lindqvist, 1950")

    def test_a_work_by_its_number(self):
        self.assertEqual(api.numbers("https://doi.org/10.1000/good"), {"doi": "10.1000/good"})
        self.assertEqual(api.numbers("Boats of glass"), {})
        (told,) = self.asked.check(["10.1000/good"])
        self.assertEqual((told["verdict"], told["work"]["title"]), (api.CONFIRMED, "Aspirin and stroke: a trial"))

    def test_the_entries_of_a_file(self):
        text = "\n".join(["Boats sink in the first night.", "References", *BOATS, "Acknowledgements", "We thank Roe."])
        self.assertEqual(api.entries("boats.txt", text.encode()), BOATS)

    def test_a_library_of_ones_own(self):
        """Each file is read once, says which work it is, and all are searched together."""
        said = {
            "glass.txt": "Glass boats on a frozen pond\n\ndoi:10.1000/boats\n\nBoats of glass sink in the first night.",
            "ducks.txt": "What the ducks have seen in winter\n\nThe ducks sleep. A boat sinks now and then.",
        }
        read = {name: api.Source(name, text.encode()) for name, text in said.items()}
        self.assertEqual(read["glass.txt"].numbers, {"doi": "10.1000/boats"})
        titles = ("Glass boats on a frozen pond", "What the ducks have seen in winter")
        self.assertEqual(
            [[one.shows(title) for title in titles] for one in read.values()], [[True, False], [False, True]]
        )
        kept = json.loads(json.dumps({name: one.to_keep() for name, one in read.items()}))
        again = {name: api.Source.kept(one) for name, one in kept.items()}
        for library in (read, again):
            found = api.nearest("Glass boats sink at night", library, 2)
            self.assertEqual(
                [(name, place["text"][:14]) for name, place in found],
                [("glass.txt", "Boats of glass"), ("glass.txt", "Glass boats on")],
            )
        self.assertIsNone(api.Source.kept({**kept["glass.txt"], "cut": 1}))
        self.assertEqual(api.nearest("Nurses", again), [])

    def test_the_number_of_a_paper_in_its_margin(self):
        """And not that of another one, which it cites on its first page."""
        title, stamp = "Glass boats on a frozen pond", "|arXiv:2601.01234v2 [physics.pop-ph] 5 Jan 2026"
        page = [
            (72, 700, 18, title),
            (72, 670, 10, "Mira Lindqvist"),
            (72, 640, 10, "Boats of wood sank before (arXiv:2505.04321)."),
            (30, 200, 14, stamp),
        ]
        source = api.Source("boats.pdf", make_pdf([page]))
        self.assertEqual((source.numbers, source.begins[:28]), ({"arxiv": "2601.01234"}, title))

    def test_a_book_by_its_isbn(self):
        self.services.editions["ISBN:9780306406157"] = {
            "title": "Boats of glass",
            "authors": [{"name": "Mira Lindqvist"}],
        }
        told = self.asked.book("9780306406157")
        self.assertEqual((told["verdict"], told["work"]["title"]), (api.CONFIRMED, "Boats of glass"))
        self.assertEqual(self.asked.book("9780804429573")["verdict"], api.NOT_FOUND)

    def test_where_a_book_has_its_isbn(self):
        """An EPUB says it, or a page at the beginning; a paper has only that of the book in which it was printed."""
        page, number = "Boats of glass sink in the first night.", "ISBN 978-0-306-40615-7 hardback"
        about = "<dc:title>Ponds of ice</dc:title><dc:creator>Mira Lindqvist</dc:creator><dc:date>2009-05-01</dc:date>"
        book = api.Source("boats.epub", epub([f"<p>{number}</p><p>{page}</p>"], about=about))
        self.assertEqual((book.isbn, book.says), ("9780306406157", "Mira Lindqvist. Ponds of ice. 2009"))
        self.assertEqual([book.shows(title) for title in ("Ponds of Ice", "Ponds and lakes")], [True, False])
        for times, isbn in ((700, "9780306406157"), (100, "")):
            source = api.Source("boats.txt", "\n".join([number, *[page] * times]).encode())
            self.assertEqual((source.isbn, source.says), (isbn, ""), times)

    def test_a_book_as_an_epub(self):
        """Its pages are those of the printed book, and it says itself what it is."""
        chapters = ['<p id="p45">The ducks sleep in winter.</p><p>Boats of glass sink in the first night.</p>']
        pages = '<nav epub:type="page-list"><a href="text/1%20one.xhtml#p45">45</a></nav>'
        about = "<dc:title>Boats</dc:title><dc:identifier>doi:10.1000/boats</dc:identifier>"
        source = api.Source("boats.epub", epub(chapters, pages, about))
        first = source.places("Glass boats sink at night", 1)
        self.assertEqual(first, [{"text": "Boats of glass sink in the first night.", "page": None, "printed": "45"}])
        self.assertEqual(source.numbers, {"doi": "10.1000/boats"})

    def test_what_the_person_has_set(self):
        nothing = {"SAYSWHERE_OPENALEX_KEY": ""}
        with (
            tempfile.TemporaryDirectory() as folder,
            mock.patch.dict(os.environ, {"SAYSWHERE_HOME": folder, **nothing}),
        ):
            self.assertEqual((api.folder(), api.settings()), (Path(folder), {"email": "", "openalex_key": ""}))
            (Path(folder) / "settings.json").write_text('{"email": "roe@example.org"}', encoding="utf-8")
            self.assertEqual(api.settings()["email"], "roe@example.org")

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


class OpeningTests(ReaderCase):
    """The text of a cited work, for a program that wants to know whether the work says what is said of it."""

    def setUp(self):
        super().setUp()
        self.asked = api.References(CONTACT, reader=self.reader)

    def test_a_work_with_an_open_copy(self):
        """It was checked before, so nobody is asked again what it is."""
        self.asked.check([GOOD])
        before = len(self.services.hits)
        opened = self.asked.open(GOOD)
        self.assertEqual((opened["told"]["verdict"], opened["part"], opened["why"]), (api.CONFIRMED, "full text", ""))
        self.assertTrue(opened["link"])
        self.assertNotIn(
            "/crossref/works/10.1000/good", {path.split("?")[0] for path in self.services.paths()[before:]}
        )
        source = opened["source"]
        first, *_ = source.passages(["Aspirin lowers the risk of stroke", "fewer strokes in older adults"], 3)
        self.assertIn("aspirin", first["text"].lower())
        self.assertEqual(source.read(first["at"], 1)[0]["text"], first["text"])
        self.assertEqual(source.read(first["at"] + 1, 1)[0]["text"], first["after"])
        self.assertEqual((source.read(source.size), source.numbers["doi"]), ([], "10.1000/good"))

    def test_a_work_without_one(self):
        """Then there is the abstract, or nothing, and why there is no more."""
        opened = self.asked.open("Fox. A study with nothing but an abstract. doi:10.1000/abstract")
        self.assertEqual(
            (opened["part"], opened["source"].read(0, 1)[0]["text"]),
            ("abstract", "Walking after a stroke helps many people."),
        )
        self.assertIn("closed", opened["why"])
        for entry, verdict, why in (
            ("Poe B. A study behind a paywall. J Neurol 2018;7:33. doi:10.1000/closed", api.CONFIRMED, "closed"),
            ("Nobody N. A book that no one registered anywhere at all. Helsinki; 1950.", api.NOT_FOUND, "Not found"),
        ):
            opened = self.asked.open(entry)
            self.assertEqual((opened["told"]["verdict"], opened["source"], opened["part"]), (verdict, None, ""))
            self.assertIn(why, opened["why"])

    def test_a_page_of_the_web(self):
        opened = self.asked.open(f"Office of Health. News of the day. {self.site.base}/news")
        self.assertEqual((opened["part"], opened["link"]), ("web page", f"{self.site.base}/news"))
        self.assertIn("does not lower", opened["source"].passages(["aspirin and the young"], 1)[0]["text"])


if __name__ == "__main__":
    unittest.main()
