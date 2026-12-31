# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Several works that may be meant, and those that are told for this one by mistake."""

import unittest

from sayswhere.references.comparing.differences import differs
from tests.support.cases import WorksCase
from tests.support.stand_ins.records import record


class NearTests(WorksCase):
    def test_more_than_one_that_may_be_meant(self):
        """The two next ones are told as well, each once, though several services have it."""
        for n, title in enumerate(
            (
                "Glass boats on a frozen pond in winter",
                "Glass boats on a frozen lake in winter",
                "Glass boats on a frozen sea in winter",
                "Glass boats on a frozen bay in winter",
            )
        ):
            self.services.known[f"10.1000/{n}"] = {
                **record(title, "Lindqvist", 2021),
                "author": [{"family": "Lindqvist", "given": "Mira"}, {"family": "Brandt", "given": "Yuki"}],
            }
        work = self.resolved("Lindqvist M, Brandt Y. Glass boats on a frozen river in winter. J Ponds 2021;3:4-9.")
        self.assertEqual(
            (work["found"], len({one["title"] for one in [work["near"], *work["also"]]}), len(work["also"])),
            (False, 3, 2),
        )

    def test_two_papers_of_one_name(self):
        """In one volume, by the same author: the page tells which is meant."""
        for doi, title, page in (
            ("10.1000/second", "$L^2$-Approximation by paper boats", "184-209"),
            ("10.1000/first", "$L^\\infty  $-Approximation by paper boats", "161-183"),
        ):
            self.services.known[doi] = record(title, "Quist", 1969, "Journal of Ponds", "J Ponds", "6", page)
        for title, page, doi in (
            ("L\u221e approximation by paper boats", "161-183", "10.1000/first"),
            ("L2 approximation by paper boats", "184-209", "10.1000/second"),
        ):
            work = self.resolved(f"P. Quist, \u201c{title},\u201d J. Ponds, vol. 6, no. 2, pp. {page}, 1969.")
            self.assertEqual((work["ids"].get("doi"), differs(work["differs"])), (doi, False), title)

    def test_a_work_with_the_same_title(self):
        """A reference with a slip in its year is not found as it is written, nor is one that somebody else signs. The
        work that has its very title is told, with what is different, and is not taken for it; a title of a few words,
        which many have, is not enough."""
        for entry, unlike in (
            (
                "Virtanen O. Soil acidity and the growth of barley in northern Finland. Agronomy 1989;7:30-1.",
                {"met": 1, "of": 1, "year": 1999},
            ),
            (
                "Koskinen O. Soil acidity and the growth of barley in northern Finland. Agronomy 1999;3:44-50.",
                {"others": ["Koskinen O"], "met": 0, "of": 1},
            ),
            (
                "Koskinen O. Soil acidity and the growth of barley in northern Finland. Agronomy 1989;7:30-1.",
                {"others": ["Koskinen O"], "met": 0, "of": 1, "year": 1999},
            ),
        ):
            work = self.resolved(entry)
            self.assertEqual(
                (work["found"], work["why"], work["ids"], work["near"]),
                (
                    False,
                    "not at Crossref, arXiv, Europe PMC or Open Library",
                    {},
                    {
                        "at": "Crossref",
                        "title": "Soil acidity and the growth of barley in northern Finland",
                        "people": ["Virtanen,"],
                        "more": 0,
                        "year": 1999,
                        "kind": "",
                        "take": "10.1000/barley",
                        "differs": unlike,
                    },
                ),
                entry,
            )
        # and one by the same author with a title like it
        near = self.resolved(
            "Virtanen O. Soil acidity and the growth of oats in southern Finland. Agronomy 1999;3:51-60."
        )["near"]
        self.assertEqual(
            (near["take"], near["differs"]["title"]), ("10.1000/barley", [["barley", "oats"], ["northern", "southern"]])
        )
        for entry in (
            "Koskinen O. Soil acidity and the growth of oats in southern Finland. Agronomy 1989;7:30-1.",
            "Ghost D. Aspirin and stroke: a trial. Radiology 2023;301:12-19.",
        ):
            self.assertNotIn("near", self.resolved(entry), entry)
        self.services.known["10.1000/survey"] = {
            **record("A survey of ponds", "", 2024),
            "author": [{"family": "Lindqvist"}, {"family": "Brandt"}],
        }
        # unless two of its people are the same
        self.assertEqual(
            self.resolved("Lindqvist M, Brandt Y. A survey of ponds. J Ponds 2021;3:4-9.")["near"]["differs"]["year"],
            2024,
        )
        self.assertNotIn("near", self.resolved("Lindqvist M, Zhou W. A survey of ponds. J Ponds 2021;3:4-9."))
        self.assertNotIn(
            "near",
            self.resolved(
                "Virtanen O. Soil acidity and the growth of barley in northern Finland. Agronomy 1999;3:44-50."
            ),
        )

    def test_what_is_only_about_a_work(self):
        """A correction, a comment, an answer to the reviewers, a figure: each has the title of the paper, and often its
        people."""
        title = "Glass boats that cross a frozen pond with nobody aboard"
        entry = f"Lindqvist M, Brandt Y. {title}. J Ponds 2021;5:1-9."
        for doi, said, more in (
            ("10.1000/a", f"Correction to: {title}", {}),
            ("10.1000/b", title, {"type": "component"}),
            ("10.1000/c", f"Author response for \u201c{title}\u201d", {"type": "peer-review"}),
            ("10.1000/d", f"Comment on \u201c{title}\u201d", {}),
        ):
            self.services.known[doi] = record(said, "Lindqvist", 2021, **more)
            self.assertFalse(self.resolved(entry)["found"], said)
        self.assertEqual(
            self.resolved(entry.replace(title, f"Comment on \u201c{title}\u201d"))["ids"], {"doi": "10.1000/d"}
        )
        self.services.known["10.1000/z"] = record(f"Invited Paper: {title}", "Lindqvist", 2021)
        self.assertEqual(self.resolved(entry)["ids"], {"doi": "10.1000/z"})

    def test_what_does_not_speak_against_a_work(self):
        """A DOI whose work has the journal, the volume and the page of the reference is that work, though a name is
        spelled otherwise, a group signs it, or its title is translated; a title of its own that the reference gives
        does speak."""
        self.services.known["10.1000/boson"] = record(
            "Observation of a new particle in the search for the Standard Model Higgs boson with a detector",
            "Aad",
            2012,
            "Physics Letters B",
            "Phys Lett B",
            "716",
            "1-29",
        )
        self.services.known["10.1000/star"] = record(
            "Elemental abundances in the halo of a galaxy", "Wojno", 2020, "The Astronomical Journal", "AJ", "159", "46"
        )
        for entry in (
            "ATLAS Collaboration, Phys. Lett. B 716 (2012) 1, doi:10.1000/boson",
            "ATLAS and CMS Collaborations, arXiv, Phys. Lett. (2013), doi:10.1000/boson",
            "Aadh G, Schmidt K, Vogel H, Weber M. Phys. Lett. B 716, 1 (2012), doi:10.1000/boson",
            "O. Virtanen, Mueller K. [On the sour soils of Finland and what grows on them in summer]. Agronomy "
            "1999;3:44-50.",
            "J. Woyno et al., AJ 159, 46 (2020). doi:10.1000/star",
        ):
            work = self.resolved(entry)
            self.assertEqual((work["found"], bool(work.get("other"))), (True, False), entry)
        self.assertEqual(self.resolved("J. Wojno, AJ 159, 46 (2020).")["ids"].get("doi"), "10.1000/star")
        for entry in (
            "Nobody C. Exercise halves recurrent stroke: a cohort study. Phys Lett B 2012;716:1-29. doi:10.1000/boson",
            "SPRINT Research Group. Exercise halves recurrent stroke in adults: a randomised trial. Stroke "
            "2022;1:7. doi:10.1000/boson",
            "Garcia Lopez A, Schmidt K. Phys. Rev. 5, 77 (1960). doi:10.1000/boson",
        ):
            self.assertTrue(self.resolved(entry).get("other"), entry)


if __name__ == "__main__":
    unittest.main()
