# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 SergeyChere
"""A work whose title stands otherwise in the reference."""

import unittest
from urllib.parse import unquote_plus

from sayswhere.references.comparing.differences import differs
from sayswhere.references.reading.numbers import identifiers
from sayswhere.references.telling.doubts import slips
from tests.support.cases import WorksCase
from tests.support.stand_ins.records import record


class TitleTests(WorksCase):
    def test_a_paper_that_was_renamed(self):
        """Its title has hardly a word of the old one in its place, so no phrase finds it: the people who signed it do,
        two of them at least, or the only one with both his names. Nobody is asked for whom a reference does not name.
        """
        old = (
            "Mira Lindqvist, Yuki Brandt, and Otto Fernsby. Boats of paper that swim over the lake by themselves. In "
            "ICLR, 2023."
        )
        work = self.resolved(old)
        self.assertEqual(
            (work["found"], work["near"]["take"], work["near"]["at"], work["near"]["differs"]["met"]),
            (False, "arXiv:2201.00077", "arXiv", 3),
        )
        self.assertTrue(any('(au:"lindqvist" AND au:"brandt")' in unquote_plus(path) for path in self.services.paths()))
        before = len(self.services.hits)
        self.assertNotIn(
            "near",
            self.resolved(
                old.replace("Mira Lindqvist, Yuki Brandt, and Otto Fernsby", "Mira Zhou, Yuki Berg, and Otto Xu")
            ),
        )
        self.assertNotIn(
            "near", self.resolved("Ponds Consortium. Boats of paper that swim over the lake by themselves. 2023.")
        )
        self.assertEqual(sum("au%3A" in path for path in self.services.paths()[before:]), 1)

    def test_mistakes_in_a_title_and_in_names(self):
        """The paper is known by its letters, though hardly a word is as it should be, and is offered; it is not taken
        before the person says so. Words that a PDF has torn are no mistakes. If the five likest works of all years are
        others, it is among the fifty of its own."""
        self.services.known["10.1000/right"] = {
            **record(
                "Paper boats and the ice that they cross in the night",
                "",
                2021,
                "Journal of Ponds",
                "J Ponds",
                "3",
                "4-9",
            ),
            "author": [{"family": "Lindqvist", "given": "Mira"}, {"family": "Brandt", "given": "Yuki"}],
        }
        for more in (
            {},
            {
                f"10.1000/{n}": record(f"Of those that cross the pond, and the boats in it, part {n}", "Fox", 2001 + n)
                for n in range(9)
            },
        ):
            self.services.known.update(more)
            work = self.resolved(
                "Lindqist M, Brant Y. Papr boats and the ise that thye corss in the nihgt. J Ponds 2021;3:4-9."
            )
            near = work["near"]
            self.assertEqual(
                (work["found"], near["take"], near["misspelt"], near["differs"]),
                (
                    False,
                    "10.1000/right",
                    True,
                    {
                        "title": [
                            [
                                "Paper boats and the ice that they cross in the night",
                                "Papr boats and the ise that thye corss in the nihgt",
                            ]
                        ],
                        "spelt": ["Lindqist M", "Brant Y"],
                        "written": ["Lindqvist, Mira", "Brandt, Yuki"],
                        "met": 2,
                        "of": 2,
                    },
                ),
            )
            torn = self.resolved(
                "Lindqvist M, Brandt Y. Pa per bo ats and th e ice that they cr oss in the ni ght. J Ponds 2021;3:4-9."
            )
            self.assertEqual((torn["ids"], differs(torn["differs"])), ({"doi": "10.1000/right"}, False))
            # and other people
            self.assertEqual(
                self.resolved(
                    "Zhou W, Berg H. Papr boats and the ise that thye corss in the nihgt. J Ponds 2021;3:4-9."
                )["near"]["differs"]["met"],
                0,
            )
            # another paper of theirs
            self.assertFalse(
                self.resolved(
                    "Lindqvist M, Brandt Y. Glass boats and the wind that they meet in the night. J Ponds 2021;3:4-9."
                )
                .get("near", {})
                .get("misspelt")
            )
        # a few words, and one person, who has signed it alone
        self.services.known["10.1000/short"] = record(
            "The sleep of glass frogs", "Ostrom", 1971, "Frogs", "Frogs", "65", "682-93"
        )
        self.assertEqual(
            self.resolved("Ostrm R. The slep of galss frgos. Frogs 1971;65:682-93.")["near"]["take"], "10.1000/short"
        )
        self.assertNotIn("near", self.resolved("Berg A. The slep of galss frgos. Frogs 1971;65:682-93."))

    def test_a_paper_that_is_there_by_chance(self):
        """Among fifty papers one by another Lindqvist, all the words of whose title stand somewhere in the reference,
        is not the one."""
        self.services.known.update(
            {
                f"10.1000/{n}": record(
                    f"What steering the paper boat fleet through its whole life is worth for a workshop {n}",
                    "Fox",
                    2001,
                )
                for n in range(9)
            }
        )
        self.services.known["10.1000/chance"] = record("The paper boat management platform", "Lindqvist", 2021)
        entry = (
            "Mira Lindqvist and Yuki Brandt. Boatflow: A platform for steering the paper boat fleet through its "
            "whole life. In Proceedings of the Workshop on Boat Management, 2021."
        )
        self.assertEqual(
            (self.resolved(entry)["found"], sum("filter=" in path for path in self.services.paths()) > 0), (False, True)
        )

    def test_mistakes_in_what_crossref_does_not_have(self):
        """At arXiv any words of the title will do, and at Open Library the title without its author."""
        near = self.resolved(
            "Mria Lindqvst, Yuki Brnadt, Oto Fernsby, Pilar Quist, and Ravi Ostrm. Papr boats that corss a lake "
            "by thmselves. In ICLR, 2022."
        )["near"]
        self.assertEqual((near["take"], near["misspelt"], near["differs"]["met"]), ("arXiv:2201.00077", True, 5))
        self.services.hits.clear()
        self.assertFalse(self.resolved("O. Virtanen, Lancet 3, 44-50 (1999).")["found"])
        # what gives no title is not looked for by its title
        self.assertEqual(
            {path.split("?")[0] for path in self.services.paths()},
            {"/crossref/works", "/crossref/journals", "/europepmc/search"},
        )
        # but its journal is asked for
        self.assertEqual(self.services.asked()[-2:], ["journals Lancet", 'search JOURNAL:"Lancet" AND PUB_YEAR:1999'])
        near = self.resolved("Fernzby H. The gardener's almanac of moss. Oslo: Moss; 1961.")
        self.assertEqual((near["found"], near["link"]), (True, "https://openlibrary.org/works/OL5W"))
        self.assertFalse(self.resolved("Quist P. The gardener's almanac of moss. Oslo: Moss; 1961.")["found"])

    def test_a_title_in_other_words(self):
        """No word of it is right, but the people and the year are: what they have published then is offered, the
        likeliest first, and called what it is. Of one person, or of a few with their initials, other works say little,
        unless the journal is the same."""

        def people(*names):
            return [{"family": one.split()[-1], "given": one.split()[0]} for one in names]

        two, five = (
            people("Mira Lindqvist", "Yuki Brandt"),
            people("Mira Lindqvist", "Yuki Brandt", "Otto Fernsby", "Pilar Quist", "Ravi Ostrom"),
        )
        for number, title, year, by, journal in (
            ("boats", "Glass boats on a frozen pond in winter", 2021, two, "Boats"),
            ("later", "Paper kites", 2022, two, "Kites"),
            ("many", "Reeds and their names", 2015, five, "Reeds"),
            ("alone", "Glass boats and how to steer them", 2011, people("Ravi Ostrom"), "The Journal of Ponds"),
        ):
            self.services.known[f"10.1000/{number}"] = {**record(title, "", year, journal, journal), "author": by}
        entry = "{}. How ships of ice cross the water when it is cold. {} {};3:4-9.".format
        for by, journal, year, offered in (
            ("Mira Lindqvist and Yuki Brandt", "Boats", 2021, ["10.1000/boats"]),
            ("Mira Lindqvist and Yuki Brandt", "Frogs", 2021, ["10.1000/boats", "10.1000/later"]),
            ("Mira Lindqvist and Yuki Brandt", "Frogs", 2019, []),
            ("Mira Lindqvist and Wei Zhou", "Boats", 2021, []),
            ("Mira Lindqvist, Yuki Brandt, Otto Fernsby, et al", "Frogs", 2015, ["10.1000/many"]),
            ("Lindqvist M, Brandt Y", "Frogs", 2015, []),
            ("Ravi Ostrom", "Journal of Ponds", 2011, ["10.1000/alone"]),
            ("Ravi Ostrom", "Frogs", 2011, []),
            ("Rolf Ostrom", "Journal of Ponds", 2011, []),
        ):
            work = self.resolved(entry(by, journal, year))
            self.assertEqual(
                (work["found"], [one["take"] for one in (*filter(None, [work.get("near")]), *work.get("also", ()))]),
                (False, offered),
                (by, journal, year),
            )
            self.assertTrue(all(one["signed"] for one in (*filter(None, [work.get("near")]), *work.get("also", ()))))

    def test_letters_that_were_spoilt(self):
        """A program that takes UTF-8 for the letters of Windows makes "MÃ¼ller" of a name, and nobody has written the
        paper."""
        self.services.known["10.1000/ice"] = {
            **record("Kernels of the ice of ponds", "", 2003),
            "author": [{"family": "Müller", "given": "Otto"}, {"family": "Šimeček", "given": "Ivan"}],
        }
        for named in ("O. MÃ\u00bcller and I. Å\u00a0imeÄ\u008dek", "O. Müller and I. Šimeček"):
            entry = f"{named}. Kernels of the ice of ponds. J Neurol 2003;5:1-9. doi:10.1000/ice"
            self.assertFalse(differs(self.works.known(identifiers(entry), entry)["differs"]), named)

    def test_a_fraction_in_a_title(self):
        """What stands behind the stroke of "spin 1/2" is no author, neither in the record, which has spaces around it,
        nor in the reference."""
        self.services.known["10.1000/spin"] = {
            **record(
                "Boats that cross a pond of spin <math> 1 / 2 </math> particles",
                "",
                2003,
                "Pond Rev. Lett.",
                "PRL",
                "90",
                "037902",
            ),
            "author": [{"family": "Quist", "given": "P."}, {"family": "Ostrom", "given": "R."}],
        }
        for title in ("Boats that cross a pond of spin 1/2 particles", "Boats that cross a pond of spin-1/2 particles"):
            work = self.resolved(
                f"P. Quist and R. Ostrom. {title}. Pond Rev. Lett., 90(3):037902, 2003. doi: 10.1000/spin."
            )
            self.assertEqual(
                (work["title"], work["differs"]),
                ("Boats that cross a pond of spin 1 / 2 particles", {"met": 2, "of": 2}),
                title,
            )

    def test_a_title_of_two_words_among_others(self):
        """It is one behind a comma without a space, and between a colon and a dash, if the people and the year are
        right."""
        people = [{"family": "Quist", "given": "Pilar"}, {"family": "Ostrom", "given": "Ravi"}]
        self.services.known["10.1000/swell"] = {
            **record("Thermal swelling", "", 1975, "", "", "", ""),
            "type": "monograph",
            "author": people,
        }
        for entry in (
            "Quist, P. & Ostrom, R. Properties of Matter Vol. 12: Thermal Swelling\u2014Boats of Metal (Plenum, 1975).",
            "P. Quist and R. Ostrom,Thermal swelling: in ponds and in the space of ice. Oslo: Moss, 1975.",
        ):
            self.assertEqual(self.resolved(entry)["ids"], {"doi": "10.1000/swell"}, entry)
        self.assertEqual(
            self.resolved(
                "Berg, A. & Xu, O. Properties of Matter Vol. 12: Thermal Swelling\u2014Boats of Metal (Plenum, 1975)."
            )["ids"],
            {},
        )

    def test_a_title_that_is_nearly_the_same(self):
        """A paper of another year, by others, and with another title is not the one that is meant, though only two
        letters are otherwise."""
        self.services.known["10.1000/gtsne"] = record("Visualizing Ponds using GTSNE", "Berg", 2021)
        self.assertNotIn(
            "near",
            self.resolved(
                "Lindqvist M, Brandt Y. Visualizing ponds using t-SNE. Journal of Ponds, 9(Nov):2579-2605, 2008."
            ),
        )
        self.assertIn(
            "near", self.resolved("Berg A. Visualizing ponds using t-SNE. Journal of Ponds, 9(Nov):2579-2605, 2008.")
        )

    def test_a_short_title_that_was_changed(self):
        """All who are named have signed a preprint with a title of three words, of which the reference has two: it is
        told, and not taken."""
        self.services.known.clear()
        self.services.preprints.update(
            {"1406.00066": ("Generative floating networks", ["Mira Lindqvist", "Yuki Brandt", "Otto Fernsby"], 2014)},
        )
        work = self.resolved(
            "Mira Lindqvist, Yuki Brandt, and Otto Fernsby. Generative floating nets. In Advances in ponds, 2014."
        )
        self.assertEqual((work["found"], work["near"]["title"]), (False, "Generative floating networks"))
        self.assertIsNone(
            self.resolved(
                "Mira Lindqvist, Yuki Brandt, and Pilar Quist. Generative floating nets. In Advances in ponds, 2014."
            ).get("near")
        )

    def test_a_greek_letter_or_its_name(self):
        self.services.known["10.1000/beta"] = record("Interferon-gamma and beta cells in mice", "Lindqvist", 2021)
        self.services.known["10.1000/kappa"] = record("Interleukin-κ and δ cells in birds", "Lindqvist", 2021)
        for said, doi in (
            ("Interferon-γ and β cells in mice", "10.1000/beta"),
            ("Interleukin-kappa and delta cells in birds", "10.1000/kappa"),
        ):
            work = self.resolved(f"Lindqvist M. {said}. J Ponds 2021;5:1-9.")
            self.assertEqual((work["ids"].get("doi"), differs(work["differs"])), (doi, False), said)

    def test_half_a_title_that_nobody_has_signed(self):
        """Many works may be called "Glass boats on a pond", and no author tells that this is the one: it is only where the
        whole title is there, or where it was printed in that very place."""
        record_of_nobody = {**record("Glass boats on a pond", "", 2016), "author": [], "volume": "7", "page": "41-49"}
        self.services.known["10.1000/part"] = record_of_nobody
        half = "Lindqvist M. Glass boats on a pond: what the ducks have seen in winter. Journal of Lakes, 2016."
        for entry, found in (
            (half, False),
            ("Lindqvist M. Glass boats on a pond. Journal of Lakes, 2016.", True),
            (half.replace("Journal of Lakes, 2016.", "J Neurol 2016;7:41-9."), True),
        ):
            work = self.resolved(entry)
            self.assertEqual((work["found"], work["ids"].get("doi")), (found, "10.1000/part" if found else None), entry)

    def test_a_title_of_two_words(self):
        """It is told from words of another title by its form, behind a comma as well."""
        self.services.known["10.1000/algebra"] = {
            **record("Pond Algebra", "", 2005),
            "author": [{"family": "Lindqvist", "given": "Mira"}, {"family": "Brandt", "given": "Yuki"}],
        }
        for entry in (
            "M. Lindqvist and Y. Brandt, Pond Algebra. Exercises, Oslo Press, Oslo, 2005.",
            "Lindqvist M, Brandt Y. Pond algebra. Oslo Press; 2005.",
        ):
            work = self.resolved(entry)
            self.assertEqual((work["ids"].get("doi"), differs(work["differs"])), ("10.1000/algebra", False), entry)
        self.assertFalse(
            self.resolved("M. Lindqvist and Y. Brandt, Notes on pond algebra and its uses. Oslo Press, Oslo, 2005.")[
                "found"
            ]
        )

    def test_words_that_stand_somewhere(self):
        """Those of a short title may all be there, some in the title and one in the journal, and its author may have a
        name that many have. Words that were only put in another order are the title."""
        self.services.known["10.1000/talk"] = record("The talk of the ducks", "Holm", 2017)
        for said, found in (
            ("What the ducks of a pond do at night: a study. Journal of Small Talk", False),
            ("The ducks: their talk. Journal of Ponds", True),
        ):
            work = self.resolved(f"Holm A, Roe B. {said} 2017;5:77-90.")
            self.assertEqual(work["ids"].get("doi"), "10.1000/talk" if found else None, said)

    def test_another_title_in_print(self):
        """arXiv has the paper under the title that the reference gives: that it has another one in the journal is a
        small thing. Before arXiv has answered it is not known."""
        self.services.known["10.1000/print"] = {
            **record(
                "Boats of paper and the study of thin ice",
                "Lindqvist",
                2009,
                "Journal of Ponds",
                "J Ponds",
                "80",
                "204-10",
            ),
            "author": [{"family": "Lindqvist", "given": "Mira"}, {"family": "Brandt", "given": "Yuki"}],
        }
        entry = (
            "Lindqvist M, Brandt Y. Boats of paper: constructions, sails and many other applications. J Ponds "
            "2009;80:204-10."
        )
        work = self.resolved(entry)
        self.assertEqual((work["other"], work.get("missed")), ("title", None))
        self.services.preprints.update(
            {
                "0806.00161": (
                    "Boats of paper: constructions, sails and many other applications",
                    ["Mira Lindqvist", "Yuki Brandt"],
                    2008,
                )
            },
        )
        work = self.resolved(entry)
        self.assertEqual(
            (work["other"], work["ids"], work["differs"]),
            (False, {"doi": "10.1000/print"}, {"printed": "Boats of paper and the study of thin ice"}),
        )
        self.assertEqual(
            slips({"found": True, **work}, entry),
            [
                "it was printed with another title than that of arXiv, which the reference gives: "
                "\u201cBoats of paper and the study of thin ice\u201d"
            ],
        )
        self.services.failing.update({"/arxiv": [503] * 9, "/datacite": [503] * 9})
        self.assertEqual(self.resolved(entry)["missed"], ["arXiv"])

    def test_a_title_alone(self):
        self.assertEqual(self.resolved("Aspirin and stroke: a trial", titled=True)["ids"].get("doi"), "10.1000/good")
        self.assertFalse(
            self.resolved("Aspirin and stroke: a trial of horses in Finland, repeated", titled=True)["found"]
        )


if __name__ == "__main__":
    unittest.main()
