# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 SergeyChere
"""What one service has and another has not, and services that do not answer."""

import threading
import time
import unittest
from unittest import mock
from urllib.error import HTTPError

from sayswhere.catalogues.loose_search import LooseSearch
from sayswhere.catalogues.questions import Question
from sayswhere.catalogues.services.addresses import Addresses, Manners
from sayswhere.catalogues.services.service import Service
from sayswhere.catalogues.works import Works
from sayswhere.references.comparing.differences import differs
from sayswhere.references.reading.numbers import identifiers
from tests.support.cases import WorksCase
from tests.support.sites import CONTACT
from tests.support.stand_ins.records import record


class ServiceTests(WorksCase):
    def test_a_second_source(self):
        """What Crossref does not have is looked for at OpenAlex, with a key, before it is said to be found nowhere."""
        book, data = (
            "Bridge M. A handbook of rivers and their bridges. Oslo Press; 1987.",
            "River O. Counts of the rivers of the north. Zenodo; 2021.",
        )
        self.assertEqual(
            (self.resolved(book)["why"], [path for path in self.services.paths() if path.startswith("/openalex")]),
            ("not at Crossref, arXiv, Europe PMC or Open Library", []),
        )
        self.works.services.openalex.key = "a-key"
        found = self.resolved(book)
        self.assertEqual(
            [found[k] for k in ("found", "ids", "title", "author", "year", "link", "openalex")],
            [
                True,
                {},
                "A handbook of rivers and their bridges",
                "Bridge",
                1987,
                "https://library.example.org/rivers",
                "W77",
            ],
        )
        self.assertEqual(
            (self.resolved(data)["ids"], self.resolved(data)["found"]), ({"doi": "10.5281/zenodo.77"}, True)
        )
        for entry in (
            "Lake M. A handbook of rivers and their bridges. Oslo Press; 1987.",
            "Bridge M. A handbook of rivers and their bridges, volume two, on lakes. Oslo Press; 1999.",
        ):
            self.assertEqual(
                (self.resolved(entry)["found"], self.resolved(entry)["why"]),
                (False, "not at Crossref, arXiv, OpenAlex, Europe PMC or Open Library"),
                entry,
            )
        # a word is no title to search for
        self.assertEqual(self.resolved("Bridge M. Rivers. 1987.")["why"], "not at Crossref")
        self.services.failing = {"/openalex/": [500] * 9}
        work = self.resolved(book)  # what did not answer is not among those that do not have it
        self.assertEqual(
            (work["why"], work["missed"], work["unreached"]),
            ("not at Crossref, arXiv, Europe PMC or Open Library", ["OpenAlex"], ""),
        )

    def test_a_paper_that_only_arxiv_has(self):
        """It is found by its title, also where a word of it is wrong; and arXiv is asked once, for it tells the
        abstract as well."""
        right = (
            "Mira Lindqvist, Yuki Brandt, Otto Fernsby, Pilar Quist, and Ravi Ostrom. Paper boats that cross a lake "
            "by themselves. In ICLR, 2023."
        )
        work = self.works.known({}, right)
        self.assertEqual(
            (work["found"], work["ids"], work["by"], work["year"], work["people"][:2], work["abstract"]),
            (
                True,
                {"arxiv": "2201.00077"},
                "title",
                2022,
                ["Mira Lindqvist", "Yuki Brandt"],
                "We made them and we watched them.",
            ),
        )
        self.assertEqual(
            (differs(work["differs"]), sum(path.startswith("/arxiv") for path in self.services.paths())), (False, 1)
        )
        near = self.resolved(right.replace("a lake", "a river"))["near"]
        self.assertEqual(
            (near["at"], near["take"], near["differs"]["title"], near["more"]),
            ("arXiv", "arXiv:2201.00077", [["lake", "river"]], 2),
        )
        # half of the names are enough
        self.assertEqual(
            self.resolved(right.replace("Mira Lindqvist", "Mira Lindqvst"))["ids"], {"arxiv": "2201.00077"}
        )
        # a preprint is printed up to five years later
        self.assertEqual(self.resolved(right.replace("2023", "2027"))["found"], True)
        self.assertEqual(self.resolved(right.replace("2023", "2029"))["found"], False)

    def test_when_arxiv_does_not_answer(self):
        """DataCite keeps the DOIs of all its papers, and is asked in its place: for a title, for people, for a number.
        What it does not have says nothing, and where it does not answer either, the reference is not fully checked."""
        right = (
            "Mira Lindqvist, Yuki Brandt, Otto Fernsby, Pilar Quist, and Ravi Ostrom. Paper boats that cross a lake "
            "by themselves. In ICLR, 2023."
        )
        renamed = (
            "Mira Lindqvist, Yuki Brandt, and Otto Fernsby. Boats of paper that swim over the lake by themselves. In "
            "ICLR, 2023."
        )
        self.services.failing = {"/arxiv": [503] * 99}
        work = self.works.known({}, right)
        self.assertEqual(
            (
                work["found"],
                work["ids"],
                work["year"],
                work["people"][:2],
                work["abstract"],
                differs(work["differs"]),
                work.get("missed"),
            ),
            (
                True,
                {"arxiv": "2201.00077"},
                2022,
                ["Lindqvist, Mira", "Brandt, Yuki"],
                "We made them and we watched them.",
                False,
                None,
            ),
        )
        self.assertEqual(self.resolved(renamed).get("near", {}).get("take"), "arXiv:2201.00077")
        work = self.works.known(
            {"arxiv": "2201.00077"},
            "Lindqvist M, Zhou W, Berg H. Paper boats that cross a lake by themselves. arXiv:2201.00077",
        )
        self.assertEqual((work["differs"]["others"], work["unreached"]), (["Zhou W", "Berg H"], ""))
        self.assertEqual(
            self.works.known({"arxiv": "2612.99999"}, "Roe A. A paper of today. arXiv:2612.99999")["unreached"][:5],
            "arXiv",
        )
        self.services.failing["/datacite"] = [500] * 99
        self.works.wake()
        self.assertEqual((self.resolved(right)["found"], self.resolved(right)["missed"]), (False, ["arXiv"]))

    def test_a_paper_that_only_europe_pmc_has(self):
        """It gives the newest papers first, and many of them end like this one."""
        self.services.medline = [
            {"title": f"{what} in the life of ponds.", "authorString": who, "pubYear": year, "pmid": pmid}
            for what, who, year, pmid in (
                ("The role of paper boats", "Lindqvist M, Brandt Y.", "2012", "12000001"),
                *((f"New frog number {n}", "Fox C.", "2026", f"3600000{n}") for n in range(6)),
            )
        ]
        work = self.resolved(
            "Lindqvist M, Brandt Y. The role of paper boats in the life of ponds. J Ponds 2012;31:184-95."
        )
        self.assertEqual((work["found"], work["ids"], differs(work["differs"])), (True, {"pmid": "12000001"}, False))
        # no whole title, and a word of its first half is wrong
        near = self.resolved(
            "Lindqvist M, Brandt Y. The role of glass boats in the life of ponds. J Ponds 2012;31:184-95."
        )
        self.assertEqual((near["found"], near.get("near")), (False, None))

    def test_a_paper_that_only_its_people_find(self):
        """No phrase of its title is found, for a word is cut there in another way; that the same people have signed it
        does find it, and then it is the work itself, not one that is like it."""
        work = self.resolved(
            "Mira Lindqvist, Yuki Brandt, Otto Fernsby, Pilar Quist, and Ravi Ostrom. Paperboats that cross a "
            "lake by them-selves. 2022."
        )
        self.assertEqual(
            (work["found"], work["ids"], work.get("near"), differs(work["differs"])),
            (True, {"arxiv": "2201.00077"}, None, False),
        )

    def test_what_cannot_be_told(self):
        """A title in another alphabet; a title of one word; a page with a letter; papers that all begin at page 1."""
        self.assertFalse(
            self.resolved("Иванов И. И. Сон и речь у взрослых. Вопросы, 2017. doi:10.1000/good").get("other")
        )
        self.services.known.update(
            {
                "10.1000/short": record("Torticollis", "Simmons", 1915, "JAMA", "JAMA", "64", "645a"),
                "10.1000/one": record("A first", "Wang", 2021, "Aerospace", "Aerosp", "2021", "1-12"),
                "10.1000/two": {
                    **record("Sleep in space", "Wang", 2021, "Aerospace", "Aerosp", "2021", "1-9"),
                    "author": [{"family": "Wang"}, {"family": "Zhou"}],
                },
            }
        )
        self.assertEqual(self.resolved("Simmons HJ. Torticollis. JAMA 1915;64:645.")["ids"].get("doi"), "10.1000/short")
        self.assertFalse(self.resolved("Simmons HJ. A cure for torticollis in horses. The Lancet 1915;7:12.")["found"])
        self.assertEqual(self.resolved("HJ Simmons, JAMA 64, 645 (1915)")["ids"].get("doi"), "10.1000/short")
        self.assertEqual(self.resolved("W. Wang, Q. Zhou, Aerosp. 2021, 1 (2021)")["ids"].get("doi"), "10.1000/two")
        self.assertNotEqual(self.resolved("W. Wang, B. Roe, Aerosp. 2021, 1 (2021)")["ids"].get("doi"), "10.1000/two")

    def test_a_service_that_falls_silent(self):
        """Those that wait for their turn do not each find out for themselves, or a list of a hundred references would
        take an hour; and the longer it is silent, the less often it is asked."""
        service, asked = Service("Europe PMC", Manners(CONTACT, 0.001, {})), []

        def silent(request, timeout):
            asked.append(request.full_url)
            time.sleep(0.02)
            raise TimeoutError

        with mock.patch.object(service.opener, "open", silent):
            threads = [threading.Thread(target=service.get, args=(f"http://127.0.0.1:9/{n}",)) for n in range(20)]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join()
            self.assertEqual((len(asked), service.get("http://127.0.0.1:9/")), (3, (0, b"")))
            self.assertEqual(service.trouble, "Europe PMC did not answer")
            left = []
            for _ in range(5):  # each time that it is asked again, it is silent
                left.append(round((service.until - time.monotonic()) / 60))
                for _ in range(3):
                    service.until = 0.0
                    service.get("http://127.0.0.1:9/")
            self.assertEqual(left, [1, 2, 4, 8, 8])

    def test_a_service_that_asks_for_patience(self):
        """Crossref repeats "too many requests" to the same question for some ten seconds: so the second wait is longer
        than the first one. And the next questions come more slowly."""
        service, held = Service("Crossref", Manners(CONTACT, 0.001, {}), pauses=3), []
        for asked, waits in (("", [5.0, 10.0]), ("7", [7.0, 7.0]), ("3600", [30.0, 30.0])):
            held.clear()
            too_fast = HTTPError("http://127.0.0.1:9/", 429, "", {"Retry-After": asked} if asked else {}, None)
            opened = mock.Mock(side_effect=[too_fast, too_fast, mock.MagicMock()])
            with (
                mock.patch.object(service.opener, "open", opened),
                mock.patch.object(service.gate, "hold", held.append),
            ):
                service.get("http://127.0.0.1:9/")
            self.assertEqual((held, service.trouble, opened.call_count), (waits, "", 3), asked)
        self.assertAlmostEqual(service.gate.pause, 0.003 * 1.5**6)

    def test_an_error_is_no_answer(self):
        """Only "there is no such thing" says that a work does not exist. Of a service that answers with an error, or
        with some other page, the name is told, and nothing is said against the reference."""
        for path, entry, name in (
            ("/crossref/works", "Peto R. Aspirin and stroke: a trial. J Neurol 2018;5:1-9.", "Crossref"),
            ("/crossref/works/", "Peto R. doi:10.1000/good", "Crossref"),
            ("/handles/", "Nobody N. doi:10.9999/nowhere", "doi.org"),
            ("/europepmc/", "Roe. PMID: 99999", "Europe PMC"),
            ("/arxiv", "Someone. arXiv:2004.99999", "arXiv"),
            ("/openalex/", "Poe. doi:10.1000/closed", "OpenAlex"),
        ):
            for status in (500, 504, 403, 429, 200):
                self.services.failing, works = {path: [status] * 9}, self.services.works(openalex_key="a-key")
                work = works.resolve(identifiers(entry), entry)
                works.at_pmc(work, entry)
                if work["ids"].get("arxiv"):
                    works.at_arxiv(work, entry)
                works.open_copies(work)
                self.assertTrue(work["unreached"].startswith(name), (path, status, work["unreached"]))
                self.assertEqual((work["found"], work.get("why")), (True, None), (path, status))
        self.services.failing = {"/crossref/works": [504]}  # one stumble is got over
        work = self.resolved("Peto R. Aspirin and stroke: a trial. J Neurol 2018;5:1-9.")
        self.assertEqual((work["ids"].get("doi"), work["unreached"]), ("10.1000/good", ""))
        self.services.failing = {"/arxiv": [400]}  # so arXiv says that a number is none
        work = self.resolved("Someone. arXiv:2099.99999")
        self.works.at_arxiv(work)
        self.assertEqual((work["unreached"], work["why"]), ("", "no such number at arXiv"))

    def test_a_service_that_is_asked_twice_and_silent_twice(self):
        """Crossref is asked in loose words for the works of a year, and for those of the people: its silence is told
        once."""
        self.services.failing, work = {"/crossref/": [403] * 9}, {}
        question = Question("Lindqvist M, Brandt Y. Glass boats that sink in a pond at once. J Ponds 1988;2:5-9.")
        LooseSearch(self.works.services, work, question).records()
        self.assertEqual(work["missed"], ["Crossref"])

    def test_a_service_that_fails_is_left_alone(self):
        """For a minute, after three failures in a row, unless the person wants another try."""
        self.services.failing = {"/crossref/": [403] * 9}
        works = self.services.works(pause=0.001)
        self.assertEqual({works.resolve({"doi": "10.1000/good"})["unreached"][:8] for _ in range(6)}, {"Crossref"})
        self.assertEqual(len(self.services.hits), 3)
        self.services.failing = {}
        works.wake()
        self.assertEqual(works.resolve({"doi": "10.1000/good"})["unreached"], "")

    def test_services_that_cannot_be_reached(self):
        nowhere = "http://127.0.0.1:9"  # nothing listens there
        everywhere = Addresses(**dict.fromkeys(Addresses.__dataclass_fields__, nowhere))
        works = Works(CONTACT, addresses=everywhere, pause=0.0, proxies={})
        for entry in ("doi:10.1000/good", "Peto R. Aspirin and stroke: a trial. 2018."):
            work = works.resolve(identifiers(entry), entry)
            self.assertTrue(work.get("unreached"))
            self.assertNotEqual(work.get("why"), "no such DOI")


if __name__ == "__main__":
    unittest.main()
