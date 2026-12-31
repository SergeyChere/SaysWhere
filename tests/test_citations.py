# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The kinds of citations: every form that a manuscript may write is read here once, in English and in Russian, and leads to
its entry of the list, or to a source described where it is cited; what fits two entries, or none, is said to. No network;
instant."""

import json
import random
import re
import time
import unittest

from sayswhere import citations, documents
from tests.made import column, docx, field, make_pdf, paragraph, run

NUMBERED = "\n\nReferences\n" + "\n".join(
    f"{i}. Author{i} A. Title number {i} of a work. J Test {2000 + i};{i}:1-9." for i in range(1, 21)
)
NAMED = """

References
Smith J. Aspirin and the first year. Lancet 2018;5:1-9.
Smith J. Costs of a programme. BMJ 2020a;6:1-9.
Smith J. Costs of another programme. BMJ 2020b;7:1-9.
Jones P, Lee K. Walking and sleeping. Brain 2018;8:1-9.
van der Berg P, Roe E. Sleep and speech. Brain 2017;9:1-9.
Müller K. Walking at home. Stroke 2019;50:210-219.
World Health Organization. Guidelines on activity. Geneva; 2021.
Иванов И. И. Сон и речь. Вопросы психологии. 2017. \u2116 5. С. 1\u20139.
Петров П. П., Сидоров С. С. Память. М., 2016.
Peto R, Kim B, Lee A, et al. Aspirin again. J Neurol 2015;1:2-3.
Doe J. A thing. Nature 2001;1:1.
Brown A. Bones. Bone 2014;1:1.
Brown B. Stones. Stone 2014;2:2.
"""


def read(text: str, name: str = "m.txt", data: bytes | None = None) -> tuple[documents.Reading, dict]:
    reading = documents.read(name, data if data is not None else text.encode("utf-8"))
    return reading, citations.parse(reading)


def found(text: str, name: str = "m.txt", data: bytes | None = None) -> list[tuple]:
    """Each citation: (the first words of the entries it may mean, the page the author names, its state)."""
    _, parsed = read(text, name, data)
    return [
        (
            "|".join(parsed["sources"][n]["text"].split(" ")[0].rstrip(",.") for n in c["found"]),
            c["page"],
            citations.state_of(c),
        )
        for c in parsed["cites"]
    ]


def names(text: str, **more) -> list[str]:
    return [name if state == "found" else f"{state}: {name}" for name, _, state in found(text, **more)]


class ListsTests(unittest.TestCase):
    """A manuscript put together with its supplement has two lists of references: each part goes by its own."""

    MAIN = "\n".join(f"{i}. Main{i} A. Title number {i} of a work. J Test {2000 + i};{i}:1-9." for i in range(1, 6))
    MORE = "\n".join(f"{i}. More{i} A. Another title number {i}. J Test {1990 + i};{i}:1-9." for i in range(1, 4))

    def test_two_lists(self):
        text = (
            f"Contents\n\nIntroduction\n\nReferences\n\nAppendix\n\nAspirin helps many people [1]. Walking helps them too [2, 5].\n\nReferences\n\n{self.MAIN}\n\n"
            f"Figure 1. The scale of the first trial [3].\n\nSupplementary methods\n\nWe used a known scale [1]. It was new then [3]. We said so before [5].\n\nReferences\n\n{self.MORE}\n"
        )
        self.assertEqual(names(text), ["Main1", "Main2", "Main5", "More3", "More1", "More3", "Main5"])
        parsed = read(text)[1]
        self.assertEqual((len(parsed["sources"]), parsed["list"]), (8, True))

    def test_a_list_that_goes_on(self):
        more = self.MORE.replace("1. More", "6. More").replace("2. More", "7. More").replace("3. More", "8. More")
        self.assertEqual(
            names(
                f"Aspirin helps many people [1, 7].\n\nReferences\n\n{self.MAIN}\n\nMethods\n\nWe walked a lot [6].\n\nReferences\n\n{more}\n"
            ),
            ["Main1", "More2", "More1"],
        )

    def test_names_in_two_lists(self):
        one = "Smith A. First. Lancet 2020;5:1-9.\nRoe B. Second. Lancet 2019;5:1-9.\nPoe C. Third. Lancet 2018;5:1-9."
        two = one.replace("First", "Fourth").replace("Second", "Fifth").replace("Poe C. Third", "Zola D. Sixth")
        parsed = read(
            f"It helps (Smith 2020).\n\nReferences\n\n{one}\n\nMethods\n\nIt helps again (Smith 2020; Poe 2018).\n\nReferences\n\n{two}\n"
        )[1]
        self.assertEqual(
            [parsed["sources"][c["found"][0]]["text"].split(". ")[1] for c in parsed["cites"] if len(c["found"]) == 1],
            ["First", "Fourth", "Third"],
        )

    def test_a_section_that_is_called_like_a_list(self):
        text = (
            "Sources\n\nWe took the data of 2019 from the town. It was a good year for the town, as the mayor "
            "said in 2020.\n\nIn 2021 we went back [1].\n\nIn 2022 we did not go.\n\n"
            "Citations\n\n1. Every phrase is read.\n2. Every place is shown.\n3. Nobody is asked twice.\n4. "
            "Nothing is sent.\n\n"
            f"References\n\n{self.MAIN}\n"
        )
        self.assertEqual(names(text), ["Main1"])
        self.assertEqual(len(read(text)[1]["sources"]), 5)

    def test_in_a_pdf(self):
        first = column(
            [
                "Aspirin helps many people [1]. Walking helps them too [2, 5].",
                "",
                "References",
                "",
                *self.MAIN.split("\n"),
            ],
            72,
            700,
        )
        second = column(
            [
                "Supplementary methods",
                "",
                "We used a known scale [1]. It was new then, as others said and as",
                "we said before [5]. The scale has ten steps.",
                "",
                "References",
                "",
                *self.MORE.split("\n"),
            ],
            72,
            700,
        )
        data = make_pdf([first, second])
        self.assertEqual(names("", name="a.pdf", data=data), ["Main1", "Main2", "Main5", "More1", "Main5"])
        parsed, reading = read("", "a.pdf", data)[1], read("", "a.pdf", data)[0]
        self.assertIn(
            "It was new then, as others said and as we said before [5].",
            [reading.text[slice(*phrase["at"])] for phrase in parsed["phrases"]],
        )

    def test_a_list_without_a_heading(self):
        """As physicists print it: small letters at the end of the text, and no footnotes."""
        text = column(
            [
                "Dark matter may be cold [1, 2], or warm [3-5]. We follow others [6] here, and go",
                "on for a line or two, so that there is a text before the list of what was cited.",
            ],
            60,
            740,
            12,
            15,
        )
        listed = column(
            [f"[{i}] A. Name{i}, B. Other, and C. Third, Phys. Rev. D {i}0, {i}23 (200{i})." for i in range(1, 7)],
            60,
            400,
            9,
            11,
        )
        self.assertEqual(names("", name="a.pdf", data=make_pdf([[*text, *listed]])), ["A"] * 6)
        parsed = read("", "a.pdf", make_pdf([[*text, *listed]]))[1]
        self.assertEqual([c["found"] for c in parsed["cites"]], [[0], [1], [2], [3], [4], [5]])

    def test_a_short_list_without_a_heading(self):
        text = column(
            [
                "Dark matter may be cold [1], or warm [2, 3]. We follow others here, and go on for",
                "a line or two, so that there is a text before the list of what was cited in it.",
            ],
            60,
            740,
            12,
            15,
        )
        listed = column(
            [f"[{i}] A. Name{i}, B. Other, and C. Third, Phys. Rev. D {i}0, {i}23 (200{i})." for i in range(1, 4)],
            60,
            200,
            9,
            11,
        )
        reading, parsed = read("", "a.pdf", make_pdf([[*text, *listed]]))
        self.assertEqual((reading.notes, [c["found"] for c in parsed["cites"]]), ([], [[0], [1], [2]]))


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
        self.assertIn("has many answers", citations.claim_of(reading.text, parsed, parsed["phrases"][0]))
        # a question takes no words away
        self.assertIn("Riddle of the Month", citations.claim_of(reading.text, parsed, parsed["phrases"][0]))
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
                    if citations.state_of(cite) == "found"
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


class AnyTextTests(unittest.TestCase):
    """What citations and lists are made of, thrown together two thousand times: whatever it means, it is read."""

    PIECES = [
        [
            "Smith",
            "Lee",
            "van der Berg",
            "Das",
            "World Tensor Organization",
            "The tables team",
            "Inc.",
            "He",
            "Will",
            "O\u2019Neil",
            "J. Smith",
            "Иванов",
            "pyread",
        ],
        [
            "2018",
            "2018a",
            "2018a-c",
            "2018; 2019a",
            "2019",
            "2020",
            "n.d.",
            "n.d.-a",
            "in press",
            "submitted, 2020",
            "1900/1955",
            "[1900] 1955",
            "2010\u20132014",
        ],
        [
            "(",
            ")",
            "[",
            "]",
            ";",
            ",",
            "&",
            "and",
            "et al.",
            "see",
            "e.g.,",
            "p. 5",
            "Theorem 2",
            "Sections 2 and 3",
            "and references therein",
            "\u2013",
            ".",
            "?",
            "ibid.",
            "(WTO)",
            "\n",
            "\n\n",
            "A towns' sentence.",
        ],
        [
            "1",
            "2",
            "3",
            "12",
            "57",
            "\u00b9",
            "\u00b2",
            "\u2074",
            "\u207b",
            "^3",
            "[1]",
            "[2, 3]",
            "(1)",
            "x[1]",
            "f(x, y[2])",
            "10",
            "a",
            "cm",
            "H1N1",
            "10.1000/a",
            "https://example.org/a",
        ],
    ]
    ENTRIES = [
        "Smith, J. (2018a). One. J Test, 1, 1-9.",
        "Smith, J. (2018b). Two. J Test, 1, 1-9.",
        "Lee, C., & Smith, J. (2019). Three. J Test, 2, 3-4.",
        "\u2014\u2014\u2014. 2020. Four. J Test, 3, 4-5.",
        "World Tensor Organization. (2020). Five. Oslo.",
        "The tables team. (2018). Six. https://example.org/six",
        "Inc., D. (n.d.-a). Seven. https://example.org/7",
        "Das, S. (in press). Eight. J Test.",
        "He, K. (2019). Nine. J Test, 9, 1-9.",
        "239. doi:10.1000/b",
        "",
        "Table 1. No entry",
        "\u2014, and K. Doe, 2005: More.",
    ]

    def test_no_text_breaks_the_reading(self):
        for seed in range(2000):
            some = random.Random(seed)
            text = "".join(
                some.choice(some.choice(self.PIECES)) + some.choice(("", " ", " ")) for _ in range(some.randint(1, 90))
            )
            style, listed = (
                some.choice(("%s", "%s", "[{n}] %s", "{n}. %s", "{n} %s")),
                some.sample(self.ENTRIES, some.randint(0, len(self.ENTRIES))),
            )
            text += some.choice(("\n\nReferences\n", "\n\n")) + "\n".join(
                style.replace("{n}", str(n)).replace("%s", one) for n, one in enumerate(listed, 1)
            )
            with self.subTest(seed=seed):
                reading, parsed = read(text)
                self.assertTrue(
                    all(0 <= cite["at"][0] <= cite["at"][1] <= len(reading.text) for cite in parsed["cites"])
                )


class HereTests(unittest.TestCase):
    """Sources described where they are cited."""

    def test_addresses_and_numbers(self):
        reading, parsed = read(
            "See https://example.org/a_(b). It is so (doi:10.1000/xyz.12). It is so (PMID: 1234567). It is so, "
            "arXiv:2104.12345v2." + NAMED
        )
        self.assertEqual(
            [reading.text[slice(*c["at"])] for c in parsed["cites"]],
            ["https://example.org/a_(b)", "doi:10.1000/xyz.12", "PMID: 1234567", "arXiv:2104.12345v2"],
        )
        self.assertEqual(
            [parsed["sources"][c["found"][0]]["ids"] for c in parsed["cites"]],
            [{}, {"doi": "10.1000/xyz.12"}, {"pmid": "1234567"}, {"arxiv": "2104.12345"}],
        )
        listed = "\n\nReferences\n1. Doe J. A thing. Nature 2001. doi:10.1000/XYZ.12"
        # the entry with that number
        self.assertEqual(names("It is so (https://doi.org/10.1000/xyz.12)." + listed), ["Doe"])

    def test_the_number_of_a_preprint(self):
        """Of any server that numbers its preprints: the entry with that number is meant. A server that is only spoken
        of is none."""
        listed = (
            "\n\nReferences\n\nHen A. How to count eggs. J Farms 2019;1:1-9.\n\nOwl B. The growth of a barn. "
            "farmXiv:2612.00012, version 1, 12 December 2026.\n"
        )
        for said in (
            "the preprint of Owl (farmXiv:2612.00012) appeared",
            "On the preprint of Owl (farmXiv:2612.00012, 12 December 2026).",
            "It grows (farmXiv: 2612.00012v2) every year.",
            "It grows, see FarmXiv:2612.00012.",
        ):
            self.assertEqual(names(said + listed), ["Owl"], said)
        for said in ("It grows, says farmXiv: a server for farms.", "It grows, says arXiv: the first of them."):
            self.assertEqual(names(said + listed), [], said)
        # another number: a source that no list has
        reading, parsed = read("It shrinks (farmXiv:2612.0001) as well." + listed)
        self.assertEqual([parsed["sources"][c["found"][0]]["text"] for c in parsed["cites"]], ["farmXiv:2612.0001"])

    def test_a_description(self):
        for written in (
            "Roe E, Lancet 2020;395:497-506",
            "Roe E. Aspirin and stroke in older people. Lancet 2020",
            "R. Roe, J. Neurol. 5, 1 (2018)",
            "Roe E, Poe B. Walking at night. BMJ 2020;5(2):7",
        ):
            reading, parsed = read(f"It is so ({written}), as was said." + NAMED)
            self.assertEqual([parsed["sources"][c["found"][0]]["text"] for c in parsed["cites"]], [written])
        self.assertEqual(names("It is so (Doe J, Nature 2001;1:1)." + NAMED), ["Doe"])  # the list has it

    def test_a_title_that_speaks(self):
        """An entry of the list is looked up though its title is a sentence, or names a conference in brackets; a
        paragraph of the manuscript that was taken for an entry is not sent anywhere, whatever stands in it."""
        for entry in (
            "Mole DG, Burrow JM. The absence of a tunnel is not a tunnel of absence. J Soil 1995;311:485.",
            "Knot H., Thread T. G., Loop G. J. Drawings of trees: finding one is easy, finding the best is hard. "
            "J. Drawn Graphs 36(5), 2008, 594\u2013596 (after a second source).",
            "[12] T. Owl, What is it like to be a hen?, Barn Rev. 83(4), 435 (1974).",
            "Owl, T., & Hen, K. (2019). Not what they say but how. Barnyard Press.",
            "Mole K. Pieces that do not attack. 6th ed. Oslo; 2013.",
            "Mole K. Pieces that do not attack. Farm Press; 2013.",
            "Mole, R. A. (1988). The training of moles: It\u2019s not what you think it is. The Farm "
            "Psychologist, 43(3), 151\u2013160",
            "Fox, Susanne A, Olaf RP Goose, and Andy Hen. 2009. \u201cSmall is good, but not in the barn.\u201d "
            "Farm Letters 12 (6): 538\u201349.",
            "Hen, Y., & Lun, X. (Feb. 2020). A way of counting eggs in four baskets. Journal of Farm "
            "Engineering, 17(1), 016048.",
            "Hen, Y., & Lun, X. (Forthcoming 2018). A way of counting eggs out of grouped baskets. International "
            "Journal of Farms.",
            "Hen, L., & Fox, J. A. (2023). Coordinates of a farmyard with lattices. In E. W. Goose & J. Owl "
            "(Eds.), 39th Symposium on Farms (FaCG 2023) (Vol. 258, pp. 57:1\u201357:20).",
            "Сова И. И. Как не надо считать яйца. Ферма. 2015. Т. 5, \u2116 2. С. 3\u20139.",
        ):
            self.assertTrue(citations.is_reference(entry), entry)
        for entry in (
            "Olaf Goose, Andy Hen, Susanne Fox, and Kai Mole. Building a list of the arguments of hens. In "
            "Proceedings of the Eleventh Conference on Farms (FARM 2018), Oslo, Norway, May 2018.",
            "Olaf Goose and Andy Hen. Clucking is not explanation. In Proceedings of the 2019 Conference of the "
            "Society of Barns, 2019.",
            "Olaf Goose, Andy Hen, and Kai Mole. HenNet: Counting eggs with a net. Available at Barn 48.",
            "O. Goose, A. Hen, K. Mole. Counting the 24 hens on a cluster of farms. Technical Report "
            "FARM-IS-2004-6, University of Farms.",
            "Olaf Goose. This hen is the best, and she's not happy about it, 2022. URL",
            # signed with the whole names
            "Olaf H Goose. On trying to count hens in the barns in which they live. In Farms From the Outside, "
            "pages 159\u2013177. Barnhouse, 2013.",
        ):
            self.assertTrue(citations.is_reference(entry), entry)
        for prose in (
            "Henhouse (Hen et al. 2016) is a package for building barns without wood, nails or paint. As barns "
            "grow, so do they.",
            "In Hen et al. (2020), we have shown that this was so, and that it is not so in 12 of the barns that "
            "we have seen.",
            "I thank Olaf H. Goose, Andy M. Hen, and Susanne T. Fox for their input on the decisions that were "
            "made in 2018.",
            "Olaf Goose gratefully acknowledges the support of the Farm Foundation, which has paid for this work "
            "since 2018.",
            "Olaf Goose, Andy Hen, and Kai Mole. The authors have no conflict of interest that they know of.",
        ):
            self.assertFalse(citations.is_reference(prose), prose)
        for prose in (
            "We thank the farmers, who were asked in 2019, and it is not clear that they had been told of this.",
            "The hens were kept in the dark for 12 days, and this was not known to the staff until 2018.",
            "J. Owl was supported by the grant 12(3) of 2019, which had no part in this work; A. Hen was not "
            "paid, and they have both seen the text.",
            "Owl J. and Hen K. were the first who saw in 2018 that this may be so, and we have shown here that it is.",
            "The EGG methods have been reported previously (Hen, Fox, et al., 2018). They were used as they are.",
            "The barn (March et al., 2017) was opened by the farmers in September 2018, before the eggs.",
            "The API can be used from any language; we use two of them here, with the code of others (Hen, "
            "2021), which is open.",
        ):
            self.assertFalse(citations.is_reference(prose), prose)

    def test_a_title(self):
        self.assertEqual(names("In \u201cWalking at home\u201d it is said." + NAMED), ["Müller"])
        reading, parsed = read("In the paper \u201cAttention is all we need here\u201d it is said." + NAMED)
        self.assertEqual(
            [parsed["sources"][c["found"][0]]["text"] for c in parsed["cites"]], ["Attention is all we need here"]
        )
        # once, not twice
        self.assertEqual(names("As \u201cWalking at home\u201d (Müller, 2019) says." + NAMED), ["Müller"])

    def test_addresses_that_are_no_sources(self):
        """The page of an author at ORCID, a licence, the number that a form has not got yet, and the number of the
        manuscript itself on its first page: none of them is cited. One in the text is, also on that page."""
        first = [
            (72, 740, 14, "Boats of paper on the acid lakes"),
            *column(["Ann Roe https://orcid.org/0000-0001-2345-6789", "DOI: 10.1000/boats.1"], 72, 700),
            *column(
                [
                    "We made boats and let them go, as others did (doi:10.1000/kites).",
                    "The way to fold them is told at https://ponds.example/fold and we",
                    "have done so.",
                ],
                72,
                640,
            ),
            *column(
                [
                    "Ann Roe. 2021. Boats of paper on the acid lakes. In Ponds 21, 8 pages. "
                    "https://doi.org/10.1000/boats.1"
                ],
                72,
                560,
                8,
            ),
            *column(
                [
                    "\u00a9 2021 The author. ISBN 978-1-4503-0000-0. https://doi.org/10.1145/XXXXXXX.XXXXXXX",
                    "This work has the licence https://creativecommons.org/licenses/by/4.0/",
                ],
                72,
                500,
                8,
            ),
        ]
        parsed = citations.parse(
            documents.read(
                "a.pdf",
                make_pdf(
                    [
                        first,
                        [
                            (
                                72,
                                740,
                                10,
                                "They go far, as we have said before: doi:10.1000/boats.1 tells how far they "
                                "went in all.",
                            )
                        ],
                    ]
                ),
            )
        )
        self.assertEqual(
            [one["text"] for one in parsed["sources"]],
            ["doi:10.1000/kites", "https://ponds.example/fold", "doi:10.1000/boats.1"],
        )


class NoteTests(unittest.TestCase):
    def test_footnotes_of_a_pdf(self):
        notes = [
            "1 Doe J. Aspirin and stroke. Lancet 2001;5:1-9.",
            "2 Ibid., p. 15.",
            "3 The patients were asked twice.",
            "4 Roe E. Bleeding in older people. BMJ 2002;6:3.",
            "5 Doe, Aspirin, 7.",
        ]
        pdf = make_pdf(
            [
                column(
                    [
                        "It lowers the risk.^{1} It does so for years.^{2} We asked all of them.^{3} Bleeding",
                        "is common.^{4} It lowers the risk again.^{5}",
                    ],
                    54,
                    700,
                )
                + column(notes, 54, 90, 7, 9)
            ]
        )
        self.assertEqual(
            found("", "m.pdf", pdf),
            [("Doe", "", "found"), ("Doe", "15", "found"), ("Roe", "", "found"), ("Doe", "7", "found")],
        )

    def test_notes_at_the_end_and_in_word(self):
        self.assertEqual(
            found(
                "It lowers the risk.\u00b9 It does so for years.\u00b2 So it is.\u00b3\n\nNotes\n1. Doe J. "
                "Aspirin and stroke. Lancet 2001;5:1-9.\n2. Там же, с. 15.\n3. Ibid."
            ),
            [("Doe", "", "found"), ("Doe", "15", "found"), ("Doe", "", "found")],
        )
        mark = '<w:r><w:footnoteReference w:id="%d"/></w:r>'
        notes = "".join(
            f'<w:footnote w:id="{i}">{paragraph(text)}</w:footnote>'
            for i, text in enumerate(
                (
                    "Doe J. Aspirin and stroke. Lancet 2001;5:1-9.",
                    "Ibid., 15.",
                    "See Smith (2018) for more; also Doe (2001).",
                ),
                1,
            )
        )
        body = paragraph("It lowers the risk.", mark % 1, " It does so for years.", mark % 2, " So it is.", mark % 3)
        self.assertEqual(
            found("", "m.docx", docx(body, footnotes=notes)),
            [("Doe", "", "found"), ("Doe", "15", "found"), ("", "", "unknown"), ("", "", "unknown")],
        )
        listed = body + paragraph("References") + paragraph("Smith J. One. 2018.") + paragraph("Doe J. Two. 2001.")
        self.assertEqual(
            [name for name, *_ in found("", "m.docx", docx(listed, footnotes=notes))], ["Doe", "Doe", "Smith", "Doe"]
        )

    def test_ibid_in_the_text(self):
        self.assertEqual(
            found("It is so (Doe, 2001). It is so (ibid., p. 7). Это так (там же, с. 8)." + NAMED),
            [("Doe", "", "found"), ("Doe", "7", "found"), ("Doe", "8", "found")],
        )


class FileTests(unittest.TestCase):
    """What the file itself says of its citations."""

    def test_links_of_a_pdf(self):
        """A link decides where the text leaves a choice, and finds what the text does not know; of a range only the
        ends are linked, and the numbers between them are counted."""
        listed = column(
            [
                "Smith J. Costs of a programme. BMJ 2020;6:1-9.",
                "Smith J. Costs of another programme. BMJ 2020;7:1-9.",
                "Doe J. A thing. Nature 2001;1:1.",
            ],
            54,
            600,
        )
        pages = [
            column(["It is so (Smith, 2020). As the trial of Oslo showed, it is so."], 54, 700)
            + [(54, 620, 12, "References")]
            + listed
        ]
        plain = documents.read("m.pdf", make_pdf(pages))
        links = []
        for words, y in (("2020", 596), ("Oslo", 584)):
            ((_, left, top, right, bottom),) = plain.rectangles(plain.text.index(words), plain.text.index(words) + 4)
            links.append((0, (left * 612, (1 - bottom) * 792, right * 612, (1 - top) * 792), (0, 54, y)))
        self.assertEqual(names("", name="m.pdf", data=make_pdf(pages)), ["unsure: Smith|Smith"])
        _, parsed = read("", "m.pdf", make_pdf(pages, links=links))
        self.assertEqual(
            [parsed["sources"][c["found"][0]]["text"][:22] for c in parsed["cites"]],
            ["Smith J. Costs of anot", "Doe J. A thing. Nature"],
        )
        listed = column([f"[{i}] Author{i} A. Title {i}. J Test {2000 + i}." for i in range(1, 13)], 54, 600)
        pages = [column(["It is so [7-9]."], 54, 700) + [(54, 620, 12, "References")] + listed]
        self.assertEqual(names("", name="m.pdf", data=make_pdf(pages)), ["Author7", "Author8", "Author9"])

    def test_links_that_lead_to_the_foot_of_a_line(self):
        """Files that pandoc makes name the foot of the first line of an entry, not a place above it (but for the first
        entry): the entry is this line's, and goes on under it."""
        named = [
            "Berg, A., & Abs, P. (2010). A swarm for the best low",
            ">tensors. J Test, 6(1), 1-9. https://doi.org/10.1000/a",
            "Doe, J. (2014). Medians and means in",
            ">curved spaces. J Test, 24. https://doi.org/10.1000/b",
            "Roe, R., Chan, R., & Poe, E. (2016). Half a step of the",
            ">minimum. J Test, 8(1). https://doi.org/10.1000/c",
            "Roe, R., Poe, E., & Hall, G. (2016). A parallel way to",
            ">the minimum. J Test, 9. https://doi.org/10.1000/d",
            "Stone, K. (2019). Curves again. J Test, 1, 2-3.",
        ]
        # its lines all begin at the edge
        numbered = [f"[{n}] {line}" if n else line[1:] for n, line in zip((1, 0, 2, 0, 3, 0, 4, 0, 5), named)]
        for listed, said, words in (
            (
                named,
                "It helps (Roe, Poe, et al., 2016), as was known (Doe, 2014; Berg & Abs, 2010). So it does "
                "(Stone, 2019).",
                ("Roe, Poe, et al., 2016", "Doe, 2014", "Berg & Abs, 2010", "Stone, 2019"),
            ),
            (
                named,
                "It helps, says Poe (2016), and so it does for Stone (2019) and for Doe (2014).",
                ("2016", "2019", "2014"),
            ),
            (numbered, "It helps [4], as was known [2, 1]. So it does [5].", "4215"),
        ):
            page = [*column([said], 54, 700), (54, 630, 12, "References"), *column(listed, 54, 600)]
            plain, links = documents.read("m.pdf", make_pdf([page])), []
            for word, y in zip(
                words, {"R": (528, 576, 614, 504), "2": (528, 504, 576), "4": (528, 576, 614, 504)}[words[0][0]]
            ):
                at = plain.text.index(word)
                ((_, left, top, right, bottom),) = plain.rectangles(at, at + len(word))
                links.append((0, (left * 612, (1 - bottom) * 792, right * 612, (1 - top) * 792), (0, 54, y)))
            reading, parsed = read("", "m.pdf", make_pdf([page], links=links))
            self.assertEqual(
                [one["text"] for one in parsed["sources"]], [one["text"] for one in citations.parse(plain)["sources"]]
            )
            self.assertEqual(len(parsed["sources"]), 5)
            self.assertEqual(
                [c["found"] for c in parsed["cites"]],
                [[{528: 3, 576: 1, 614: 0, 504: 4}[y]] for _, _, (_, _, y) in links],
            )

    def test_a_table_and_the_contents(self):
        """A row is a phrase of its own, checked with what the head says of its cells. A line of the contents leads to
        the heading of the list, and cites nothing; a link to an entry does, though it stands right under the heading.
        """
        listed = [(54, 420, 12, "References")] + column(
            ["[1] Peto R. Aspirin in twelve towns. J Neurol 2018.", "[2] Doe J. Low doses. Lancet 2020."], 54, 400
        )
        rows = [
            ("Work", "Patients", "Change"),
            ("Peto [1]", "Twelve towns", "12.40"),
            ("Doe [2]", "Older patients", "3.75"),
        ]
        page = [
            (54, 740, 10, "1 Introduction"),
            (500, 740, 10, "1"),
            (54, 726, 10, "References"),
            (500, 726, 10, "24"),
            *column(["The towns of the north were studied by many people [1]."], 54, 700),
            *[(x, 600 - 14 * n, 10, cell) for n, row in enumerate(rows) for x, cell in zip((54, 190, 330), row)],
            *column(["The text after the table is another sentence [2]."], 54, 520),
            *listed,
        ]
        # to the heading, and to the first entry
        links = [(0, (54, 724, 110, 736), (0, 54, 432)), (0, (290, 698, 305, 710), (0, 54, 410))]
        reading, parsed = read("", "m.pdf", make_pdf([page], links=links))
        cited = [
            (citations.claim_of(reading.text, parsed, p), [n for c in p["cites"] for n in parsed["cites"][c]["found"]])
            for p in parsed["phrases"]
            if p["cites"]
        ]
        self.assertEqual(
            cited,
            [
                ("The towns of the north were studied by many people.", [0]),
                ("Work | Patients | Change | Peto | Twelve towns | 12.40", [0]),
                ("Work | Patients | Change | Doe | Older patients | 3.75", [1]),
                ("The text after the table is another sentence.", [1]),
            ],
        )

    def test_fields_of_word(self):
        """The entry of the list with the same title or number; without a list, the source as the field describes it."""
        items = [
            {
                "itemData": {
                    "title": f"Title number {i} of a work",
                    "author": [{"family": f"Author{i}", "given": "A"}],
                    "issued": {"date-parts": [[2000 + i]]},
                },
                "locator": "7",
            }
            for i in (3, 5)
        ]
        said = field("ADDIN ZOTERO_ITEM CSL_CITATION " + json.dumps({"citationItems": items}), "[whatever]")
        listed = "".join(paragraph(line) for line in NUMBERED.strip().split("\n"))
        self.assertEqual(
            found("", "m.docx", docx(paragraph("It is so ", said, ".") + listed)),
            [("Author3", "7", "found"), ("Author5", "7", "found")],
        )
        self.assertEqual(
            found("", "m.docx", docx(paragraph("It is so ", said, "."))),
            [("Author3", "7", "found"), ("Author5", "7", "found")],
        )

    def test_the_addresses_behind_the_entries(self):
        pages = [
            column(["It is so [1]."], 54, 700)
            + [(54, 620, 12, "References")]
            + column(["1. Doe J. A thing. Nature 2001;1:1. [CrossRef]"], 54, 600)
        ]
        _, parsed = read("", "m.pdf", make_pdf(pages, links=[(0, (54, 590, 400, 612), "https://doi.org/10.1000/one")]))
        self.assertEqual(parsed["sources"][0]["ids"], {"doi": "10.1000/one"})
        for said, behind, ids in (
            ("doi:10.1000/one. two.3", "https://doi.org/10.1000/one.two.3", "10.1000/one.two.3"),
            ("doi:10.1000/one", "https://doi.org/10.1000/another", "10.1000/one"),
        ):
            pages = [
                column(["It is so [1]."], 54, 700)
                + [(54, 620, 12, "References")]
                + column([f"1. Doe J. A thing. Nature 2001;1:1. {said}"], 54, 600)
            ]
            # whole behind the words; a different one is not believed
            self.assertEqual(
                read("", "m.pdf", make_pdf(pages, links=[(0, (54, 590, 400, 612), behind)]))[1]["sources"][0]["ids"],
                {"doi": ids},
            )


