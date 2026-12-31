# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Where the text of a source is found: at a service, in an open copy, on a site."""

import unittest
from unittest import mock

from sayswhere.net.fetch import Web
from sayswhere.net.request import Limits
from sayswhere.sources.places import places
from sayswhere.sources.reader import Reader
from tests.support.cases import ReaderCase
from tests.support.files import column, make_pdf
from tests.support.sites import CONTACT, near_web
from tests.support.stand_ins.records import TEI


class FindingTests(ReaderCase):
    def test_who_gets_the_e_mail(self):
        """The services, which ask for it. The site of an open copy may be the author's own: it learns that SaysWhere
        reads there, and not for whom."""
        with mock.patch(
            "sayswhere.sources.reader.Web", lambda contact: Web(contact, Limits(interval=0.0), True, proxies={})
        ):
            self.reader = Reader(CONTACT, works=self.services.works())
        copy = self.look("Lee. A study with a copy in a repository. doi:10.1000/elsewhere")
        page = self.look("Lyon Hospital. News of the day. " + self.site.base + "/news", agreed=True)
        self.assertEqual((copy["part"], page["part"]), ("full text", "web page"))
        self.assertEqual(
            {path for path, _, _ in self.site.hits}, {"/robots.txt", "/.well-known/tdmrep.json", "/open", "/news"}
        )
        for _, _, agent in self.site.hits:
            self.assertRegex(agent, r"^SaysWhere/\S+ \(\+https://github\.com/SergeyChere/sayswhere; ")
        self.assertTrue(all(CONTACT in agent for _, _, agent in self.services.hits))

    def test_what_is_read_of_a_source(self):
        good = self.look("Peto R. Aspirin and stroke: a trial. J Neurol 2018. doi:10.1000/good")
        self.assertEqual(
            [good[k] for k in ("outcome", "part", "where", "url", "found")],
            ["read", "full text", "PubMed Central", "https://pmc.ncbi.nlm.nih.gov/articles/PMC111/", True],
        )
        first = places("Aspirin lowers the risk of stroke", good["sentences"])[0]
        self.assertEqual(
            (first["text"], first["relays"]),
            ("Daily aspirin lowered the risk of stroke by a fifth over five years.", True),
        )
        self.assertEqual([one["text"][:8] for one in good["sentences"] if one.get("relays")], ["Daily as", "Bleeding"])
        retracted = self.look("Roe. A study that was withdrawn. doi:10.1000/retracted")
        self.assertEqual(
            (retracted["retracted"], retracted["notices"][0]["label"], retracted["outcome"]),
            (True, "Retraction", "closed"),
        )
        copy = self.look("Lee. A study with a copy in a repository. doi:10.1000/elsewhere")
        self.assertEqual((copy["outcome"], copy["part"], copy["url"]), ("read", "full text", self.site.base + "/open"))
        pdf = self.look("Kim. A study whose open copy is a file. doi:10.1000/pdf")
        self.assertEqual(
            (pdf["outcome"], pdf["pdf"], "sentences" in pdf), ("only-pdf", self.site.base + "/open.pdf", False)
        )
        abstract = self.look("Fox. A study with nothing but an abstract. doi:10.1000/abstract")
        self.assertEqual(
            (abstract["outcome"], abstract["part"], abstract["without"], abstract["sentences"][0]["text"]),
            ("read", "abstract", "closed", "Walking after a stroke helps many people."),
        )
        arxiv = self.look("Wadden D. Fact or Fiction: Verifying Scientific Claims. arXiv:2004.99999 arXiv:2104.12345")
        self.assertEqual((arxiv["outcome"], arxiv["why"]), ("not-found", "no such number at arXiv"))
        self.services.open_page = self.site.base + "/short"
        short = self.look("Lee. A study with a copy in a repository. doi:10.1000/elsewhere")
        # too short to be the paper, and called so
        self.assertEqual((short["outcome"], short["part"]), ("read", "web page"))
        page = self.look("Lyon Hospital. News of the day. " + self.site.base + "/news")
        self.assertEqual((page["outcome"], page["link"]), ("address", self.site.base + "/news"))  # not opened unasked
        self.assertNotIn("/news", self.site.paths())
        page = self.look("Lyon Hospital. News of the day. " + self.site.base + "/news", agreed=True)
        self.assertEqual((page["outcome"], page["part"], page["title"]), ("read", "web page", "News of the day"))
        known = self.look("Peto R. Aspirin and stroke: a trial. J Neurol 2018;5:1-9. " + self.site.base + "/news")
        # a work that Crossref knows
        self.assertEqual((known["ids"]["doi"], known["part"]), ("10.1000/good", "full text"))
        asked = len(self.services.hits)
        self.assertEqual(
            self.look(
                "In 2019 we took fifty adults who had had a stroke, and we asked them what they ate and how far "
                "they walked."
            )["outcome"],
            "not-asked",
        )
        self.assertEqual(len(self.services.hits), asked)  # a paragraph taken for an entry is not sent anywhere
        nothing = self.look("Nobody N. A book that no one registered anywhere at all. 1950.")
        self.assertEqual(
            (nothing["outcome"], nothing["why"]), ("not-found", "not at Crossref, arXiv, Europe PMC or Open Library")
        )

    def test_a_text_that_openalex_keeps(self):
        """Where no open page can be read, with the person's key: what GROBID has read out of an open PDF. Not where the
        paper's site keeps programs out, unless the licence is open; and when the free allowance of a day is used up, it
        says so."""
        entry = "Kim. A study whose open copy is a file. doi:10.1000/pdf"
        self.services.kept = {"10.1000/pdf": TEI, "10.1000/elsewhere": TEI}
        self.assertEqual(self.look(entry)["outcome"], "only-pdf")  # without a key nothing is asked for
        self.reader.finder.works = self.services.works(openalex_key="a-key")
        kept = self.look(entry)
        self.assertEqual(
            [kept[k] for k in ("outcome", "part", "where", "url")],
            ["read", "full text", "OpenAlex, out of its PDF", self.site.base + "/open.pdf"],
        )
        self.assertEqual(
            [(one["text"][:19], one.get("relays", False)) for one in kept["sentences"]],
            [
                ("We asked who walks.", False),
                ("Walking for half an", True),
                ("They were asked in ", True),
                ("Nobody was asked tw", False),
            ],
        )
        # it does not know one of the fields that are asked for
        self.services.failing = {"/openalex/works/https": [400]}
        self.assertEqual(self.look(entry)["outcome"], "only-pdf")
        self.services.failing = {"/content/": [429]}
        spent = self.look(entry)
        # it is not asked again
        self.assertEqual(
            (
                spent["outcome"],
                self.look(entry)["outcome"],
                sum(path.startswith("/content/") for path in self.services.paths()),
            ),
            ("allowance", "allowance", 2),
        )
        self.reader.finder.works.wake()
        self.assertEqual(self.look(entry)["part"], "full text")
        self.site.routes["/robots.txt"] = (200, {}, b"User-agent: sayswhere\nDisallow: /\n")
        self.reader.finder.web, entry = (
            near_web(interval=0.0),
            "Lee. A study with a copy in a repository. doi:10.1000/elsewhere",
        )
        self.assertEqual(self.look(entry)["outcome"], "refused-robots")
        self.services.licence = "cc-by"
        self.assertEqual(self.look(entry)["where"], "OpenAlex, out of its PDF")

    def test_an_open_copy_that_is_only_a_pdf(self):
        """It is read as a file that the person gives is, each sentence with its page, if it is the paper, and has a
        text, and its site lets programs read it; otherwise it says why not. So is a paper of arXiv that is not there as
        a page."""
        entry = "Kim. A study whose open copy is a file. doi:10.1000/pdf"

        def page(*lines):
            return column([*lines, *["Nobody was asked twice, and nobody was paid for it."] * 20], 72, 720)

        paper = make_pdf(
            [
                page("A study whose open copy is a file", "We asked fifty adults who walk every day."),
                page("Those who walked for half an hour slept better."),
            ]
        )
        self.site.routes["/open.pdf"] = (200, {"Content-Type": "application/pdf"}, paper)
        read = self.look(entry)
        self.assertEqual(
            [read.get(k) for k in ("outcome", "part", "where", "url", "kind", "file")],
            ["read", "full text", f"a PDF at {self.site.base[7:]}", f"{self.site.base}/open.pdf", "pdf", None],
        )
        self.assertEqual(
            [one["page"] for one in read["sentences"] if one["text"].startswith(("We asked", "Those who"))], [0, 1]
        )
        self.look(entry)
        self.assertEqual(self.site.paths().count("/open.pdf"), 1)  # it is not asked for again
        # another file, a scan, one that is torn
        for body, barred in (
            (make_pdf([page("The annual report of the hospital of Lyon")]), "read"),
            (make_pdf([[]]), "pdf"),
            (paper[:200], "pdf"),
            (b"%PDF-1.4 and no more", "pdf"),
        ):
            self.site.routes["/open.pdf"], self.reader.finder.web = (
                (200, {"Content-Type": "application/pdf"}, body),
                near_web(interval=0.0),
            )
            shut = self.look(entry)
            self.assertEqual((shut["outcome"], shut["barred"]), ("only-pdf", barred))
        self.site.routes["/open.pdf"], self.reader.finder.web = (403, {}, b""), near_web(interval=0.0)
        self.assertEqual(
            [self.look(entry)[k] for k in ("outcome", "barred", "note")],
            ["only-pdf", "http-error", "the site answered 403"],
        )
        self.site.routes.update(
            {"/open.pdf": (200, {}, paper), "/robots.txt": (200, {}, b"User-agent: *\nDisallow: /open.pdf\n")}
        )
        self.reader.finder.web = near_web(interval=0.0)
        self.assertEqual(
            ([self.look(entry)[k] for k in ("outcome", "barred")], self.site.paths().count("/open.pdf")),
            (["only-pdf", "refused-robots"], 6),
        )
        boats = make_pdf([page("Paper boats that cross a lake by themselves", "They sank in the end, all but one.")])
        self.site.routes["/pdf/2201.00077"] = (200, {"Content-Type": "application/pdf"}, boats)
        with mock.patch("sayswhere.sources.finder.ARXIV", self.site.base):
            read = self.look(
                "Lindqvist M, Brandt Y. Paper boats that cross a lake by themselves. arXiv:2201.00077, 2022."
            )
        self.assertEqual((read["part"], read["url"]), ("full text", f"{self.site.base}/pdf/2201.00077"))


if __name__ == "__main__":
    unittest.main()
