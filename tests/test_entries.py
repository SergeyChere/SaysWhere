# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The parts of a reference in the many ways that people write them: its people, its title, and what kind of a work it is."""

import time
import unittest

from sayswhere.references.reading.authors import authors_of, families, signer
from sayswhere.references.reading.kinds import abroad, is_bare, is_paper, never_listed, unfinished
from sayswhere.references.reading.people import people_in
from sayswhere.references.reading.places import in_full, journal_in, place_alone, place_in
from sayswhere.references.reading.titles import title_at, title_in


class EntriesTests(unittest.TestCase):
    def test_the_title_of_a_reference(self):
        for entry, title in (
            (
                "Lindqvist M, Brandt YT. Paper boats that cross a lake. J Ponds 2021;3:40-55.",
                "Paper boats that cross a lake",
            ),
            ("Lindqvist, M., & Brandt, Y. T. (2021). Paper boats. Journal of Ponds, 3, 40-55.", "Paper boats"),
            (
                "Mira Lindqvist, Yuki Brandt, and Otto Xu. Pond: Paper boats that cross a lake. In Proceedings "
                "of the 5th Conference on Ponds, pp. 1-9, 2021.",
                "Pond Paper boats that cross a lake",
            ),
            ("Mira Lindqvist et al. The rise of boats. arXiv preprint arXiv:2201.00077, 2022.", "The rise of boats"),
            (
                "Lindqvist, M., Brandt, Y.: Paper Boats of the North. In: ICB, pp. 1-9 (2021)",
                "Paper Boats of the North",
            ),
            (
                "M. Lindqvist and Y. Brandt. Can a boat be made of paper? Ponds, 5:1-9, 2010.",
                "Can a boat be made of paper",
            ),
            (
                "Lindqvist M. Paper or Glass? Boats and What They Are Made Of. J Ponds 2021;3:4.",
                "Paper or Glass Boats and What They Are Made Of",
            ),
            ("Lindqvist M, \u201cThe Art of Paper Boats,\u201d in Ponds, vol. 5, 2010.", "The Art of Paper Boats"),
            ("Lindqvist, Mira, and Yuki Brandt. 2009. Boats and their makers. Oslo Press.", "Boats and their makers"),
            ("[12] Lindqvist M. Boats and ponds. Limnology 2001;5:1.", "Boats and ponds"),
            (
                "M. Lindqvist, Y. Brandt, Boats and their makers in the north, J. Ponds 5 (2010) 1-9.",
                "Boats and their makers in the north",
            ),
            ("Jennifer C. White and Bo Roe. Examining Boats of Paper. In Ponds, 2021.", "Examining Boats of Paper"),
            ("Ponds Team. Boats 2 technical report, June 2024.", "Boats 2 technical report"),
            (
                "Mira S. d\u2019Avila Quist and Y. Brandt. Boats and ponds of the north. Oslo Press, 2012.",
                "Boats and ponds of the north",
            ),
            ("Mira Lindqvist and Otto N Xu Jr. Crossing ponds by boat. 2021.", "Crossing ponds by boat"),
            (
                "Mira Lindqvist, J. Yuki Brandt, and Otto Xu. Boats on a pond in the night. In Ponds, 2021.",
                "Boats on a pond in the night",
            ),
            (
                "Mira F. Lin Xu Lindqvist and Otto Van Quist. Boats on a pond in the night. In Ponds, 2021.",
                "Boats on a pond in the night",
            ),
            (
                "Mira Lindqvist. Deep Ponds, Paper Boats and Glass Boats. In Ponds, 2021.",
                "Deep Ponds Paper Boats and Glass Boats",
            ),
            ("Иванов И. И. Лодки из бумаги // Пруды. 2017. \u2116 5. С. 1-9.", "Лодки из бумаги"),
            (
                'Lindqvist M, Brandt Y et al. Physical "I" of those who cross a pond by boat // Ponds. 2018. V. '
                '4. P. 1-9., Lindqvist M. Physical "I" of those',
                "Physical I of those who cross a pond by boat",
            ),
            ("M. Lindqvist, Ponds 3, 44-50 (1999).", ""),
            ("Lindqvist, J. Ponds 5, 77 (1960)", ""),
            ("Lindqvist M, Brandt Y. Pond Database Syst Rev 2008;MR000002.", ""),
            ("Lindqvist M. Pond Database Syst Rev. 2016;(4):CD001234.", ""),
        ):
            self.assertEqual(title_in(entry), title, entry)

    def test_a_title_in_the_ways_of_many_journals(self):
        """People with initials before or behind, and what stands between them and the title: a stop, a colon, a comma,
        a year or nothing."""
        for entry in (
            "Lindqvist M, Brandt YT: {}. Pond Res 2011, 12:111-122.",
            "Lindqvist MA: {}. Pond Res 2011, 12:111-122.",
            "Lindqvist, M., Brandt, Y.T., et al., {}, J. Pond Res., 1994, vol. 36, no. 12, pp. 11-15.",
            "Lindqvist M.-A., Brandt Y. T., {}. J. Ponds 146, 8 (2013).",
            "M. Lindqvist and Y. Brandt, {}, J. Pond. Mater., 230 (1996) 78-83.",
            "M. Lindqvist, Y. Brandt: {}, Ponds and Lakes, Vol. 32, No. 1, pp. 26-40, 1992.",
            "Lindqvist, M. & Brandt, Y. 2001 {}. J. Ponds 5, 1-9.",
            "Lindqvist, M.; Brandt, Y. T. {}. J. Ponds 2001, 5, 1-9.",
            "Lindqvist M.A. {} // Ponds of the north. 2007. V. 3. P. 122-126.",
            "Lindqvist M, Brandt Y . {}. J Ponds 1990;5:1-9.",
            "M. Lindqvist, Y. Brandt, {}, Proceedings of the 12th Conference on Ponds, Oslo, 2003, pp. 1-9.",
            "Lindqvist M, Brandt Y, eds. {}. Oslo: Moss; 1968.",
            "M. Lindqvist, Y. Brandt, {}, second ed., Moss, Oslo, 2009.",
            "Mira Lindqvist and Yuki Brandt. 2021. {}. ACM Trans. Ponds 40, 4, Article 12 (July 2021), 14 pages.",
            "Mira Lindqvist. 2004. {}. J. Ponds 12, 3 (2004), 123-130.",
            "Lindqvist, M., and Brandt, Y. (2000). {}, Oslo University Press.",
            "Panel on the Safety of Boats, Society of Ponds. {}. J Ponds 2002;3:4.",
        ):
            for title in ("Boats on a frozen pond", "Contrastive Boating", "Boats 2: Open Ponds"):
                self.assertEqual(title_in(entry.format(title)), title.replace(":", ""), entry)

    def test_a_title_behind_whole_names(self):
        """As mathematicians write: nothing but commas between the people, the title, and the journal, the series or the
        publisher."""
        for people in ("Ann B. Roe", "Ann Roe and Bo Lee", "Ann Roe, Bo J. Lee, and Cy Fox", "J.-P. Roe, Bo Lee"):
            for title, more in (
                ("The boats of paper that cross a lake", "J. Ponds 5 (2010), no. 1, 1\u20139. MR 1234567"),
                ("Paper boats, kites and other toys", "Toys in Our Time, vol. 12, Moss, Oslo, 1999"),
                ("On boats and kites, II", "to appear in Ponds, 2021"),
            ):
                entry = f"{people}, {title}, {more}"
                self.assertEqual(
                    (title_in(entry), entry[: title_at(entry)[0]]), (title.replace(",", ""), f"{people}, "), entry
                )
        for entry in ("Attention to boats is all you need, arXiv:2201.00077, 2022.", "Deep Boats, Moss Press, 2016."):
            self.assertEqual(title_at(entry)[0], 0, entry)

    def test_a_volume_of_a_series(self):
        """As BibTeX prints a book: that is no journal with its volume, and no part of the title; nor is a press behind
        a semicolon, as chemists put it."""
        for entry in (
            "Lindqvist, M. (2002). Real Boats and Ponds, vol. 74 of Oslo Studies in Advanced Ponds. Oslo "
            "University Press, Oslo.",
            "Mira Lindqvist. Real Boats and Ponds, volume 74 of Oslo Studies in Advanced Ponds. Oslo University "
            "Press, 2002.",
            "Lindqvist, M. and Brandt, Y., 1990, Real Boats and Ponds, Vol. 138 of Lecture Notes in Ponds, Moss, Oslo.",
            "Lindqvist, M. Real Boats and Ponds; Oslo University Press, 2001; Vol. 540.",
            "M. Lindqvist and Y. Brandt, Real Boats and Ponds (Oslo University Press, 2001).",
            "Lindqvist M, Brandt Y (2012) Real Boats and Ponds, 2nd Edition. Oslo: Oslo University Press.",
        ):
            self.assertEqual(title_in(entry), "Real Boats and Ponds", entry)

    def test_a_reference_without_a_title(self):
        for entry in (
            "M. Lindqvist and Y. Brandt: International Journal of Ponds, Vol. 53 (2009), pp. 131-143.",
            "Lindqvist, M.; Brandt, Y. Pond. Res. 2000, 112, 2654.",
            "M. Lindqvist et al., in: Proc. 19th Int. Conf. on Ponds, Oslo, 2010.",
            "Lindqvist L. F., Brandt M., Acta Pond.-Boat. Sin., 2010, 26(3), 535",
            "Lindqvist, M. & Brandt, Y. Nature 381, 686-689 (1996).",
            "Lindqvist, M. (1995) Ph.D. Thesis, University of Oslo.",
            "M. Lindqvist and Y. Brandt, Biology of ponds 15, 493 (2000).",
            "M. Lindqvist, ePonds 9, e56038 (2020).",
            "Lindqvist, M., Brandt, Y., et al. 2026, PONDS, 548, stag639",
            "Lindqvist T C et al. 2007 Pond. Boats 47 S128",
            "Lindqvist L, Brandt O, Quist G J et al. 2018 Pond Phys. Controlled Boats 60 074010",
            "M. Lindqvist and Y. Brandt, npj 2D Boats. Pond. 5, 1 (2021).",
            "M. Lindqvist and Y. Brandt, 2D Boats. 4, 025107 (2017).",
        ):
            self.assertEqual(title_in(entry), "", entry)
            self.assertFalse(is_paper(entry), entry)
        entry = "M. Lindqvist, A boat of thin paper on a long pond, npj Boats. Pond. 11 (2025) 80."
        self.assertEqual(
            (title_in(entry), journal_in(entry)), ("A boat of thin paper on a long pond", ("npj Boats. Pond", 2025))
        )

    def test_a_stop_and_a_word_in_the_wrong_place(self):
        """A stop before the "and" of the last of the people, and "(forthcoming)" where others have the year."""
        for entry, title, people in (
            (
                "M. Lindqvist, Y. Brandt, P. Quist. and O. Berg, Ponds. 12 (2020)",
                "",
                ["M. Lindqvist", "Y. Brandt", "P. Quist", "O. Berg"],
            ),
            (
                "Lindqvist, M. and Brandt, Y. (forthcoming). Paper boats for the reluctant sailor. Journal of "
                "Ponds, 0.",
                "Paper boats for the reluctant sailor",
                ["Lindqvist, M", "Brandt, Y"],
            ),
        ):
            at = title_at(entry)
            self.assertEqual(
                (
                    title_in(entry),
                    [one.said for one in people_in(entry[: at[0]] if at else entry.split(", Ponds")[0])[0]],
                ),
                (title, people),
                entry,
            )

    def test_a_reference_without_marks(self):
        """In the style of some physicists nothing stands between the people, the year, the title, the journal and its
        numbers but spaces."""
        for entry, title, place in (
            (
                "Lindqvist M A 1974 On Boats of Paper Commun. Pond Phys. 65 295-312",
                "On Boats of Paper",
                ("Commun. Pond Phys", "65", 295),
            ),
            (
                "Lindqvist M A and Brandt Y 1995 On boats of paper J. Pond. Phys. A: Boats and General 37 (9), 313",
                "On boats of paper",
                ("J. Pond. Phys. A: Boats and General", "37", 313),
            ),
            (
                "Lindqvist M and Brandt Y 1995 On boats of paper Phys. Pond Lett. 74 518-521",
                "On boats of paper",
                ("Phys. Pond Lett", "74", 518),
            ),
            (
                "Lindqvist M A 1974 On boats of paper,\u201d Analysis of Ponds and its Uses 8 254-255",
                "On boats of paper",
                ("Analysis of Ponds and its Uses", "8", 254),
            ),
            (
                "Lindqvist, H.; Brandt, P. A.; Zhu, H.; others Negative swelling of boats of paper. Pond Adv. "
                "2026, 12, 9.",
                "Negative swelling of boats of paper",
                ("Pond Adv", "12", 9),
            ),
            ("Lindqvist, E., Brandt, R., Quist, et al. 2019, A&A, 630, 132", "", ("A&A", "630", 132)),
        ):
            self.assertEqual(title_in(entry), title, entry)
            self.assertEqual((journal_in(entry)[0], *place_in(entry)) if title else place, place, entry)

    def test_a_title_with_a_quotation_in_it(self):
        """The marks around a word of the title do not close those around the title, whichever way they are turned."""
        title = "The meaning of likely depends on ponds but 70 is 70 Right What people say"
        for open_, close in (("\u201c", "\u201d"), ("\u201d", "\u201d"), ('"', '"')):
            said = f"The meaning of {open_}likely{close} depends on ponds, but {open_}70%{close} is 70%\u2014Right? What people say"
            for entry in (
                f"M. Lindqvist and Y. Brandt, \u201c{said},\u201d Journal of Ponds, vol. 20, no. 6, p. 20, 1999.",
                f'M. Lindqvist, "{said}", Journal of Ponds, vol. 20, 1999.',
            ):
                self.assertEqual((title_in(entry), journal_in(entry)[0]), (title, "Journal of Ponds"), entry)
        self.assertEqual(
            title_in(
                "M. Lindqvist, \u201cThe meaning of likely\u201d Journal of Ponds 20 (1999), \u201cspecial "
                "issue,\u201d 1-9."
            ),
            "The meaning of likely",
        )
        self.assertEqual(title_in("M. Lindqvist, \u201eWas heißt wohl?\u201c Ponds 20 (1999)."), "Was heißt wohl")

    def test_a_name_in_small_letters(self):
        """One of many in a list of people, and a particle that stands inside a name, as in Catalonia."""
        for entry, title in (
            (
                "Edward J Quist, yelena brandt, Phillip Roe, Zeyuan Allen-Xu, Yuanzhi Li, Shean Wang, Lu Wang, "
                "and Weizhu Fox. BoAT: Low-rank adaptation of large boats. In International Conference on Ponds, "
                "2022.",
                "BoAT Low rank adaptation of large boats",
            ),
            ("Quist i Lindqvist, M., Dai, S., Berg, F., et al. 2026, P&A, 715, A312", ""),
        ):
            self.assertEqual(title_in(entry), title, entry)

    def test_family_names_alone(self):
        """The last of them has no first name behind it, so the others have none."""
        for said, people in (
            ("Lindqvist, Brandt, Quist, Berg, and Fox", ["Lindqvist", "Brandt", "Quist", "Berg", "Fox"]),
            ("Lindqvist-Roe, Brandt, and Quist (2019)", ["Lindqvist-Roe", "Brandt", "Quist"]),
            ("Lindqvist, Mira, Brandt, Yuki, and Quist, Pilar", ["Lindqvist, Mira", "Brandt, Yuki", "Quist, Pilar"]),
            ("Lindqvist, Mira, and Yuki Brandt", ["Lindqvist, Mira", "Yuki Brandt"]),
        ):
            self.assertEqual([one.said for one in people_in(said)[0]], people, said)

    def test_what_is_no_title(self):
        """An archive with its number, however its name is written, and an office that signs with its name, the plural
        of "center" in it."""
        for entry, title in (
            ("Lindqvist, M., Brandt, Y., et al. 2013, ArXiv e-prints, arXiv:1303.00077", ""),
            ("Lindqvist, M. et al. 2013, arXiv e-print (arXiv:1303.00077)", ""),
            ("Lindqvist M. ArXiv: a new way to print. J Ponds 2001;5:1-9.", "ArXiv a new way to print"),
            (
                "Lindqvist, M., & Brandt, Y. 1985, in IAU Colloquium 82: Boats: Theory and Observation, ed. P. "
                "Quist, 215",
                "",
            ),
            ("Lindqvist, M. 1993 in the Ponds and Lakes III, Eds. P. Quist, Oslo Press, p. 4", ""),
            ("Lindqvist M. in situ boats of the ponds. J Ponds 2001;5:1-9.", "in situ boats of the ponds"),
            (
                "Centers for the Study and Care of Ponds (2020). Signs of ice. https://ponds.example/ice.html.",
                "Signs of ice",
            ),
            ("Center for Ponds (2020). Signs of ice. https://ponds.example/ice.html.", "Signs of ice"),
        ):
            self.assertEqual(title_in(entry), title, entry)

    def test_long_and_odd_texts_take_no_time(self):
        """Nor does a title in capitals with a comma in it, which could be cut into words in a million ways: SaysWhere
        stood still for good."""
        started = time.monotonic()
        self.assertEqual(
            title_in(
                "Lindqvist M. Boats of paper, THE ELECTROMAGNETOHYDRODYNAMICS OF PONDS in the north. J Ponds "
                "2001;5:1-9."
            ),
            "Boats of paper THE ELECTROMAGNETOHYDRODYNAMICS OF PONDS in the north",
        )
        for piece in (
            "a",
            "Smith J, ",
            "Deep Learning ",
            "A, ",
            "Smith, J., ",
            "Nature 5: abc",
            "J. ",
            "de la ",
            "(1990) ",
            "A.-",
            "Ann B. ",
            "in 5, ",
        ):
            title_in(piece * 1500)
        self.assertLess(time.monotonic() - started, 5)

    def test_who_signs_first(self):
        for entry, family in (
            ("Lindqvist M, Brandt Y. Paper boats. J Ponds 2021.", "Lindqvist"),
            ("M. J. Lindqvist and Y. Brandt. Paper boats of the north. Ponds, 2021.", "Lindqvist"),
            ("Mira J Lindqvist. Paper boats of the north. 2021.", "Lindqvist"),
            ("Lindqvist, Mira, and Yuki Brandt. 2009. Paper boats. Oslo Press.", "Lindqvist"),
            ("World Pond Organization. Paper boats of the north. 2021.", ""),
        ):
            self.assertEqual(signer(entry, title_in(entry)), family, entry)

    def test_initials_that_look_like_a_degree(self):
        """ "MD", "DR", "JR" and "II" behind a family name alone are initials, as medicine writes them. They were
        dropped, and two people became one, whom the work does not have."""
        for said, people in (
            ("Smith DR, Jones AB, Lee K.", ["Smith DR", "Jones AB", "Lee K"]),
            ("Jones AB, Smith JR.", ["Jones AB", "Smith JR"]),
            ("Ivanov II, Lee K, Petrov IV.", ["Ivanov II", "Lee K", "Petrov IV"]),
            ("Smith, MD, Jones, AB.", ["Smith, MD", "Jones, AB"]),
            ("Smith II, John A., Roe, B.", ["Smith II, John A", "Roe, B"]),
            ("Smith Jr., J. A., Roe, B.", ["Smith Jr, J. A", "Roe, B"]),
            ("John Smith, MD, PhD, and Ann Roe, MD.", ["John Smith", "Ann Roe"]),
            ("Ann Roe MD, Bo Lee PhD.", ["Ann Roe MD", "Bo Lee PhD"]),
        ):
            self.assertEqual([one.said for one in people_in(said)[0]], people, said)
        self.assertEqual([one.initials for one in people_in("Smith DR, Ivanov II, Lee K.")[0]], ["DR", "II", "K"])

    def test_many_initials(self):
        for said in ("Quist J.D.B.J., Roe A.", "J.D.B.J. Quist, A. Roe"):
            self.assertEqual(
                [(one.words, one.initials) for one in people_in(said)[0]], [(["Quist"], "JDBJ"), (["Roe"], "A")], said
            )

    def test_a_particle_of_two_words(self):
        """The first of them has a capital where the name begins a list: "Van den Quist, P." is no Mr. Van."""
        for said in ("Van den Quist, P. and Roe, A.", "P. van den Quist and A. Roe"):
            self.assertEqual([one.words for one in people_in(said)[0]], [["Quist"], ["Roe"]], said)

    def test_others_that_are_glued_to_a_name(self):
        """ "J. Quistet al.", where a file has no space before slanted letters; "Janet Al-Roe" has a name of her own."""
        people, more = people_in("M. Lindqvist, Y. Brandt, J. Quistet al., ")
        self.assertEqual(([one.said for one in people], more), (["M. Lindqvist", "Y. Brandt", "J. Quist"], True))
        self.assertEqual(
            [one.said for one in people_in("Janet Al-Roe and M. Brandt.")[0]], ["Janet Al-Roe", "M. Brandt"]
        )

    def test_the_people_before_a_title_in_quotation_marks(self):
        for entry in (
            "Lindqvist, Mira and Quist, Ian (1987). \u201cBoats of the north and their makers\u201d. In: Ponds "
            "and Lakes 5, pp. 1\u20139.",
            'Lindqvist, Mira and Quist, Ian, "Boats of the north and their makers," Ponds and Lakes 5, 1-9 (1987).',
        ):
            self.assertEqual(
                [one.said for one in authors_of(entry, *title_at(entry))[0]], ["Lindqvist, Mira", "Quist, Ian"], entry
            )

    def test_short_family_names_in_capitals(self):
        """ "XU, P. H." is Xu, though three capitals look like initials; "Smith, JR, Roe, A." is still Smith."""
        for said, people in (
            ("XU, P. H., FOX, J. T., LINDQVIST, M. and ROE, Z. ", ["XU, P. H", "FOX, J. T", "LINDQVIST, M", "ROE, Z"]),
            ("Smith, JR, Roe, A., Lee, AB, C. Fox", ["Smith, JR", "Roe, A", "Lee, AB", "C. Fox"]),
        ):
            self.assertEqual([one.said for one in people_in(said)[0]], people, said)

    def test_the_names_to_ask_for(self):
        for entry, names in (
            ("Lindqvist M, Brandt YT, Müller O, Xu L. Paper boats. J Ponds 2021.", ["lindqvist", "brandt", "muller"]),
            ("Mira Lindqvist. Paper boats of the north. 2021.", ["mira lindqvist"]),
            ("Lindqvist, M. (2021). Paper boats of the north. Ponds.", ["lindqvist"]),
            (
                "Ponds Team, Mira Lindqvist, and Yuki van der Brandt. Paper boats of the north. 2021.",
                ["lindqvist", "brandt"],
            ),
            ("World Pond Organization. Paper boats of the north. 2021.", []),
        ):
            self.assertEqual(families(entry, title_in(entry)), names, entry)

    def test_what_says_not_where_it_is(self):
        """People, a title and a year, and no more: no book, report or page of the web looks like that."""
        for entry in (
            "M. Lindqvist, Y. Brandt. Paper boats of the north. 2021.",
            'M. Lindqvist, et al., "Paper boats of the north," 2021.',
            "Mira Lindqvist and Yuki Brandt. Paper boats of the north, 2021b.",
        ):
            self.assertTrue(is_bare(entry), entry)
        for entry in (
            "M. Lindqvist, Y. Brandt. Paper boats of the north. Oslo Press, 2021.",
            "Mira Lindqvist. Paper boats of the north, June 2021.",
            "Paper boats of the north. 2021.",
            "Mira Lindqvist. Paper boats of the north. 2021.",
            "M. Lindqvist, Y. Brandt. Paper boats of the north. 13, 2021.",
            "M. Lindqvist, Y. Brandt. Paper boats of the north, Oslo Books. 2021.",
            "M. Lindqvist, Y. Brandt. Paper boats of the north. 2021. https://ponds.example/boats",
        ):
            self.assertFalse(is_bare(entry), entry)

    def test_what_is_a_paper(self):
        for entry in (
            "Roe A. Paper boats. J Ponds 2021;3:4-9.",
            "Ann Roe. Paper boats of the north. In ICLR, 2021.",
            "Ann Roe. Paper boats of the north. arXiv:2201.00077, 2022.",
            "Ann Roe. Paper boats of the north. Ann. Stat., 2021.",
            "Ann Roe. Paper boats of the north. Ponds, 14(7), 2024.",
            "Ann Roe. Paper boats of the north. In I C L R, 2024.",
        ):
            self.assertTrue(is_paper(entry), entry)
        for entry in (
            "Ann Roe. Paper boats of the north. Oslo University Press, 2021.",
            "Ann Roe. Paper boats of the north. PhD thesis, University of Oslo, 2021.",
            "Ponds. Boats. https://ponds.example/boats. Accessed: 2025-04-18.",
            "Ann Roe. Paper boats of the north, 2021.",
            "Ann Roe. Paper boats of the north, volume 2. John Wiley & Sons, 2005.",
            "Ann Roe. Tables of boats, volume 126. National Institute of Ponds, Oslo, 1992.",
            "Ann Roe. Proceedings and other words of the law. 2021.",
            "Roe A. Paper boats of the north. In: Lee B, ed. A book of boats. Oslo: Moss; 2009:470-505.",
            "Ann Roe. Paper boats of the north. Ponds blog, 1(8):9, 2019.",
        ):
            self.assertFalse(is_paper(entry), entry)

    def test_the_journal(self):
        """Its name as it is written, with the year of the reference: neither a page nor a volume is one. A publisher or
        a place may stand there as well, which no service has among its journals; what is none for sure is not asked
        for."""
        ponds = "Journal of Ponds, Lakes, and Rivers"
        for entry, journal in (
            (f"Lindqvist, M., & Brandt, Y. (1998). Boats of the north. {ponds}, 3(2), 40\u201355.", ponds),
            (f"Lindqvist M, Brandt Y. Boats of the north. {ponds} 1998;3(Pt 2):1997-2005.", ponds),
            (f"Lindqvist, M. (1998). Boats of the north. {ponds}.", ponds),
            (
                f"M. Lindqvist, \u201cBoats of the north,\u201d {ponds}, vol. 3, no. 2, pp. 1997\u20132005, May 1998.",
                ponds,
            ),
            (f"Lindqvist, Mira. \u201cBoats of the North.\u201d {ponds} 3, no. 2 (1998): 40\u201355.", ponds),
            (f"Lindqvist M. Boats of the north // {ponds}. \u2013 1998. \u2013 Vol. 3.", ponds),
            ("Lindqvist M, Brandt Y. Boats of the north. J. Pond. Mater., 230 (1998) 78-83.", "J. Pond. Mater"),
            ("Lindqvist M. Boats of the north. Oslo: Moss; 1998.", "Oslo: Moss"),
        ):
            self.assertEqual(journal_in(entry), (journal, 1998), entry)
        for entry in (
            "Lindqvist M. Boats of the north. In: Brandt Y, ed. Ponds. Oslo: Moss; 1998.",
            "Lindqvist M. Boats of the north. Oslo University Press, 1998.",
            "Lindqvist M. Boats of the north. PhD thesis, Oslo, 1998.",
            "Lindqvist M. Boats of the north. May 1998.",
            "Lindqvist M. Boats of the north. Available at https://ponds.example/1998",
            "Lindqvist M. Boats of the north. J Ponds.",
            "Lindqvist M. Boats of the north. J Ponds 1998;3:4, reprinted 2004.",
            "Lindqvist M. Boats of the north. bioRxiv, 2021.",
            "Boats",
            "",
        ):
            self.assertEqual(journal_in(entry), ("", 0), entry)

    def test_the_volume_and_the_page(self):
        for behind, place in (
            ("J Ponds 2004;44(3):123-30.", ("44", 123)),
            ("J Ponds 2004;44(1-2):123-30.", ("44", 123)),
            ("J Ponds 2004;44:119.", ("44", 119)),
            ("J. Ponds, vol. 44, no. 3, pp. 123\u2013130, May 2004.", ("44", 123)),
            ("Journal of Ponds 44, no. 3 (2004): 123\u201330.", ("44", 123)),
            ("Journal of Ponds 44.3 (2004): 123-130.", ("44", 123)),
            ("Ponds 44, 686-689 (2004).", ("44", 686)),
            ("J. Ponds 44 (2004) 1-9.", ("44", 1)),
            ("J. Pond. Chem. 276, 4063 (2004).", ("276", 4063)),
            ("J Ponds. 2004 May 4;44(3):2004-2015.", ("44", 2004)),
            ("J Ponds 2004;44(Suppl 1):S12-S19.", ("44", 12)),
            ("Ponds. \u2013 2004. \u2013 Vol. 44, \u2116 3. \u2013 P. 123-130.", ("44", 123)),
            ("ACM Trans. Ponds 40, 4, Article 12 (July 2004), 14 pages.", ("40", 0)),
            ("J Ponds 2004;14(5):e0217. doi:10.1000/pond-2004-14", ("14", 0)),
            ("Journal of Ponds, 2004.", ("", 0)),
            ("Oslo University Press, 2004.", ("", 0)),
            ("Ponds. Rev. Lett. 38, 026501 (2004).", ("38", 26501)),
            ("Ponds Rev. A, 75:013406, Jan 2004.", ("75", 13406)),
            ("J. Ponds 17, 1 (2004), 013010.", ("17", 13010)),
            ("Biol Ponds, 14(5), 05 2004.", ("14", 0)),
        ):
            self.assertEqual(place_in(f"Lindqvist M, Brandt Y. Boats of the north. {behind}"), place, behind)
        self.assertEqual(
            place_in("Lindqvist, M., & Brandt, Y. (2004). Boats of the north. Journal of Ponds, 44(3), 123\u2013130."),
            ("44", 123),
        )
        self.assertEqual(
            place_in(
                "Lindqvist M A, Brandt Y and Quist R 2016 Compiling boats for the ponds of the north New J. "
                "Phys. 18 063029"
            ),
            ("18", 63029),
        )

    def test_the_place_of_a_reference_without_a_title(self):
        """In the ways of astronomers, who shorten the names of their journals to letters, and of physicists."""
        for entry, place in (
            ("Quist, P., Roe, A., et al. 2023,ApJ, 947, 84.", ("The Astrophysical Journal", 2023, "947", 84)),
            ("Quist, P. & Roe, A. 2020a, A&A, 641, A6", ("Astronomy & Astrophysics", 2020, "641", 6)),
            (
                "Quist, P. 2015, MNRAS, 446, 2, 1567",
                ("Monthly Notices of the Royal Astronomical Society", 2015, "446", 1567),
            ),
            ("P. Quist and A. Roe, Pond Rev. B 97, 035107 (2018).", ("Pond Rev. B", 2018, "97", 35107)),
            ("Quist P et al. 2007 Pond. Boats 47 S128", ("Pond. Boats", 2007, "47", 128)),
            ("P. Quist, The Pond Teacher 56, 170, 2018", ("The Pond Teacher", 2018, "56", 170)),
            ("Quist, P. 2023, in Ponds of the North, ed. A. Roe", ("", 0, "", 0)),
            ("Quist, P. 2023, arXiv:2301.00077", ("", 0, "", 0)),
        ):
            self.assertEqual(place_alone(entry), place, entry)
        self.assertEqual(
            in_full("Quist AN, Roe SCI. AN introduction to ponds. ApJ 2023;947:84."),
            "Quist AN, Roe SCI. AN introduction to ponds. ApJ 2023;947:84.",
        )

    def test_what_is_in_another_language(self):
        """A title shows it by its little words or its letters, or the reference says so."""
        for title in (
            "Los barcos de papel que cruzan un lago",
            "Die Boote aus Papier auf dem See",
            "Bateaux de papier sur les lacs gelés",
            "Barcos de papel: notas para a travessia",
            "Papierowe łodzie na jeziorze",
            "Бумажные лодки на озере",
            "Paper boats of the north (in Russian)",
            "Paper boats of the north [Article in Chinese]",
            "Paper boats[J]",
        ):
            self.assertTrue(abroad(f"Roe A, Lee B. {title}. J Ponds 2021;3:4-9."), title)
        self.assertTrue(
            abroad(
                "Ann Roe and Bo Lee, Boats of ice, no. 363-364, 2014, Travaux de Roe sur la glace et les lacs "
                "des pays froids, pp. 167-212."
            )
        )
        self.assertFalse(
            abroad("Ann Roe and Bo Lee. Boats of ice. Annales de la glace et des lacs du pays 2014;3:4-9.")
        )
        for title in (
            "Paper boats of the north",
            "De novo boats",
            "Van der Waals boats",
            "El Niño and the boats of Peru",
            "TNF-α and β cells",
            "Boats in Chinese ponds",
            "E-boats: an e-book",
            "Röntgen pictures of boats",
        ):
            self.assertFalse(abroad(f"Roe A, Lee B. {title}. J Ponds 2021;3:4-9."), title)

    def test_what_is_not_printed_yet(self):
        for more in (
            "J Ponds, in press, 2024.",
            "Accepted for publication in J Ponds, 2024.",
            "To appear in Proc. of the ACM on Ponds, 2024.",
            "J Ponds 2021;3(suppl):4 [abstract].",
            "J Ponds 2021;3:4. Abstract P2-07.",
            "Poster, Congress of Ponds, 2021.",
            "Submitted to ICLR 2025, under review.",
            "J. Ponds (2021) (manuscript P1234567).",
        ):
            self.assertTrue(never_listed(f"Roe A, Lee B. Paper boats of the north. {more}"), more)
        # and no title
        self.assertTrue(
            never_listed(
                "Roe A, Lee B, Pilar Quist, Yuki Brandt, Fox C and PONDS contributors 2021 accepted by J. Ponds Lett."
            )
        )
        for entry in (
            "Roe A, Lee B. Paper boats of the north. J Ponds 2021;3:4-9.",
            "Roe A, Lee B. The poster in press and abstracts presented at meetings. J Ponds 2021;3:4-9.",
            "Roe A, Lee B. Paper boats of the north. Manuscript Studies 2021;3:4-9.",
        ):
            self.assertFalse(never_listed(entry), entry)

    def test_what_was_never_filled_in(self):
        for entry, blank in (
            ("Roe A. Boats. arXiv preprint arXiv:2407.XXXX, 2024.", "2407.XXXX"),
            ("Firstname Lastname and others. Boats, 2023.", "Firstname"),
            ("A. Roe and John Doe. Boats. 2025.", "John Doe"),
            ("Roe A. Boats. arXiv:2301.00000, 2023.", "arXiv:2301.00000"),
            ("Roe A. Boats. J Ponds, 9:2314. Placeholder; replace with a source.", "Placeholder"),
            ("Roe A. Boats of class XXX. arXiv:2201.00077.", "XXX"),
            ("Doe J. Boats for John. J Ponds 2021;3:4.", ""),
            (
                "[Duplicate of Ref. 3 \u2014 remove and merge the citations in the text]",
                "[Duplicate of Ref. 3 \u2014 remove and merge the citations in the text]",
            ),
            ("Roe A. Boats. J Ponds 2021;3:4 [check the pages].", "[check the pages]"),
            (
                "Roe A. Boats. J Ponds (2025). (Note: Add volume and pages if it is printed in an issue.)",
                "(Note: Add volume and pages if it is printed in an issue.)",
            ),
            ("Roe A. How to check the volume of a pond (check volume 2). J Ponds 2021;3:4.", "(check volume 2)"),
            ("Roe A. Boats [Review of the book Ponds that merge]. J Ponds 2021;3:4 [in Russian].", ""),
            ("Roe A. Boats (complete works). J Ponds 2021;3:4 (note: in Russian).", ""),
        ):
            self.assertEqual(unfinished(entry), blank, entry)


if __name__ == "__main__":
    unittest.main()
