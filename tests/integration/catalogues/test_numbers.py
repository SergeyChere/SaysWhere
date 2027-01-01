# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 SergeyChere
"""A work that a reference names by its number."""

import unittest

from sayswhere.references import slips, wrong_with
from sayswhere.references.reading.numbers import identifiers
from tests.support.cases import WorksCase
from tests.support.sites import CONTACT
from tests.support.stand_ins.records import notice, record


class NumberTests(WorksCase):
    def test_notices(self):
        retracted, again, corrected = (
            self.resolved(f"Roe. doi:10.1000/{doi}") for doi in ("retracted", "reinstated", "closed")
        )
        self.assertEqual(
            (retracted["retracted"], retracted["notices"]),
            (
                True,
                [
                    {
                        "type": "retraction",
                        "label": "Retraction",
                        "date": "2019-07-26",
                        "url": "https://doi.org/10.1000/notice",
                    }
                ],
            ),
        )
        self.assertEqual(
            (again["retracted"], [n["type"] for n in again["notices"]]), (False, ["retraction", "reinstatement"])
        )
        self.assertEqual((corrected["retracted"], [n["type"] for n in corrected["notices"]]), (False, ["correction"]))
        self.assertTrue(all(CONTACT in agent and "SaysWhere/" in agent for _, _, agent in self.services.hits))
        self.assertTrue(
            any("mailto=tests%40example.org" in path for path in self.services.paths() if path.startswith("/crossref"))
        )

    def test_the_day_of_a_notice(self):
        """A publisher that puts the notice under the number of the work itself gives the day of the work, as a rule."""
        doi, later = "10.1000/in-its-place", notice("retraction", 2020, 2, 3)
        for day, told in (((2015,), ""), ((2015, 6, 30), ""), ((2019, 7), "2019-07")):
            own = {**notice("retraction", *day), "DOI": doi.upper()}
            self.services.known[doi] = record("A study of ducks", "Roe", 2015, **{"updated-by": [later, own]})
            work = self.services.works().resolve({"doi": doi}, f"Roe. doi:{doi}")
            self.assertEqual(
                ([one["date"] for one in work["notices"]], work["retracted"]), ([told, "2020-02-03"], True)
            )

    def test_references_that_are_not_what_they_say(self):
        """A DOI that does not exist, another work's DOI and a real title stretched are not "found"; a genuine reference
        is, also with a DOI of another agency than Crossref, a shortened title, or no title at all."""
        for entry in (
            "Peto R. Aspirin and stroke: a trial. J Neurol 2018. doi:10.1000/good",
            "Peto R, et al. Aspirin and stroke: a trial. J Neurol 2018;5:1-9.",
            "Peto R. Aspirin. J Neurol 2018. doi:10.1000/good",
            "R. Peto, J. Neurol. 5, 1 (2018), doi:10.1000/good",
            "Lee A. Stroke scans, a data set. Zenodo 2022. doi:10.5281/zenodo.123456",
        ):
            work = self.resolved(entry)
            self.assertTrue(work["found"] and not work.get("other"), entry)
        for entry, why in (
            ("Fabricated A. Low-dose aspirin equals high dose. Lancet 2021. doi:10.9999/no-such-2021", "no such DOI"),
            (
                "Ghost D. Aspirin and stroke in outer space: a randomised trial. Radiology 2023;301:12-19.",
                "not at Crossref, arXiv, Europe PMC or Open Library",
            ),
            (
                "Phantom E. Sleep doubles the speed of recovery. Neurology 2020;95:1-9.",
                "not at Crossref, arXiv, Europe PMC or Open Library",
            ),
        ):
            work = self.resolved(entry)
            self.assertEqual((work["found"], work.get("why")), (False, why), entry)
        other = self.resolved(
            "Nobody C. Exercise halves recurrent stroke: a cohort study. Stroke 2022. doi:10.1000/barley"
        )
        self.assertEqual(
            (other["found"], other.get("other"), other["title"]),
            (True, True, "Soil acidity and the growth of barley in northern Finland"),
        )

    def test_before_a_doi_is_said_not_to_exist(self):
        """A line may have cut it: what stands behind the space is tried with it, and only then is anything said."""
        self.services.known["10.1000/film.2007.12.043"] = record("Families on the screen of a small town", "Lee", 2007)
        cut = self.resolved(
            "Lee A. Families on the screen of a small town. J Neurol 2007. doi:10.1000/film. 2007.12.043."
        )
        self.assertEqual(
            (cut["found"], cut["ids"], cut["title"]),
            (True, {"doi": "10.1000/film.2007.12.043"}, "Families on the screen of a small town"),
        )
        # what is left of it may be another work's
        self.services.known["10.1000/film"] = record("Something else that is about horses", "Roe", 1990)
        self.assertFalse(
            self.resolved(
                "Lee A. Families on the screen of a small town. J Neurol 2007. doi:10.1000/film. 2007.12.043."
            ).get("other")
        )

    def test_a_number_in_the_address_of_a_file(self):
        """The address goes on behind the DOI, with numbers of its own. The DOI alone is asked for before it is said
        that there is none."""
        entry = (
            "Peto R. Aspirin and stroke: a trial. J Neurol 2018;5:1-9. "
            "https://pubs.example.org/j/article-pdf/doi/10.1000/good/13972503/132503_1_online.pdf"
        )
        work = self.resolved(entry)
        self.assertEqual(
            (work["found"], work["ids"], work["link"]), (True, {"doi": "10.1000/good"}, "https://doi.org/10.1000/good")
        )
        work = self.resolved(
            entry.replace("Peto R. Aspirin and stroke: a trial", "Roe A. The weather of the ponds in the north")
        )
        self.assertEqual((work["found"], work["why"]), (False, "no such DOI"))

    def test_two_dashes_in_a_number(self):
        """Somebody has written them for LaTeX, which makes one longer dash of them."""
        self.services.known["10.1000/2307-0919.1014"] = record(
            "Boats of the ponds: a model in its context", "Lindqvist", 2011
        )
        work = self.resolved(
            "Lindqvist M. Boats of the ponds: a model in its context. J Ponds 2011;2:1. "
            "https://doi.org/10.1000/2307--0919.1014."
        )
        self.assertEqual((work["found"], work["ids"]), (True, {"doi": "10.1000/2307-0919.1014"}))

    def test_a_number_alone_describes_no_work(self):
        """An address or a number, with the day when it was seen at most, says nothing that could speak against the
        work; a name with a journal does."""
        for entry in (
            "https://doi.org/10.1000/barley",
            "http://dx.doi.org/10.1000/barley",
            "doi:10.1000/barley",
            "10.1000/barley",
            "[3] https://doi.org/10.1000/barley.",
            "Available from: https://doi.org/10.1000/barley (accessed 12 May 2023).",
            "https://doi.org/10.1000/barley. Accessed March 5, 2021",
            "https://doi.org/10.1000/barley; May 2021.",
            "Virtanen. https://doi.org/10.1000/barley",
            "https://www.agronomy.example/articles/soils/north/10.1000/barley",
        ):
            work = self.resolved(entry)
            self.assertEqual((work["title"][:12], work["other"]), ("Soil acidity", False), entry)
        for entry in (
            "Smith J. J Neurol 2018;5:1-9. https://doi.org/10.1000/barley",
            "Smith J. Aspirin and stroke in older adults. 2018. Available from: https://doi.org/10.1000/barley "
            "(accessed 12 May 2023).",
        ):
            self.assertTrue(self.resolved(entry)["other"], entry)
        self.services.hits.clear()
        self.assertEqual(
            self.resolved("Peto R. Aspirin and stroke: a trial. doi:10.1000/good. 2018;5:1-9.")["ids"],
            {"doi": "10.1000/good"},
        )
        self.assertEqual(len(self.services.hits), 1)  # a number that is right is asked for once
        self.assertEqual(self.resolved("Nobody N. A paper. doi:10.9999/no-such. 2021;5:1-9.")["why"], "no such DOI")

    def test_a_number_of_arxiv_is_no_year(self):
        """ "arXiv:1912.00055" is of 2019. A reference that gives the people and the number alone was said to lead to
        another work."""
        for entry in ("A. Berg and W. Zhou, [arXiv:1912.00055 [cs.SD]].", "Berg A, Zhou W. arXiv:1912.00055."):
            work = self.works.known(identifiers(entry), entry)
            self.assertEqual(
                (work["title"], work["other"]),
                ("Counting the sleeping birds of a city with a microphone", False),
                entry,
            )
        self.assertTrue(
            self.works.known({"arxiv": "1912.00055"}, "P. Quist and O. Fernsby, [arXiv:1912.00055 [cs.SD]].")["other"]
        )

    def test_a_number_of_a_work_like_it(self):
        """The number that was given leads to another work of the same field: half of the words of its title stand in the
        reference as well, or a name. Nothing was said of that."""
        title, people = self.services.preprints["2201.00077"][:2]
        self.services.known["10.1000/crossing"] = {
            **record(title, "", 2022, "Ponds", "Ponds", "12", "1-9"),
            "author": [dict(zip(("given", "family"), one.split())) for one in people],
        }
        for said in (
            "Holm A, Fox C. How to cross a lake in paper boats by night.",
            "Holm A, Brandt Y, Roe B, Fox C. Boats on a lake: a survey of what they carry. Ponds 2022;5:77-80.",
        ):
            for number in ("arXiv:2201.00077", "doi:10.1000/crossing"):
                work = self.works.known(identifiers(number), entry := f"{said} {number}")
                self.assertEqual((work["other"], work["title"], work["differs"]), (True, title, {}), entry)

    def test_a_number_of_another_work_of_its_people(self):
        """A preprint may have been renamed since: then its two titles have a word in common, and the new one is told. If
        they have none, the number is that of another work; so it is with one who has signed both alone."""
        self.services.preprints["2203.00001"] = ("Paper boats on thin ice", ["Mira Lindqvist"], 2022)
        for title, other, told in (
            (
                "How many boats there are on a pond",
                False,
                "its title has \u201cPaper boats on thin ice\u201d, not \u201cHow many boats there are on a pond\u201d",
            ),
            (
                "How many ducks there are on a pond",
                "title",
                "Its number leads to a work of the same people with another title: \u201cPaper boats on thin ice\u201d",
            ),
        ):
            entry = f"Lindqvist M. {title}. arXiv:2203.00001 (2022)."
            work = {"found": True, **self.works.known(identifiers(entry), entry)}
            self.assertEqual((work["other"], [*wrong_with(work, entry), *slips(work, entry)]), (other, [told]), entry)

    def test_a_number_of_another_team(self):
        """Every team is called a collaboration: its own name tells it from the others."""
        self.services.preprints["2203.00002"] = ("Search for ducks at the NORTH pond", ["NORTH Collaboration"], 2022)
        for team, other in (("SOUTH", True), ("NORTH", "title")):
            entry = f"{team} Collaboration, Measurement of the ice on a lake in winter, Ponds 5 (2022) 12, arXiv:2203.00002."
            self.assertEqual(self.works.known(identifiers(entry), entry)["other"], other, entry)

    def test_a_number_that_holds_its_place(self):
        """The volume and the page of the work stand in its DOI, and not in the reference, which names another place."""
        known = record("The weather of the northern ponds", "Holm", 2016, "Journal of Ponds", "J Ponds", "816", "49")
        self.services.known["10.1000/0004-637x/816/2/49"] = known
        entry = "Lindqvist, M., Brandt, Y., & Quist, P. 2025, Pond Rev, 137, 44, doi: 10.1000/0004-637X/816/2/49"
        self.assertTrue(self.resolved(entry)["other"])

    def test_a_number_that_datacite_has_given_out(self):
        """What it is was not known, so that nothing could speak against it. A year is that in which somebody has put the
        work there; and data are cited in many ways, so only what has nothing of them is another work."""
        report = ("How boats of paper cross a lake", ["Mira Lindqvist", "Yuki Brandt"], 2021, "Report")
        counts = ("Counts of ducks on ponds, by the hour, from 1990 to the present", ["Ann Holm"], 2019, "Dataset")
        self.services.deposits.update({"10.5281/zenodo.11": report, "10.5281/zenodo.12": counts})
        for entry, title, other, differs in (
            (
                "Lindqvist M, Brandt Y. How boats of paper cross a lake. 2018. doi:10.5281/zenodo.11",
                report[0],
                False,
                {},
            ),
            (
                "Roe A, Fox C. Why ducks sleep on ice in the north. Ponds 2019;5:1. doi:10.5281/zenodo.11",
                report[0],
                True,
                {},
            ),
            ("Lake Service. Hourly ducks, a data set, 2020. doi:10.5281/zenodo.12", counts[0], False, {}),
            ("Roe A, Fox C. Why do boats sink in the night? Moss 2019;5:1. doi:10.5281/zenodo.12", counts[0], True, {}),
        ):
            work = self.resolved(entry)
            told = {what: one for what, one in work["differs"].items() if what not in ("met", "of")}
            self.assertEqual((work["title"], work["other"], told), (title, other, differs), entry)

    def test_a_number_of_arxiv_beside_a_doi(self):
        """It was never looked at. If it leads elsewhere that is told, and nothing is taken from there: not the abstract,
        nor the text. A preprint may have another title than its print."""
        lake, preprints = "Paper boats on thin ice", self.services.preprints
        known = {
            **record(lake, "", 2022, "Ponds", "Ponds", "12", "1-9"),
            "author": [{"family": "Lindqvist", "given": "Mira"}, {"family": "Brandt", "given": "Yuki"}],
        }
        preprints["2203.00003"] = ("How thin may ice be under a boat", ["Mira Lindqvist", "Yuki Brandt"], 2021)
        entry = f"M. Lindqvist, Y. Brandt, {lake}, Ponds 12 (2022) 1, doi:10.1000/ice, arXiv:{{}} [ice-ph]."
        elsewhere = f"Its number arXiv:1912.00055 leads to another work: \u201c{preprints['1912.00055'][0]}\u201d"
        for abstract in ({}, {"abstract": "<jats:p>They float.</jats:p>"}):
            self.services.known["10.1000/ice"] = {**known, **abstract}
            for number, told, ids in (
                ("2203.00003", [], {"doi": "10.1000/ice", "arxiv": "2203.00003"}),
                ("1912.00055", [elsewhere], {"doi": "10.1000/ice"}),
            ):
                said = entry.format(number)
                work = self.works.known(identifiers(said), said)
                self.assertEqual(
                    (work["title"], work["ids"], wrong_with(work, said)), (lake, ids, told), (number, abstract)
                )
            self.assertEqual(work["abstract"], "They float." if abstract else "")
        del self.services.known["10.1000/ice"]["abstract"]
        said = entry.format("2203.00099")
        told = wrong_with(self.works.known(identifiers(said), said), said)
        self.assertEqual(told, ["Its number arXiv:2203.00099 does not exist"])

    def test_numbers_of_pubmed_and_arxiv(self):
        work = self.resolved("Roe. PMID: 30000")
        self.assertIsNone(self.works.at_pmc(work, ""))
        self.assertEqual(
            (work["ids"]["doi"], work["title"], work["found"]),
            ("10.1000/reinstated", "A study that stands again", True),
        )
        nothing = self.resolved("Nobody. PMID: 99999")
        self.works.at_pmc(nothing, "")
        self.assertEqual((nothing["found"], nothing["why"]), (False, "no such number at PubMed"))
        paper, other, gone = (
            self.resolved(e)
            for e in (
                "Wadden D. Fact or Fiction: Verifying Scientific Claims. arXiv:2104.12345",
                "Someone. How to grow tomatoes on a balcony in winter. arXiv:2104.12345",
                "Someone. arXiv:2004.99999",
            )
        )
        for work, entry in (
            (paper, "Wadden D. Fact or Fiction: Verifying Scientific Claims. 2020"),
            (other, "Someone. How to grow tomatoes on a balcony in winter."),
            (gone, ""),
        ):
            self.works.at_arxiv(work, entry)
        self.assertEqual(
            (paper["title"], paper["other"], paper["abstract"][:12]),
            ("Fact or Fiction: Verifying Scientific Claims", False, "We introduce"),
        )
        self.assertEqual((other["other"], gone["found"], gone["why"]), (True, False, "no such number at arXiv"))

    def test_a_paper_that_europe_pmc_does_not_give(self):
        """PubMed Central itself has the same file; and that no text comes says nothing of the search of Europe PMC."""
        entry = "Peto R. Aspirin and stroke: a trial. J Neurol 2018. doi:10.1000/good"
        plain = self.works.at_pmc(self.resolved(entry), entry)
        self.services.failing = {"/europepmc/PMC": [500] * 99}
        self.services.hits.clear()
        work = self.resolved(entry)
        self.assertEqual((self.works.at_pmc(work, entry), work["unreached"]), (plain, ""))
        self.assertEqual(
            [path for path in self.services.paths() if path.startswith("/ncbi")],
            ["/ncbi/efetch.fcgi?db=pmc&id=111&tool=SaysWhere&email=tests%40example.org"],
        )
        self.services.failing["/ncbi/"] = [500] * 99
        work = self.resolved(entry)
        self.assertEqual(
            (self.works.at_pmc(work, entry), work["unreached"]), (None, "Europe PMC answered with an error (500)")
        )
        self.assertEqual(self.works.services.europepmc.trouble, "")

    def test_what_a_pdf_has_glued_to_a_reference(self):
        """The words of a table behind the place are no title, and speak against nothing."""
        work = self.resolved(
            "Virtanen, O., et al., Agronomy, 3, 44, 1999 Values measured by the pupils Values known from other "
            "studies depth 0.16 days"
        )
        self.assertEqual((work["ids"], work["by"], work["other"]), ({"doi": "10.1000/barley"}, "place", False))


if __name__ == "__main__":
    unittest.main()
