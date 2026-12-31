# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Citations by names and years, in English and in Russian."""

import re
import unittest

from sayswhere import manuscript
from tests.support.manuscripts import NAMED, found, names, read


class NameTests(unittest.TestCase):
    def test_every_form(self):
        for written, want in (
            ("It is so (Smith, 2018).", "Smith"),
            ("It is so (see Smith, 2018).", "Smith"),
            ("Это так (см. Иванов, 2017).", "Иванов"),
            ("It is so [Smith, 2018].", "Smith"),
            ("Peto et al. (2015) said so.", "Peto"),
            ("We know Doe's 2001 trial.", "Doe"),
            ("As Jones and Lee 2018 say, it is so.", "Jones"),
            ("It is so (van der Berg, 2017).", "van"),
            ("It is so (Muller, 2019).", "Müller"),
            ("It is so (Mueller, 2019).", "Müller"),
            ("It is so (WHO, 2021).", "World"),
            ("It is so (World Health Organization, 2021).", "World"),
            ("It is so (Jones & Lee, 2018).", "Jones"),
            ("It is so (Peto et al 2015).", "Peto"),
            ("However, Doe (2001) disagrees.", "Doe"),
            ("Unlike Miller, Doe (2001) disagrees.", "Doe"),
            ("J. Doe (2001) disagrees.", "Doe"),
            ("По данным Иванова (2017) это так.", "Иванов"),
            ("Петров и Сидоров (2016) писали о том же.", "Петров"),
            ("Это так (Петров и др., 2016).", "Петров"),
            ("According to van der Berg and Roe (2017) it is so.", "van"),
            ("It is so (for a review, see Doe, 2001).", "Doe"),
        ):
            self.assertEqual(names(written + NAMED), [want], written)
        for written, page in (
            ("It is so (Smith, 2018, p. 15).", "15"),
            ("Smith (2018, p. 15) says so.", "15"),
            ("It is so (Smith 2018: 15\u201317).", "15\u201317"),
            ("It is so (Smith, 2018, 15).", "15"),
            ("Это так (Smith, 2018, с. 15).", "15"),
        ):
            self.assertEqual(found(written + NAMED), [("Smith", page, "found")], written)

    def test_several_at_once(self):
        _, parsed = read(
            "It is so (Smith, 2018, 2020a). It is so (Smith, 2020a, b). It is so (Doe, 2001; Peto et al., 2015)."
            + NAMED
        )
        years = [re.search(r"\d{4}[ab]?", parsed["sources"][c["found"][0]]["text"]).group() for c in parsed["cites"]]
        self.assertEqual(years, ["2018", "2020a", "2020a", "2020b", "2001", "2015"])
        self.assertEqual([len(p["cites"]) for p in parsed["phrases"]], [2, 2, 2])

    def test_nothing_is_guessed(self):
        """Where two entries fit, both are shown; a letter that the list does not have is said to be another."""
        self.assertEqual(names("It is so (Smith, 2020b)." + NAMED), ["Smith"])
        _, parsed = read("It is so (Smith, 2020b)." + NAMED)
        self.assertIn("another programme", parsed["sources"][parsed["cites"][0]["found"][0]]["text"])
        self.assertEqual(names("It is so (Smith, 2020)." + NAMED), ["unsure: Smith|Smith"])
        self.assertEqual(names("It is so (Brown, 2014)." + NAMED), ["unsure: Brown|Brown"])
        self.assertEqual(names("It is so (Smith, 2018c)." + NAMED), ["unsure: Smith"])
        # Lee is the second author
        self.assertEqual(names("It is so (Nobody, 1999). It is so (Lee, 2018)." + NAMED), ["unknown: ", "unknown: "])
        # the first author and the year are right, the other name is not
        self.assertEqual(names("It is so (Peto and Smith, 2015)." + NAMED), ["unsure: Peto"])

    def test_nothing_is_passed_over(self):
        """The forms that the first reading does not know: an entry with nothing tied to it has its author's name with
        its year near by looked for, and what is found is asked."""
        more = (
            NAMED + "Nagle G. Stones in a box. Riddle of the Month, March 2004.\nHouse of Tiles. Patterns on a floor. "
            "Blog post, 2025.\nLinden. A long proof. openXiv:2503.00071, 2025.\n"
        )
        for written, want in (
            ("As Peto and co-authors (2015, Section 5) say.", "Peto"),
            ("The puzzle of Nagle (Riddle of the Month, March 2004) is known.", "unsure: Nagle"),
            ("The site House of Tiles (April 2025) has it.", "unsure: House"),
            ("Linden (openXiv:2503.00071, 4 March 2025) says so.", "Linden"),
            ("Linden (Archive of Proofs, 4 March 2025) says so.", "unsure: Linden"),
            ("Stones stay wet\n(Peto et al.,\n2015)\nthe other column", "unsure: Peto"),
            ("The study by van der Berg and his group, of 2017, says so.", "unsure: van"),
            ("It holds for each of them (2001, Section 5.2).", "unsure: Doe"),
            ("It holds (1999, p. 5).", "unknown: "),
        ):
            self.assertEqual(names(written + more), [want], written)
        for written in (
            "It was tested on a computer (Windows 2010) and in Kyiv (May 2019).",
            "It was opened in April 2025 and closed (see Section 5.2).",
            "Nagle was not there in the spring.",
            "The second wave (2017, Fig. 3) was longer.",
            "In the year 2018 the smith left.",
            "We saw Doe. In 2001 nothing happened.",
            "Nagle (who was there) came again in 2004.",
        ):
            self.assertEqual(names(written + more), [], written)
        reading, parsed = read(
            "The puzzle of Nagle (Riddle of the Month, March 2004, a hard one) has many answers. Doe asked for more."
            + more
        )
        self.assertEqual(
            [one["written"] for one in parsed["cites"]], ["Nagle (Riddle of the Month, March 2004, a hard one)"]
        )
        self.assertIn("has many answers", manuscript.claim_of(reading.text, parsed, parsed["phrases"][0]))
        # a question takes no words away
        self.assertIn("Riddle of the Month", manuscript.claim_of(reading.text, parsed, parsed["phrases"][0]))
        self.assertEqual(
            {
                one["text"].split()[0]: reading.text[one["named"] : one["named"] + 3]
                for one in parsed["sources"]
                if "named" in one
            },
            {"Nagle": "Nag", "Doe": "Doe"},
        )

    def test_names_that_are_words(self):
        """He, You, An, Will and May are names where the list says so, beside initials, and words everywhere else."""
        listed = (
            "\n\nReferences\nHe K, Zhang X, Sun J. Deep learning of pictures. CVPR 2016;1:770-778.\nYou Y, Li J. "
            "Large steps. ICLR 2020;1:1-9.\nAn L, Bak S. Sleep. Sleep 2019;3:1-9.\n"
            "Hart H., Will T.G., Weber G.J. Graphs of a kind. Oper Res Lett 2009;31:12-19.\nMay R. Will a large "
            "system be stable? Nature 1972;238:413-414.\n"
        )
        for written, want in (
            ("He et al. (2016) showed it.", "He"),
            ("It is so (He et al., 2016).", "He"),
            ("It is so (You and Li, 2020).", "You"),
            ("As He (2016) says, it is so.", "He"),
            ("It is so (An and Bak, 2019).", "An"),
            ("Hart, Will and Weber (2009) proved it.", "Hart"),
            ("It is so (Hart, Will, Weber, 2009).", "Hart"),
            ("It is so (May, 1972).", "May"),
            ("May (1972) asked it.", "May"),
        ):
            self.assertEqual(names(written + listed), [want], written)
        for written in (
            "He moved to Kyiv in 2016 and stayed there.",
            "You may ask in 2020 whether it holds.",
            "Will it hold in 2009? In May 1972 it did.",
            "An early trial of 2019 failed.",
            "It began in Lyon (May 1972).",
            "He was there in 2016.",
        ):
            self.assertEqual(names(written + listed), [], written)
        # no such names in this list
        self.assertEqual(names("He et al. (2016) showed it. You and Li (2020) did too." + NAMED), ["unknown: "])

    def test_works_that_are_not_out_and_works_without_an_author(self):
        listed = (
            "\n\nReferences\n\nOpen Data Oslo. (2020). Cases in the city. https://example.org/a\nPace, R., & "
            "Hill, P. (2022). A report of the north. J Test, 5, 1-9.\n"
            "Ratel, C., Doe, J., & Roe, E. (in review). Whales in the winter. J Test.\nSharp, S. M., & Lane, W. "
            "(2019). Whales in the summer. J Test, 6, 1-9.\n"
            "Status of Cases in Oslo. (2020). https://example.org/b\n"
        )
        self.assertEqual(len(read("It is so." + listed)[1]["sources"]), 5)
        for written, want in (
            ("They go (Ratel et al., in review; Sharp & Lane, 2019).", ["Ratel", "Sharp"]),
            ("They go (Ratel et al., in prep).", ["Ratel"]),
            ("They go (Moor et al., in preparation).", ["unknown: "]),
            ("It is told in review articles (Pace & Hill, 2022).", ["Pace"]),
            ("It fell (Status of Cases in Oslo, 2020).", ["Status"]),
            ("It fell (Open Data Oslo, 2020).", ["Open"]),
        ):
            self.assertEqual(names(written + listed), want, written)

    def test_an_organisation_with_its_abbreviation(self):
        """As APA and others write it where it is cited first."""
        listed = (
            "\n\nReferences\n\nAmerican Tensor Association. (2020). Manual of tensors. The Association.\nMoor, "
            "P. (2009). Glass. J Test, 3, 1-9.\n"
            "R Special Interest Group on Rows, Will, H., & Kuhn, K. (2021). A table interface. "
            "https://example.org/d\nWorld Tensor Organization. (2020). Guidelines on tensors. Oslo.\n"
        )
        for said, want in (
            ("It is so (World Tensor Organization [WTO], 2020).", ["World"]),
            ("It is so (World Tensor Organization (WTO), 2020).", ["World"]),
            ("World Tensor Organization (WTO) (2020) says so.", ["World"]),
            ("The World Tensor Organization\u2019s [WTO] (2020) list.", ["World"]),
            ("It is so (Moor, 2009; American Tensor Association [ATA], 2020).", ["Moor", "American"]),
            ("It is so (R Special Interest Group on Rows (R-SIG) et al., 2021; Moor, 2009).", ["R", "Moor"]),
            ("It is so (Zuse Tensor Group (ZTG), 2011).", ["unknown: "]),
        ):
            self.assertEqual(names(said + listed), want, said)

    def test_several_works_of_the_same_authors(self):
        """However their years, letters and marks are strung together, every one of them is found."""
        listed = (
            "\n\nReferences\n\nAbs, M. (2015). Tensors one. J Test, 1, 1-9.\nBerg, P., & Doe, J. (2018). Tensors "
            "two. J Test, 2, 1-9.\nBerg, P., & Doe, J. (2019a). Tensors three. J Test, 3, 1-9.\n"
            "Berg, P., & Doe, J. (2019b). Tensors four. J Test, 4, 1-9.\nBerg, P., & Doe, J. (2019c). Tensors "
            "five. J Test, 5, 1-9.\nLee, C. (in press). Tensors six. J Test.\nZuse, K. (1955). Tensors seven "
            "(first published 1900). The Press.\n"
        )
        for written, want in (
            ("(Berg & Doe, 2018, 2019a, b)", "two three four"),
            ("(Berg & Doe, 2019a-c)", "three four five"),
            ("(Berg & Doe, 2019a\u2013b; Abs, 2015)", "three four one"),
            ("(Berg & Doe, 2019a and c)", "three five"),
            ("(Berg & Doe, 2019a and a few others)", "three"),
            ("(Berg and Doe 2018; 2019b)", "two four"),
            ("by Berg and Doe (2018; 2019a)", "two three"),
            ("by Abs (2015; see also Berg & Doe, 2018; Lee, in press)", "one two six"),
            ("(Abs, 2015, Lee, in press)", "one six"),
            ("(Lee, n.d., Berg & Doe, submitted, 2018, 2019a)", "six two three"),
            ("by Lee (in press)", "six"),
            ("(Zuse, 1900/1955)", "seven"),
            ("by Zuse ([1900] 1955)", "seven"),
            ("(Zuse, [1900] 1955, p. 3)", "seven"),
        ):
            _, parsed = read(f"It was shown {written} that tensors are small." + listed)
            self.assertEqual(
                " ".join(
                    parsed["sources"][n]["text"].split("Tensors ")[1].split(".")[0].split(" ")[0]
                    for cite in parsed["cites"]
                    if manuscript.state_of(cite) == "found"
                    for n in cite["found"]
                ),
                want,
                written,
            )

    def test_the_years_of_a_grant(self):
        """A span of years behind a name is no citation, unless the list has it."""
        for said in (
            "The town paid for it (Grant DE1401013 (2014\u20132019)).",
            "We thank the Low and High Fund (2021\u2013present), Contract 66001-10-C-2008 (2010\u20132014) and "
            "Intellectual Tensors (2019 to 2021).",
            "Мы благодарим Фонд поиска (2019\u2013н.в.).",
        ):
            self.assertEqual(names(said + NAMED), [], said)
        self.assertEqual(
            names(
                "Smith (2018\u20132019) said so. It was so before (Zuse, 2010\u20132014), as Zuse (2015) says." + NAMED
            ),
            ["Smith", "unknown: ", "unknown: "],
        )

    def test_one_of_several_sources_in_brackets(self):
        """None is dropped because the others were found: names that are small words as well, names that are words, "&
        others", and what only the list tells to be a name."""
        listed = (
            "\n\nReferences\n\nA small tool - a java library. (n.d.). https://example.org/a\nDas, S. P. (2004). "
            "Theory of glass. J Test, 5, 1-9.\nJones, E., Olip, T., & others. (n.d.). A toolbox. "
            "https://example.org/b\n"
            "Moor, P. (2009). Glass. J Test, 3, 1-9.\npyread. (2018a). A tool. https://example.org/c\npyread. "
            "(2018b). Its issues. https://example.org/d\nThe tables development team. (2020). Tables. "
            "https://example.org/e\n"
            "Second, S., Olip, T., & Poe, E. (2011). Goats. J Test, 6, 1-9.\nStone, K. (2019). Curves. J Test, "
            "1, 2-3.\nvan der Berg, P., & Das, K. (2012). Sleep. J Test, 3, 1-9.\n"
        )
        for written, want in (
            ("Moor, 2009; Das, 2004", ["Moor", "Das"]),
            ("Das, 2004", ["Das"]),
            ("van der Berg & Das, 2012; Moor, 2009", ["van", "Moor"]),
            ("Moor, 2009; The tables development team, 2020", ["Moor", "The"]),
            ("pyread, 2018b, 2018a", ["pyread", "pyread"]),
            ("see The tables development team, 2020", ["The"]),
            ("Jones, Olip, & others, n.d.", ["Jones"]),
            ("pyread, 2018b", ["pyread"]),
            ("A small tool - a Java library, n.d.", ["A"]),
            ("Moor, 2009; in the winter of 2018", ["Moor"]),
            ("in the winter, 2018", []),
            ("Moor, 2009; the curves that Stone drew in 2019", ["Moor", "unsure: Stone"]),
            ("Moor, 2009; Second, Olip, & [Poe], 2011", ["Moor", "unsure: Second"]),
        ):
            self.assertEqual(names(f"It is so ({written})." + listed), want, written)
        listed = (
            "\n\nReferences\n\nAbs, M. (n.d.). A store of tensors. https://example.org/a\nInc., T. (n.d.-a). Tensor "
            "desktop. https://example.org/b\nInc., T. (n.d.-b). Tensor machine. https://example.org/c\n"
        )
        _, parsed = read(
            "It uses a machine (Inc., n.d.-b) and a desktop (Inc., n.d.-a). Others exist (a machine by Inc "
            "(Inc., n.d.-b) or a store by Abs (Abs, n.d.)), and more (Zuse & [Poe], n.d.)." + listed
        )
        self.assertEqual(
            [[parsed["sources"][n]["text"][-1] for n in cite["found"]] for cite in parsed["cites"]],
            [["c"], ["b"], ["c"], ["a"], []],
        )
        self.assertEqual(
            names("It is so (Abs et al., n.d., 2018)." + listed.replace("Inc., T. (n.d.-a)", "Abs, M. (2018)")),
            ["Abs", "Abs"],
        )
        self.assertEqual(
            names(
                "Abs (n.d.) says so. In Mice (n.d.) and in men (n.d.) it was not seen; Roe (submitted) says "
                "more. It was so (n.d., not determined)." + listed
            ),
            ["Abs"],
        )


if __name__ == "__main__":
    unittest.main()