class ListTests(unittest.TestCase):
    def test_every_form_of_a_list(self):
        entries = [
            "Doe J. Aspirin and stroke. Lancet 2001.",
            "Roe A, Poe B. Bleeding. BMJ 2002.",
            "Lee C. Cancer. NEJM 2003.",
            "Kim D. Doses. JAMA 2004.",
        ]
        body = "It lowers the risk [1]. It bleeds [2]. It is rare [3]. It is enough [4]."
        for heading in (
            "References",
            "7 References",
            "REFERENCES:",
            "References and Notes",
            "Список литературы",
            "Литература",
            "Список використаних джерел",
        ):
            for form in ("[%d] %s", "%d. %s", "(%d) %s", "%d %s", "%d) %s"):
                text = "\n".join([body, "", heading] + [form % (i + 1, e) for i, e in enumerate(entries)])
                self.assertEqual(names(text), ["Doe", "Roe", "Lee", "Kim"], (heading, form))
        # no heading
        self.assertEqual(
            names("\n".join([body, ""] + [f"[{i + 1}] {e}" for i, e in enumerate(entries)])),
            ["Doe", "Roe", "Lee", "Kim"],
        )
        folded = (
            body + "\n\nReferences\n1. Doe J. Aspirin\nand stroke. Lancet 2001.\n2. Roe A, Poe B. Bleeding.\nBMJ "
            "2002.\n3. Lee C. Cancer. NEJM 2003.\n4. Kim D. Doses. JAMA 2004."
        )
        self.assertEqual(read(folded)[1]["sources"][0]["text"], entries[0])

    def test_what_follows_the_list_is_the_text_again(self):
        _, parsed = read(
            "It holds [1]." + NUMBERED + "\n\nFigure legends\nFigure 1. The risk by year, as in [2] and [3]."
        )
        self.assertEqual((len(parsed["sources"]), len(parsed["cites"])), (20, 3))
        self.assertEqual([p["cites"] for p in parsed["phrases"]][-1], [1, 2])

    def test_a_section_called_notes(self):
        """Right before the list it is a part of the text, unless notes with numbers stand in it."""
        self.assertEqual(
            names("It holds [1].\n\nNotes\nThe towns were asked by Roe et al. [17].\n" + NUMBERED.strip()),
            ["Author1", "Author17"],
        )

    def test_a_page_at_the_beginning_of_a_line(self):
        """In a list without numbers "239." is the page on which a work stands, and begins no entry."""
        listed = [
            "Berg, A., & Abs, P. (2010). A swarm for the best low tensors. J Test, 17(1),",
            ">239. doi:10.1000/a",
            "Doe, J. (2014). Medians and means in curved spaces. J Test, 24(3),",
            ">13. https://doi.org/10.1000/b",
            "Moor, P. (2009). Glass. J Test, 3, 1-9.",
        ]
        pdf = make_pdf(
            [
                [
                    *column(["It helps (Doe, 2014), as was known (Berg & Abs, 2010; Moor, 2009)."], 54, 700),
                    (54, 630, 12, "References"),
                    *column(listed, 54, 600),
                ]
            ]
        )
        _, parsed = read("", "m.pdf", pdf)
        self.assertEqual(
            [(one["text"].split(",")[0], one["ids"].get("doi", ""), one["label"]) for one in parsed["sources"]],
            [("Berg", "10.1000/a", ""), ("Doe", "10.1000/b", ""), ("Moor", "", "")],
        )
        self.assertEqual(names("", name="m.pdf", data=pdf), ["Doe", "Berg", "Moor"])

    def test_a_line_that_is_drawn_for_the_same_authors(self):
        """Mathematicians draw it, so that the file has no letter there, and the entry begins with the comma behind it:
        it stands for all the authors of the entry before, or, where others are named with them, for one of them."""
        listed = [
            "Ann Roe, Bo Lee, and Cy Fox, Barley of the north, I: The acid soils, J. Ponds 5 (2010), no. 1, 1\u20139.",
            ", Barley of the north, II: The other soils, J. Ponds 6 (2011), no. 2, 3\u20138.",
            ", Oats, moss and hay, Kites 7 (2012), 1\u20132.",
            "Petty, Dan and Eve Hill, \u201cWalking after a stroke in the towns,\u201d Lancet, 1983, 10, 135\u2013146.",
            "and Ida Jones, \u201cSleep after a stroke in the towns,\u201d Lancet, 1984, 11, 1\u20139.",
            "and , \u201cRivers and the people of the towns,\u201d Lancet, 1985, 12, 3\u20138.",
        ]
        parsed = read(
            "Barley grows [1].\n\nReferences\n\n" + "\n".join(f"[{n}] {one}" for n, one in enumerate(listed, 1))
        )[1]
        self.assertEqual(
            [
                one["text"].partition(before)[0]
                for one, before in zip(parsed["sources"], ("Barley", "Barley", "Oats", "\u201c", "\u201c", "\u201c"))
            ],
            ["Ann Roe, Bo Lee, and Cy Fox, "] * 3
            + ["Petty, Dan and Eve Hill, ", "Petty, Dan and Ida Jones, ", "Petty, Dan and Ida Jones, "],
        )

    def test_a_dash_for_the_same_authors(self):
        """ "———. 2017b." has the authors of the entry before; without them "Abs 2018" would lead to somebody else, or
        nowhere."""
        listed = [
            "Abs, Mia, and others. 2017a. \u201cLow tensors.\u201d J Test 5: 1-9.",
            "\u2014\u2014\u2014. 2017b. \u201cHigh tensors.\u201d J Test 6: 1-9.",
            "\u2014\u2014\u2014. 2018. \u201cA store of tensors.\u201d J Test 7: 1-9.",
            "Berg, Paul. 2016. \u201cSwarms.\u201d J Test 4: 1-9.",
            "---. 2019. \u201cMore swarms.\u201d J Test 8: 1-9.",
            "Doe, J., and A. Roe, 2000: Glass. J. Test, 1, 2-3.",
            "\u2014, and K. Poe, 2001: More glass. J. Test, 2, 3-4.",
            "\u2014\u2014, 2003: Less glass. J. Test, 3, 4-5.",
        ]
        body = (
            "It holds (Abs and others 2017b). It is so (Abs and others 2018). They swarm (Berg 2019). It breaks (Doe "
            "and Poe 2001). It melts (Doe 2003)."
        )
        want = [
            "Abs, Mia, and others. 2017b. \u201cHigh tensors.\u201d J Test 6: 1-9.",
            "Abs, Mia, and others. 2018. \u201cA store of tensors.\u201d J Test 7: 1-9.",
            "Berg, Paul. 2019. \u201cMore swarms.\u201d J Test 8: 1-9.",
            "Doe, and K. Poe, 2001: More glass. J. Test, 2, 3-4.",
            "Doe, 2003: Less glass. J. Test, 3, 4-5.",
        ]
        lines = body.replace(". They", ".|They").split("|")
        pdf = make_pdf([[*column(lines, 54, 700), (54, 630, 12, "References"), *column(listed, 54, 600)]])
        for name, data in (
            ("m.txt", "\n\n".join([body, "References", *listed]).encode("utf-8")),
            ("m.docx", docx("".join(map(paragraph, [body, "References", *listed])))),
            ("m.pdf", pdf),
        ):
            _, parsed = read("", name, data)
            self.assertEqual(
                [[parsed["sources"][n]["text"] for n in cite["found"]] for cite in parsed["cites"]],
                [[one] for one in want],
                name,
            )
        wide = [
            "Abs, Mia, and others. 2017a. \u201cLow tensors and their many different uses.\u201d J Test 5: 1-9.",
            "\u2014\u2014\u2014. 2017b. \u201cHigh tensors and the very many different uses of them.\u201d J "
            "Test 6: 1.",
            "\u2014\u2014\u2014. 2018. \u201cA store of tensors, and what else a store of such things is.\u201d "
            "J Test 7.",
            "Berg, Paul. 2016. \u201cSwarms of tensors, and what they are used for in the north.\u201d J Test 4: 1.",
        ]
        # no line ends short
        _, parsed = read(
            "",
            "m.pdf",
            make_pdf(
                [
                    [
                        *column(["It holds (Abs and others 2017b)."], 54, 700),
                        (54, 630, 12, "References"),
                        *column(wide, 54, 600),
                    ]
                ]
            ),
        )
        self.assertEqual(
            [one["text"].split(" \u201c")[0] for one in parsed["sources"]],
            [
                "Abs, Mia, and others. 2017a.",
                "Abs, Mia, and others. 2017b.",
                "Abs, Mia, and others. 2018.",
                "Berg, Paul. 2016.",
            ],
        )
        _, parsed = read(
            "\n\n".join(
                [
                    "It is so (Doe 2004).",
                    "References",
                    "\u2014 Doe, K. 2004. A bullet. J Test, 2, 3-4.",
                    "\u2014 Roe, P. 2005. Another one. J Test, 3, 4-5.",
                ]
            )
        )
        self.assertEqual([one["text"][:7] for one in parsed["sources"]], ["\u2014 Doe, ", "\u2014 Roe, "])


