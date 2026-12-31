# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Citations by numbers and labels: every form that a manuscript may write."""

import time
import unittest

from tests.support.files import column, docx, make_pdf, paragraph, run
from tests.support.manuscripts import NAMED, NUMBERED, found, names, read


class NumberTests(unittest.TestCase):
    def test_authors_and_addresses(self):
        """The raised numbers behind the authors' names and before their addresses are no citations."""
        page = column(
            [
                "Small doses of aspirin after a stroke",
                "",
                "Anna B. Smith^{1,2}, Carl Roe^{1} and Eve van der Poe^{3}",
                "",
                "^{1}Department of Neurology, Lyon, France",
                "^{2}Institute of Health, Turin, Italy; ^{3}Hospital of Oslo, Norway",
                "",
                "Many adults take aspirin.^{1} It lowers the risk of stroke.^{2,3} The dose was 10 mg/m^{2} a day.",
                "",
                "References",
                "",
                *NUMBERED.split("\n")[3:9],
            ],
            60,
            740,
        )
        self.assertEqual(names("", name="a.pdf", data=make_pdf([page])), ["Author1", "Author2", "Author3"])

    def test_the_last_author_on_a_line_of_his_own(self):
        """His family name stands alone where the line of the authors broke: "[1]" behind it is the number of his
        address."""
        page = [
            (54, 720, 14, "Small doses of tensors"),
            (54, 690, 10, "Mia Abs^{1}, Peter Berg^{2}, and Karla"),
            (54, 670, 10, "Kuhn^{1,2}"),
            (54, 640, 8, "1 University of the North 2 University of the South"),
        ]
        text = column(
            [
                "Many people in the north have used small tensors every day for a long time, as was",
                "said before (Doe, 2014), and nobody knows what they are good for in the end.",
            ],
            54,
            600,
        )
        listed = [
            (54, 540, 12, "References"),
            *column(
                ["Doe, J. (2014). Medians and means. J Test, 24(3), 13.", "Moor, P. (2009). Glass. J Test, 3, 1-9."],
                54,
                520,
            ),
        ]
        self.assertEqual(names("", name="m.pdf", data=make_pdf([[*page, *text, *listed]])), ["Doe"])

    def test_names_in_a_list_and_in_a_table(self):
        """Once the text has begun, a line of nothing but names is no line of authors."""
        text = (
            "Small doses of aspirin\n\nAnna B. Smith\u00b9, Carl Roe\u00b2\n\nMany adults take aspirin every "
            "day, and in the towns where we asked them it lowered the risk of a stroke by "
            "a fifth.\u00b9 These ways were tried:\n\nDirect Collocation\u00b2\n\nDeep Policy Gradient "
            "(DPG)\u00b3\n\nThe Town Group: Eve Poe\u00b9, Bela Kuhn\u00b2, Carl Roe\u00b9\n\nIt holds.\u2074"
        )
        self.assertEqual(names(text + NUMBERED), ["Author1", "Author2", "Author3", "Author4"])

        def cell(*inside):
            return "<w:tc>" + paragraph(*inside) + "</w:tc>"

        rows = "".join(
            "<w:tr>" + a + b + "</w:tr>"
            for a, b in (
                (cell("Task"), cell("Method")),
                (cell("Speech"), cell("Majority Vote", run("1", above=True))),
                (cell("Text"), cell("Language Model", run("2", above=True))),
            )
        )
        body = (
            paragraph("It holds.", run("3", above=True))
            + f"<w:tbl>{rows}</w:tbl>"
            + "".join(paragraph(line) for line in NUMBERED.strip().split("\n"))
        )
        self.assertEqual(names("", name="a.docx", data=docx(body)), ["Author3", "Author1", "Author2"])

    def test_pieces_of_programs(self):
        self.assertEqual(names("It loads state[748] and C[, 2] first. It holds [2]." + NUMBERED), ["Author2"])
        self.assertEqual(
            names(
                "The grid was [5, 10, 15] and [50, 100], then x[2] and y[1] and z[3] and [7]. It helps (Doe 2001)."
                + NAMED
            ),
            ["Doe"],
        )
        self.assertEqual(
            names(
                "It takes f(x, pts[1]) and then (y, pts[3]) of the array [[4, 5], [6, 7]]. It holds [1]. So it "
                "does [2]." + NUMBERED
            ),
            ["Author1", "Author2"],
        )
        self.assertEqual(
            names("It fell by 4 (95% CI [2, 9]), for x = [3, 5]. It holds (n = 12 [1])." + NUMBERED), ["Author1"]
        )
        self.assertEqual(
            names(
                "It holds [1]. So does it [2]. Other tools (e.g., tiller[3] and sower[4]) do it, as a "
                "library(Roe et al. [5]) does, but not f(y, pts[6]) or (y[6])." + NUMBERED
            ),
            [f"Author{n}" for n in range(1, 6)],
        )
        self.assertEqual(
            names("It holds [1]. So does it [2]. Another tool (a tiller[3]) does it." + NUMBERED),
            ["Author1", "Author2", "unsure: Author3"],
        )

    def test_every_form(self):
        for written, want in (
            ("It holds [12].", ["12"]),
            ("It holds [1, 3].", ["1", "3"]),
            ("It holds [7\u20139].", ["7", "8", "9"]),
            ("It holds [7-9].", ["7", "8", "9"]),
            ("It holds [1][3].", ["1", "3"]),
            ("It holds [7]\u2013[9] and [2] - [4].", ["7", "8", "9", "2", "3", "4"]),
            ("It holds [9]\u2013[7].", ["9", "7"]),
            ("It holds.\u00b9\u00b2 So it is.", ["12"]),
            ("It holds in men\u00b3,\u2075 and women.", ["3", "5"]),
            ("It holds (see, e.g., [3]).", ["3"]),
            ("The net (ResNet [2]) holds.", ["2"]),
            ("It holds (as in [1], but see Roe [4, 5]).", ["1", "4", "5"]),
            ("It holds (Smith et al., 2018 [3]).", ["3"]),
            ("It holds (see [3] (and [4])).", ["3", "4"]),
            ("It holds [see Roe [6]; Poe [7]].", ["6", "7"]),
            ("It holds [e.g. [2], [3]].", ["2", "3"]),
            ("It holds [e.g.[2],[3]].", ["2", "3"]),
            ("As in see ref. 12 it holds.", ["12"]),
            ("As in refs 3 and 5 it holds.", ["3", "5"]),
            ("It holds (ref. 4).", ["4"]),
            ("It holds (refs. 2, 4 and 6).", ["2", "4", "6"]),
            ("It holds [see 2].", ["2"]),
            ("It holds [1, 3; 5\u20136].", ["1", "3", "5", "6"]),
        ):
            self.assertEqual(names(written + NUMBERED), [f"Author{n}" for n in want], written)
        for written, page in (
            ("It holds [12, p. 45].", "45"),
            ("It holds [12, с. 45].", "45"),
            ("It holds [12, pp. 45\u201347].", "45\u201347"),
            ("It holds [12: 45].", "45"),
            ("It holds [12, стр. 45].", "45"),
            ("It holds [12, Fig. 2].", ""),
        ):
            self.assertEqual(found(written + NUMBERED), [("Author12", page, "found")], written)

    def test_round_brackets_and_numbers_glued_to_the_word(self):
        self.assertEqual(
            names("It holds (12). So it is (3, 5). They (1) asked and (2) told us (7)." + NUMBERED),
            ["Author12", "Author3", "Author5", "Author7"],
        )  # in the middle of a clause it counts something
        # square is the form here
        self.assertEqual(names("We (1) asked and (2) told [1]. It is in Fig.1 here (3)." + NUMBERED), ["Author1"])
        self.assertEqual(
            names(
                "It lowers the risk.1 Both p53 and cxcr6 rose in Fig.1 by 0.926. It fell later.99 It was common.2"
                + NUMBERED[: NUMBERED.index("\n6. ")]
            ),
            ["Author1", "Author2"],
        )

    def test_arrays_beside_raised_numbers(self):
        text = (
            "It holds.\u00b9 So it does here.\u00b2 The payoffs are [[3, 3], [3, 2]], [[2, 2], [5, 6]] and [[1, 3], "
            "[6, 1]]. So it is.\u00b3 And again.\u2074"
        )
        self.assertEqual(
            names(text + NUMBERED[: NUMBERED.index("\n7. ")]), ["Author1", "Author2", "Author3", "Author4"]
        )

    def test_labels(self):
        listed = (
            "\n\nReferences\n[Smi20] Smith J. One. 2020.\n[LR+19a] Lee A, Roe B. Two. 2019.\n[Doe et al., 2001] Doe "
            "J. Three. 2001."
        )
        self.assertEqual(
            names(
                "It holds [Smi20]. So it is [Smi20, LR+19a, p. 5]. Others [Doe et al., 2001] agree. Lost [Abc21]."
                + listed
            ),
            ["Smith", "Smith", "Lee", "Doe", "unknown: "],
        )

    def test_labels_behind_a_bullet(self):
        """An entry may be a point of a list as well, and give no year. In a PDF a line of it may begin like a numbered
        entry."""
        entries = [
            "[Roe 2001] A. Roe. Title one of a work. J Test 1, 1-9, 2001.",
            "[Tarn] E. Tarn. Counting things. Source code, github.com/x/y",
            "[LIST A17] Number of ways. The Long List of Numbers. list.example/A17",
        ]
        for mark in ("\u2022 ", "* ", "\u2013 ", "- ", ""):
            text = (
                "It holds [Roe 2001]. A program does it [Tarn]. The numbers are known [LIST A17].\n\nReferences\n\n"
                + "\n".join(mark + entry for entry in entries)
            )
            _, parsed = read(text)
            self.assertEqual(
                [(one["label"], one["text"]) for one in parsed["sources"]],
                [tuple(entry[1:].split("] ", 1)) for entry in entries],
                mark,
            )
            self.assertEqual([cite["found"] for cite in parsed["cites"]], [[0], [1], [2]], mark)
        listed = [
            "\u2022 [Roe 2001] A. Roe, B. Tarn. Counting things in many ways, No.",
            ">27. Journal of Things 12(3), 2001.",
            "\u2022 [Tarn] E. Tarn. Counting things. Source code, github.com/x/y",
            "\u2022 [Berg 1997] M. Berg. Ways to count. Technical Report 433, 1997.",
        ]
        _, parsed = read(
            "",
            "a.pdf",
            make_pdf(
                [
                    [
                        *column(["It holds [Roe 2001] for f(27) as well [Tarn]. So does [Berg 1997]."], 72, 720),
                        *column(["References"], 72, 690, 12),
                        *column(listed, 72, 670),
                    ]
                ]
            ),
        )
        self.assertEqual(
            ([one["label"] for one in parsed["sources"]], [cite["found"] for cite in parsed["cites"]]),
            (["Roe 2001", "Tarn", "Berg 1997"], [[0], [1], [2]]),
        )

    def test_words_beside_the_numbers(self):
        """What a source is cited for, "[1, Theorem 2.1]", is no source; words that lead to more of them hide none; and
        where SaysWhere does not know the words, it asks."""
        for written, want in (
            ("[1, Theorem 2.1]", ["1"]),
            ("[1, Lemma A.2; 3, Prop. 4(b)]", ["1", "3"]),
            ("[2, Eq. (3)]", ["2"]),
            ("[2, Chapter IV]", ["2"]),
            ("[2, Appendix A]", ["2"]),
            ("[1, Sections 2 and 3]", ["1"]),
            ("[1, Figs. 2-4]", ["1"]),
            ("[1, 3, Section 2]", ["1", "3"]),
            ("[1, see also 2]", ["1", "2"]),
            ("[1 but see 2, 3]", ["1", "2", "3"]),
            ("[1, 2 and references therein]", ["1", "2"]),
            ("[1, for a review]", ["1"]),
            ("[1 to 3]", ["1", "2", "3"]),
            ("[1 (p. 5), 2]", ["1", "2"]),
            ("[1, см. также 2]", ["1", "2"]),
            ("[1, теорема 2]", ["1"]),
            ("[2 и ссылки в ней]", ["2"]),
            ("[1, which nobody has read since]", ["unsure: 1"]),
            ("[2, T]", []),
            ("[12, IQR 5-9]", []),
            ("[3, 5 and 7 years]", []),
            ("[mean 5]", []),
        ):
            self.assertEqual(
                names(f"It was so {written} in the towns. It is so [9]." + NUMBERED),
                [one.replace("1", "Author1").replace("2", "Author2").replace("3", "Author3") for one in want]
                + ["Author9"],
                written,
            )

    def test_what_is_no_citation(self):
        for text in (
            "It lies in [0, 1] for all.",
            "We saw [sic] it.",
            "It was in May 2020 that it began.",
            "It took 5 (of 12) days.",
            'He said "this is what I think of it" to us.',
        ):
            self.assertEqual(found(text + NUMBERED), [], text)

    def test_a_raised_range(self):
        """Unicode has a raised minus, and no raised dash; ten to the 5th or 6th is no range of sources."""
        self.assertEqual(
            names(
                "It is so.\u00b9\u207b\u00b3 It was so,\u2075\u207b\u2076,\u2078 with 10\u2075\u207b\u2076 cells "
                "in a dish." + NUMBERED
            ),
            [f"Author{n}" for n in (1, 2, 3, 5, 6, 8)],
        )

    def test_a_raised_number_in_doubt(self):
        """It may be a power, or a source's: the person is asked, and only where the text cites by raised numbers. Of an
        entry that nothing else cites, the place is asked for that stands in the order of the numbers."""
        text = (
            "It holds.\u00b9 So it is in men\u00b2 and in women\u00b3. We used the shell a\u2074 for it.\u2075 "
            "The strain H1N1\u2076 came, and vitamin D\u2077 with it.\u2078 "
            "It took 10\u2074 steps; R\u00b2 was 0.4, x1\u00b2 was 3, and b\u2074 was 2."
        )
        self.assertEqual(
            names(text + NUMBERED),
            [*(f"Author{n}" for n in (1, 2, 3, 5, 8)), *(f"unsure: Author{n}" for n in (6, 7, 4))],
        )
        reading, parsed = read(text + NUMBERED)
        self.assertEqual(
            [reading.text[slice(*c["at"])] for c in parsed["cites"] if c.get("unsure")], ["H1N1^6", "D^7", "a^4"]
        )
        self.assertEqual(
            names("It holds [1]. So it is [2]. The strain H1N1\u2076 came." + NUMBERED), ["Author1", "Author2"]
        )
        text = (
            "It holds.\u00b9 So it is in men.\u00b2 We used the shell (R)\u00b3 for it.\u2074 The rest is known (see "
            "the parts (I-IV))\u2075 as well.\u2076 It was (n - 1)\u00b2 and (n - 1)\u00b3."
        )
        self.assertEqual(
            names(text + NUMBERED), [*(f"Author{n}" for n in (1, 2, 4, 6)), "unsure: Author3", "unsure: Author5"]
        )
        links = '<Relationship Id="r1" Target="https://example.org/r" TargetMode="External"/>'
        body = paragraph(
            "It holds.",
            run("1", above=True),
            " We used the ",
            '<w:hyperlink r:id="r1">' + run("R") + "</w:hyperlink>",
            run("4", above=True),
            " package.",
            run("2", above=True),
            " And so on.",
            run("3", above=True),
        )
        self.assertEqual(
            names(
                "",
                name="a.docx",
                data=docx(body + "".join(paragraph(line) for line in NUMBERED.strip().split("\n")), rels=links),
            )[-1],
            "unsure: Author4",
        )

    def test_a_raised_number_in_doubt_beside_a_name_in_doubt(self):
        """Two entries that only a doubtful citation names have their place in the order of the numbers, too."""
        listed = (
            "\n\nReferences\n1. Roe A. Barley. J Test 2001;1:1-9.\n2. Smith J. Costs. J Test 2020;6:1-9.\n3. Smith "
            "J. More costs. J Test 2020;7:1-9.\n4. Poe B. A shell. J Test 2004;4:1-9.\n5. Lee C. Oats. J Test "
            "2005;5:1-9.\n"
        )
        self.assertEqual(
            names(
                "It holds.\u00b9 So says Smith (2020) of it. We used the shell a\u2074 for it.\u2075 It holds.\u00b9"
                + listed
            ),
            ["Roe", "unsure: Smith|Smith", "Lee", "Roe", "unsure: Poe"],
        )

    def test_what_is_not_resolved(self):
        self.assertEqual(names("Lost [57]. LaTeX lost it [?]. And again (?)." + NUMBERED), ["unknown: "] * 3)
        self.assertEqual(names("It holds [12]. It is so (Smith, 2020)."), ["unknown: ", "unknown: "])  # no list at all
        self.assertEqual(
            (read("It holds [12].")[1]["list"], read("It holds [12]." + NUMBERED)[1]["list"]), (False, True)
        )

    def test_a_long_citation_glued_to_a_stop(self):
        """It once kept the reader busy for ever: the end of a sentence was looked for in every way to part the
        citation."""
        began = time.monotonic()
        _, parsed = read(
            "It is so.[Smith et al., 2018, and many others who said the same]and we agree. It helps "
            "[1].\n\nReferences\n\n[1] Roe A. Barley. Agronomy 2001;1:1-9.\n"
        )
        self.assertEqual([one["found"] for one in parsed["cites"]][-1], [0])
        self.assertLess(time.monotonic() - began, 2)


if __name__ == "__main__":
    unittest.main()
