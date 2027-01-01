# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 SergeyChere
"""What the journal of a paper has that nobody has: its other papers, and what stands in the place."""

import re
import unittest

from tests.support.cases import WorksCase
from tests.support.stand_ins.records import record


class JournalTests(WorksCase):
    def test_the_other_papers_of_its_journal(self):
        """That nobody has a paper tells something if a service has all the others of its journal and year, however old
        it is, and nothing if it has few of them. Crossref tells how many it has of each year, and Europe PMC, which
        knows the short names of journals, how many it finds."""
        entry = "Lindqvist M, Brandt Y. The sleep of glass frogs beside a road. {} {};3:4-9."
        self.services.printed = {"J Ponds 1998": 120, "J Ponds 1997": 19}
        for journal, year, told in (
            ("Journal of Ponds", 1998, ("Crossref", "The Journal of Ponds", 1998, 61, True)),
            ("J. Ponds", 1998, ("Europe PMC", "J. Ponds", 1998, 120, True)),
            ("Journal of Ponds and Lakes", 1998, ("Crossref", "Journal of Ponds & Lakes", 1998, 60, True)),
            # none of them, or a year that was registered in part
            ("Journal of Ponds", 1985, ("Crossref", "Journal of Ponds", 1985, 0, False)),
            ("Journal of Ponds", 2001, ("Crossref", "Journal of Ponds", 2001, 0, False)),
            ("J Ponds", 1997, None),
            ("Journal of Frogs", 1998, None),
        ):
            work = self.resolved(entry.format(journal, year))
            self.assertEqual(
                (work["found"], tuple(work.get("journal", {}).values()) or None), (False, told), (journal, year)
            )
        # it does not say that it is a paper: a journal is one
        plain = self.resolved(
            "Lindqvist, M., & Brandt, Y. (2002). The sleep of glass frogs beside a road. Journal of Ponds."
        )
        self.assertEqual(plain["journal"]["papers"], 88)
        self.services.hits.clear()
        # that nobody has it says little, or another one has its title
        for other in (
            entry.format("Journal of Ponds", 1998) + " (in Finnish)",
            "Virtanen O. Soil acidity and the growth of barley in northern Finland. Agronomy 1989;7:30-1.",
        ):
            self.assertNotIn("journal", self.resolved(other))
        self.assertFalse([path for path in self.services.paths() if path.startswith("/crossref/journals")])
        for silent in ("Crossref", "Europe PMC"):
            self.services.failing = {"/crossref/journals" if silent == "Crossref" else "/europepmc/search": [403] * 9}
            self.works.wake()
            work = self.resolved(entry.format("J Ponds", 1998))
            self.assertEqual((work["missed"], work.get("journal")), ([silent], None))

    def test_a_journal_that_prints_very_much(self):
        """Crossref counts each figure of some journals as a work, so it is asked how many papers there are; and of more
        than a thousand only those come that are most like the reference. A journal has two numbers, and its papers may
        know but the second."""
        frogs = {
            **record("On glass frogs that sleep beside the road", "Lindqvist", 2003, volume="17", page="61-70"),
            "DOI": "10.1000/frogs",
        }
        many = [
            {
                **record(f"Pond number {n}", "Berg", 2003, "The Journal of Ponds", "J Ponds", "17", f"{n}"),
                "DOI": f"10.1000/{n}",
            }
            for n in range(1200)
        ]
        entry = "Lindqvist M. {}. Journal of Ponds 2003;12:61-70.".format
        self.services.journals = [
            {
                "title": "The Journal of Ponds",
                "ISSN": ["1000-9999", "1000-0002"],
                "breakdowns": {"dois-by-issued-year": [[2003, 5000]]},
            }
        ]
        for papers, asked in (([*many[:30], frogs], ["0", "0", "1000"]), ([*many, frogs], ["0", "0", "100"])):
            self.services.issues = {
                "1000-0002 2003": [*papers, {**record("Figure 1", "Berg", 2003), "type": "component"}]
            }
            self.services.hits.clear()
            self.assertEqual(
                self.resolved(entry("On glass frogs that sleep beside the road"))["ids"], {"doi": "10.1000/frogs"}
            )
            self.assertEqual(
                [
                    re.search(r"rows=(\d+)", path)[1]
                    for path in self.services.paths()
                    if path.startswith("/crossref/journals/")
                ],
                asked,
            )
            journal = self.resolved(entry("Barley under the northern snow and its enemies"))["journal"]
            # a part of them does not say which volumes there are
            self.assertEqual((journal["papers"], "volumes" in journal), (len(papers), len(papers) < 1000))
        self.services.hits.clear()
        # no title: all that the journal has of the volume, for no search finds a page
        work = self.resolved("Quist, P., & Roe, A. 2003, Journal of Ponds, 17, 950")
        self.assertEqual(
            (
                work["there"]["title"],
                [
                    re.search(r"rows=(\d+)", path)[1]
                    for path in self.services.paths()
                    if path.startswith("/crossref/journals/")
                ],
            ),
            ("Pond number 950", ["0", "0", "1000"]),
        )

    def test_what_stands_in_its_place(self):
        """The papers of the journal and the year come in one answer: what is on the page that a reference gives, or
        that the journal had another volume then. And the paper may be among them, under a title that no search has
        found."""
        roads = {
            **record("Roads around a lake", "Quist", 1998, volume="12", page="40-55"),
            "author": [{"family": "Quist", "given": "Pilar"}, {"family": "Ostrom", "given": "Ravi"}],
        }
        self.services.issues = {
            "1000-0002 1998": [
                roads,
                record("Author index", "", 1998, volume="12", page="55"),
                record("Letters", "Berg", 1998, volume="13", page="44-9"),
                {**record("Volume 12", "", 1998, volume="12", page="1-400"), "type": "journal-issue"},
            ]
        }

        def told(numbers):
            return {
                key: said
                for key, said in self.resolved(
                    f"Lindqvist M, Brandt Y. The sleep of glass frogs beside a road. Journal of Ponds 1998;{numbers}."
                )["journal"].items()
                if key not in ("at", "name", "year", "papers", "all")
            }

        self.assertEqual(
            told("12(3):44-51"),
            {
                "volume": "12",
                "page": 44,
                "title": "Roads around a lake",
                "people": ["Quist, Pilar", "Ostrom, Ravi"],
                "more": 0,
            },
        )
        self.assertEqual(
            [told(numbers).get("title") for numbers in ("12:55-9", "13:48-9", "13:50-9", "12:60-9")],
            ["Author index", "Letters", None, None],
        )
        self.assertEqual(told("7(3):44-51"), {"volume": "7", "volumes": ["12", "13"]})
        self.services.printed, self.services.medline = (
            {"J Ponds 1998": 30},
            [
                {
                    "title": "Boats and their makers.",
                    "authorString": "Fernsby O, Xu L.",
                    "pubYear": "1998",
                    "journalVolume": "12",
                    "pageInfo": "40-8",
                    "pmid": "12000002",
                }
            ],
        )
        work = self.resolved("Lindqvist M, Brandt Y. The sleep of glass frogs beside a road. J Ponds 1998;12(3):44-51.")
        self.assertEqual(
            [work["journal"][key] for key in ("at", "title", "people")],
            ["Europe PMC", "Boats and their makers", ["Fernsby, O", "Xu, L"]],
        )
        self.services.issues["1000-0002 1998"].append(
            {
                **record("On glass frogs that sleep beside the road", "Lindqvist", 1998, volume="12", page="61-70"),
                "DOI": "10.1000/frogs",
                "author": [{"family": "Lindqvist", "given": "Mira"}, {"family": "Brandt", "given": "Yuki"}],
            }
        )
        self.services.known["10.1000/frogs"] = self.services.issues["1000-0002 1998"][-1]
        work = self.resolved(
            "Lindqvist M, Brandt Y. Glass frogs that sleep beside the road. Journal of Ponds 1998;12:61-70."
        )
        self.assertEqual((work["found"], work["ids"], work.get("journal")), (True, {"doi": "10.1000/frogs"}, None))

    def test_what_stands_in_the_place_of_a_reference_without_a_title(self):
        """No search finds it by the names and the numbers, but its journal knows what it has printed there."""
        self.services.issues = {
            "1000-0002 1998": [
                record("Roads around a lake", "Quist", 1998, "The Journal of Ponds", "J Ponds", "12", "40-55")
            ]
        }
        for entry, told in (
            ("Lindqvist, M., Brandt, Y., et al. 1998, Journal of Ponds, 12, 40", "Roads around a lake"),
            ("M. Lindqvist and Y. Brandt, Journal of Ponds 12, 40 (1998).", "Roads around a lake"),
            ("Lindqvist, M., & Brandt, Y. 1998, Journal of Ponds, 12, 41", None),
            ("Lindqvist, M., & Brandt, Y. 1998, Journal of Ponds, 13, 40", None),
            ("Quist, P., & Brandt, Y. 1998, Journal of Ponds, 12, 40", None),
        ):
            work = self.resolved(entry)
            self.assertEqual((work.get("there") or {}).get("title"), told, entry)
            self.assertEqual(work.get("by"), "place" if entry.startswith("Quist") else None, entry)
        self.services.failing["/crossref/journals"] = [503] * 9
        self.assertEqual(
            self.resolved("Lindqvist, M., & Brandt, Y. 1998, Journal of Ponds, 12, 40")["missed"], ["Crossref"]
        )

    def test_a_journal_that_nobody_has_heard_of(self):
        """It is told by its full name alone: a short one may be that of a journal which the services know by its long
        one."""
        for journal, unheard in (
            ("Oslo Factory Review", "Oslo Factory Review"),
            ("Oslo Fact. Rev.", None),
            ("J Oslo Fact", None),
            ("Journal of Ponds", None),
        ):
            self.assertEqual(
                self.resolved(
                    f"Lindqvist M, Brandt Y. The sleep of glass frogs beside a road. {journal} 2021;12(3):44-51."
                ).get("unheard"),
                unheard,
                journal,
            )

    def test_who_else_cites_what_nobody_has(self):
        """The papers in whose lists Europe PMC finds the title: how many, and the oldest. If it can be read, its list
        tells who signs the work there. A title of a few words is a part of many, and of what is found nobody else is
        asked."""
        said, title = (
            "Mira Lindqvist and Yuki Brandt. The boats that nobody has written of. In Ponds of the North, 2019.",
            "The boats that nobody has written of",
        )
        listed_ = "<article><body><p>Boats [1].</p></body><back><ref-list>{}</ref-list></back></article>".format
        marked = (
            "<ref><element-citation><person-group person-group-type='author'><name><surname>{}</surname><given-names>"
            "M.</given-names></name><name><surname>{}</surname><given-names>Y.</given-names></name></person-group><ar"
            "ticle-title>The boats that nobody has written "
            "of</article-title><year>2019</year></element-citation></ref>"
        ).format
        oldest = {
            "title": "A history of ponds.",
            "authorString": "Fox C, Hill G.",
            "pubYear": "2020",
            "firstPublicationDate": "2020-05-01",
            "doi": "10.1000/ponds",
        }
        self.services.known["10.1000/ponds"] = record("A history of ponds", "Fox", 2020)
        number = f"PMC{list(self.services.known).index('10.1000/ponds') + 1}11"
        self.assertNotIn("cited", self.resolved(said))
        self.services.citing[title] = [
            oldest,
            {**oldest, "title": "Another one.", "firstPublicationDate": "2024-01-01"},
        ]
        cited = self.resolved(said)["cited"]
        self.assertEqual(
            (cited["papers"], cited["since"], cited["title"], cited["people"], cited["link"], "said" in cited),
            (2, "2020-05-01", "A history of ponds", ["Fox, C", "Hill, G"], "https://doi.org/10.1000/ponds", False),
        )
        self.services.citing[title] = [{**oldest, "pmcid": number}]
        for entry, signed, told in (
            (marked("Lindqvist", "Brandt"), None, "Lindqvist M, Brandt Y. The boats that nobody has written of. 2019."),
            (
                marked("Zhou", "Berg"),
                ["Zhou, M.", "Berg, Y."],
                "Zhou M, Berg Y. The boats that nobody has written of. 2019.",
            ),
            (
                f"<ref><mixed-citation>Lindqvist, M. et al. {title}. Ponds of the North (2019).</mixed-citation></ref>",
                None,
                f"Lindqvist, M. et al. {title}. Ponds of the North (2019).",
            ),
            (  # "et al." is an element of its own, which has no words
                marked("Zhou", "Berg").replace("</person-group>", "<etal/></person-group>"),
                None,
                "Zhou M, Berg Y. The boats that nobody has written of. 2019.",
            ),
        ):
            self.services.full["10.1000/ponds"] = listed_(entry)
            cited = self.resolved(said)["cited"]
            self.assertEqual((cited["said"], cited.get("signed")), (told, signed), entry)
        self.services.citing["Boats of ice"] = [oldest]
        self.assertNotIn(
            "cited", self.resolved("Mira Lindqvist and Yuki Brandt. Boats of ice. In Ponds of the North, 2019.")
        )
        self.assertNotIn(
            "cited",
            self.resolved(
                "Mira Lindqvist, Yuki Brandt, Otto Fernsby, Pilar Quist, and Ravi Ostrom. Paper boats that cross "
                "a lake by themselves. In ICLR, 2023."
            ),
        )


if __name__ == "__main__":
    unittest.main()