class PhraseTests(unittest.TestCase):
    def test_sentences(self):
        """A shortened word and an initial end no sentence; a citation after the full stop belongs to the sentence
        before it."""
        text = (
            "George W. Bush was there [1]. It is so (Fig. 2).[2] The next one is here. See p. 15 of ref. 3 for "
            "more. As was shown. [4] says the same. "
            "By Dr. Smith et al. (2020) it was seen. По данным И. И. Иванова (см. рис. 2) это так."
        )
        reading, parsed = read(text + NUMBERED)
        self.assertEqual(
            [reading.text[slice(*p["at"])] for p in parsed["phrases"]],
            [
                "George W. Bush was there [1].",
                "It is so (Fig. 2).[2]",
                "The next one is here.",
                "See p. 15 of ref. 3 for more.",
                "As was shown.",
                "[4] says the same.",
                "By Dr. Smith et al. (2020) it was seen.",
                "По данным И. И. Иванова (см. рис. 2) это так.",
            ],
        )
        self.assertEqual([len(p["cites"]) for p in parsed["phrases"]], [1, 1, 0, 1, 0, 1, 1, 0])
        for whole in (
            "It was seen in crystals (T. Schirmer, private communication) and later.",
            "The gene (accession no. AI979399) was bought.",
        ):
            self.assertEqual(len(read(whole)[1]["phrases"]), 1, whole)

    def test_points_of_a_list(self):
        reading, parsed = read(
            "Walls stop the light [1]. \u2022 holes let it through [2] \u2022 nobody knows why." + NUMBERED
        )
        self.assertEqual(
            [(reading.text[slice(*p["at"])], len(p["cites"])) for p in parsed["phrases"]],
            [("Walls stop the light [1].", 1), ("\u2022 holes let it through [2]", 1), ("\u2022 nobody knows why.", 0)],
        )

    def test_the_words_that_are_looked_for(self):
        reading, parsed = read("Aspirin lowers [1], as Smith et al. (2020) say, the risk of stroke [2, 3]." + NUMBERED)
        self.assertEqual(
            citations.claim_of(reading.text, parsed, parsed["phrases"][0]),
            "Aspirin lowers, as say, the risk of stroke.",
        )

    def test_a_highlight_covers_the_phrase_and_nothing_else(self):
        pdf = make_pdf(
            [
                column(
                    [
                        "Aspirin lowers the risk of stroke [1]. Bleeding is more com-",
                        "mon with it [2]. We followed adults.",
                    ],
                    54,
                    700,
                )
            ]
        )
        reading, parsed = read("", "m.pdf", pdf)
        self.assertEqual([reading.rectangles(*p["at"])[0][0] for p in parsed["phrases"]], [0, 0, 0])
        self.assertEqual([len(reading.rectangles(*p["at"])) for p in parsed["phrases"]], [1, 2, 1])
        self.assertTrue(run("x").startswith("<w:r>"))


class LongTests(unittest.TestCase):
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
