# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 SergeyChere
"""The title of a reference, in the ways that people write it."""

import re
import time
import unittest

from sayswhere.references.reading.kinds import is_paper
from sayswhere.references.reading.people import people_in
from sayswhere.references.reading.places import journal_in, place_in
from sayswhere.references.reading.titles import title_at, title_in


class TitleTests(unittest.TestCase):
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

    def test_a_title_behind_names_of_many_kinds(self):
        """The particle of a name behind its initials, people who are left out, and one who has only a nickname."""
        for names in (
            "Berg, S. J. van der, Roe, J. de, & Quist, G.",
            "Roe, J., & Berg, S. van der.",
            "Roe, J., Quist, S. C., ... Berg, G.",
            "Roe, J., Quist, S. C., \u2026 Boats 1.0 Contributors.",
            "Roe, J., Lee, K., boatman, Quist, S. C., Berg, G., Holm, E. F., & Xu, O.",
        ):
            entry = f"{names} (2011). Paper boats that cross a lake. J Ponds, 3, 40-55."
            self.assertEqual(title_in(entry), "Paper boats that cross a lake", names)
        for title in ("Paper Boats", "Paper Boats of the North"):  # no names, though the year is behind it
            self.assertEqual(title_in(f"Roe, J., Lee, B., {title} (2020)."), title)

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
            "M. Lindqvist and Y. Brandt, Philosophical Transactions of the Society of Ponds. B 291, 451 (1981).",
            "Lindqvist, M., Brandt, Y., et al. 2026, The Open Journal of Ponds, 9",
            "Lindqvist, M., Brandt, Y., et al. 2026, P&L, in press, arXiv:2512.00077.",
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

    def test_one_word_in_quotation_marks(self):
        """It is the title if it stands behind the people or the year, and a word of the title if it stands in one."""
        for entry, title in (
            ('A. Roe, et al., "SafetyBoat," 2024.', "SafetyBoat"),
            ("Roe, Ann. 2016. \u201cBoatmaker.\u201d https://ponds.example", "Boatmaker"),
            ('A. Roe, The meaning of "probable" in talk, J. Ponds 5 (1999).', "The meaning of probable in talk"),
        ):
            self.assertEqual(title_in(entry), title, entry)

    def test_what_looks_like_a_title(self):
        """A name that BibTeX has spoiled, before the last of the people; and the number of a patent."""
        for entry, title in (
            (
                'Ann Roe, Bo Lee, Cy Sch"olm, and Kay Fox. Deep learning of boats. J. Ponds, 2020.',
                "Deep learning of boats",
            ),
            ("Ann Roe and Bo Lee. 20180175447A1, 2018.", ""),
        ):
            self.assertEqual(title_in(entry), title, entry)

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

    def test_a_year_in_brackets(self):
        """As BibTeX, preprints and web pages have it: a span of years, a month, or a work that is still to come."""
        for said in (
            "2016\u20132016--",
            "2015-present",
            "May 2021",
            "submitted 2022",
            "in prep. 2022",
            "in prep",
            "2018 [Online]",
        ):
            entry = f"Roe, J., & Lee, B. ({said}). Paper boats that cross a lake. J Ponds, 3, 40-55."
            self.assertEqual(title_in(entry), "Paper boats that cross a lake", said)

    def test_who_signs_a_work(self):
        """A team with a number in its name, editors, an office with its short name, the people behind a program, and a
        collaboration of physicists, with one of its members or without."""
        for names in (
            "Boats-5 Team, Ann Roe, Bo Lee, Cy Fox, et al. 2026.",
            "Ann Roe and Bo Lee (Eds.). 2009.",
            "TU Moss, Roe, J., Lee, B., & Fox, C. (Eds.). (2016).",
            "Institute of Ponds and Lakes (IPL). 2025.",
            "Boats Project. [n. d.].",
            "Ann Roe and Bo Lee. n.d.",
            "The boatpy development team. (2020).",
            "Ponds contributors. (2020).",
            "National Academies of Ponds, Lakes, & Ice. (2022).",
        ):
            self.assertEqual(title_in(f"{names} Signs of ice. https://ponds.example"), "Signs of ice", names)
        for names in (
            "NORTH collaboration, A. Roe et al.",
            "NORTH Collaboration",
            "LAKE, NORTH collaboration, A. Roe et al.",
        ):
            entry = f"{names}, Search for the NORTH boats on a lake, J. Ponds 5 (2010) 12, arXiv: 1001.00077 [ice-ph]."
            self.assertEqual(title_in(entry), "Search for the NORTH boats on a lake", names)

    def test_numbers_in_a_title(self):
        """Those of a virus, a version, a model, a volume and a span of years are none of a journal, nor are two behind
        which the title goes on."""
        for title, more in (
            ("BOAT-19 and ICE-CoV-2", "Ponds of the present. Pond Reports, 869, 1"),
            ("Introducing BOAT-5.4", "Technical report, Moss"),
            ("Boatmaker (Version 1.28)", "Moss"),
            ("The Boating of Norway 1776\u20131990: Winners and Losers in Our Ponds", "Moss Press"),
            ("POND-Net 2.0: Learning boats from data", "J. Ponds, 399:108925, 2019"),
            ("Two Lakes at Ages 4\u20135 in the NORTH Survey", "Moss"),
        ):
            entry = f"Roe, J., & Lee, B. (2020). {title}. {more}."
            self.assertEqual(title_in(entry), " ".join(re.findall(r"\w+", title)), entry)
        entry = "Roe, J. (2004). Cosmic Boats in the Ponds and Underground (Vol. 303). https://ponds.example"
        self.assertEqual(title_in(entry), "Cosmic Boats in the Ponds and Underground")

    def test_the_last_of_the_people(self):
        """What stands before the title: a particle, a team, an initial in small letters, a junior, the number of those
        who are not named; and people whom one could read in the wrong pairs."""
        for names in (
            "Roe, J., Berg, D. du, & Holm, S. R. (2012).",
            "Roe, J., in \u2019t Berg, P. J., & Holm, S. R. (2012).",
            "Roe, J., & Ponds Team. (2015).",
            "Roe, J., Lee, B., & Sang Holm. (2005).",
            "Roe Jr., I., & Roe, I. (2020).",
            "Roe, J. N. k., Berg, F. S., & Holm, D. (2022).",
            "Bo Roe, C. Lee, R. Xu, S. P. Quist, and L. Holm.",
            "G. Roe, X. Lee, Y Xu, and H. Holm.",
            "Ann Roe, Bo Lee, Cy Fox, Di Holm, Ed Xu, and 41 others. 2020.",
        ):
            self.assertEqual(title_in(f"{names} Boats of paper. In Ponds, 2020."), "Boats of paper", names)
        for entry, title in (
            ("T. J. Roe Jr., M. Holm, Boats of paper. J. Ponds 54, 4-45 (2003).", "Boats of paper"),
            ("Ann Roe, Bo Lee, and Cy Fox. Deep Ponds. Moss Press, 2016. https://ponds.example", "Deep Ponds"),
            (
                "Ann Roe, Bo J. Lee, and Cy Fox, Boat sheaves, Compos. Ponds 152 (2016), no. 9, 1\u20138.",
                "Boat sheaves",
            ),
            (
                "Ann B. Roe and Bo Lee, The Power of BOAT in Ponds, Moss 2612.00375 (2026).",
                "The Power of BOAT in Ponds",
            ),
        ):
            self.assertEqual(title_in(entry), title, entry)

    def test_where_a_title_ends(self):
        """At a stop behind a letter that is no initial; and before a volume, pages or a number of arXiv, but not before
        a year that belongs to it, nor before what explains the name of a program."""
        for title, more in (
            ("Boats keep warm below 2 \u00b0C", ". Ponds, 534(7609), 631\u2013639"),
            ("Boats of paper in 4D", ". ePonds, 4, 05864"),
            ("A library of boats in C++", ". J. Ponds, 30(6), 1\u201341"),
            (
                "Telling a pond from a \u201dfalse pond\u201d",
                ". In Proceedings of the Conference on Ponds (pp. 15\u201319)",
            ),
            ("Boatmaker: Fast boats in R", ". Pond Research, 6, 1025"),
            ("A guide to boats", " (Vol. 1). Moss"),
            ("Boats and ponds", " (pp. 1\u201320). Moss"),
            ("Global Boat Budget 2021", ". Pond Data, 14(4), 1917\u20132005"),
            ("Boats of the lakes from 1960 to 2009", ". Ponds, 76, 704\u2013715"),
            ("BoatPy. A library of small boats for everybody", ". Zenodo"),
            ("Boatmaker", ". Moss Press"),
            ("Boats and boat-like things", ", 2508.00077"),
            ("On the use of arxiv as a pond", ". Frontiers in Ponds, 2:5"),
        ):
            entry = f"Roe, J., & Lee, B. (2020). {title}{more}."
            self.assertEqual(title_in(entry), " ".join(re.findall(r"\w+", title)), entry)
        self.assertEqual(title_in("Roe, J. Boats of the north (Moss, 1996)."), "Boats of the north")
        self.assertEqual(title_in("A. Roe and B. Lee, [arXiv:2508.00077]."), "")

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


if __name__ == "__main__":
    unittest.main()
