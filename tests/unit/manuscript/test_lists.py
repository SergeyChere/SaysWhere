# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Lists of references: every form of them, two in one manuscript, and a list without a heading."""

import unittest

from tests.support.files import column, docx, make_pdf, paragraph
from tests.support.manuscripts import BEHIND, BOATS, NUMBERED, names, read


class ListTests(unittest.TestCase):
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

    def test_every_form_of_a_legend(self):
        """Right behind the last entry they are the text again, and no more of it."""
        for legend in ("Figure 1.", "Fig. 1.", "Fig 1.", "Figs 1 and 2.", "Table 1.", "S1 Fig.", "S2 Table."):
            _, parsed = read("It holds [1]." + NUMBERED.rstrip() + f"\n{legend} The risk by year.")
            self.assertNotIn("risk", parsed["sources"][-1]["text"], legend)

    def test_what_stands_behind_the_list_is_no_part_of_it(self):
        """An entry goes out to the services, and the text may not: in a DOCX every paragraph is a line, and only its
        words tell that the list has ended."""
        for form in ("{}. {}", "[{}] {}", "{} {}", "{1}"):
            listed = [form.format(n, one) for n, one in enumerate(BOATS, 1)]
            for name, behind in BEHIND.items():
                lines = ["Boats sink in the first night.", "References", *listed, *behind.split("\n")]
                for file, data in (
                    ("m.docx", docx("".join(map(paragraph, lines)))),
                    ("m.txt", "\n".join(lines).encode()),
                ):
                    listed_there = [one["text"] for one in read("", file, data)[1]["sources"] if one["listed"]]
                    self.assertEqual(listed_there, BOATS, (form, name, file))

    def test_a_list_in_another_language(self):
        """It is known by its heading, and nothing that stands behind it is taken for a part of it."""
        listed = [f"{n}. {one}" for n, one in enumerate(BOATS, 1)]
        for heading, *behind in (
            ("Literaturverzeichnis", "Danksagung", "Wir danken allen Enten des Teichs für ihre Geduld."),
            ("5. Références bibliographiques", "Remerciements", "Nous remercions les canards de l'étang."),
            ("BIBLIOGRAFÍA", "Agradecimientos", "Damos las gracias a todos los patos del lago."),
            ("Kaynakça", "Teşekkür", "Göldeki bütün ördeklere teşekkür ederiz."),
            ("Použitá literatura", "Poděkování", "Děkujeme všem kachnám na rybníku."),
            ("参考文献：", "致谢", "感谢池塘里所有的鸭子。"),
            ("참고 문헌", "감사의 글", "연못의 모든 오리들에게 감사한다."),
            ("المراجع", "شكر وتقدير", "نشكر جميع البط في البركة على صبره."),
            ("संदर्भ सूची", "आभार", "हम तालाब की सभी बत्तखों के आभारी हैं।"),
        ):
            lines = ["Boats sink in the first night.", heading, *listed, *behind]
            for file, data in (("m.docx", docx("".join(map(paragraph, lines)))), ("m.txt", "\n".join(lines).encode())):
                _, parsed = read("", file, data)
                found = [one["text"] for one in parsed["sources"] if one["listed"]]
                self.assertEqual((parsed["list"], found), (True, BOATS), (heading, file))

    def test_an_entry_of_several_lines(self):
        """The last one too, where something tells that it goes on: an address, a comma, a small letter, or the lines
        of the others, which are broken as well."""
        for last, more in (
            ("4. Zoega R. Boats of paper. J Ponds 2004;7:88-91. Available from:", "https://example.org/paper"),
            ("4. Zoega R. Boats of paper. J Ponds 2004;7:88-91. https://doi.org/10.", "1000/paper"),
            ("4. Zoega R, Holm O,", "Berg P. Boats of paper. J Ponds 2004;7:88-91."),
            ("4. Zoega R. Boats of", "paper. J Ponds 2004;7:88-91."),
            ("4. Zoega R. Boats of paper.", "J Ponds 2004;7:88-91."),
        ):
            listed = [f"{n}. {one}" for n, one in enumerate(BOATS[:3], 1)]
            _, parsed = read("\n".join(["Boats sink.", "References", *listed, last, more, "Acknowledgements"]))
            self.assertEqual(parsed["sources"][-1]["text"], f"{last} {more}"[3:])
        folded = [
            "1. Lindqvist M. Glass boats on a frozen pond, and why they",
            "Sink in the first night. J Ponds 1998;3:4-9. A paper that",
            "Many have read.",
            "2. Brandt Y, Fernsby O. What the ducks have seen in winter",
            "Upon the Lake. J Ponds 2001;4:14-19. A paper that nobody",
            "Has read.",
        ]
        _, parsed = read("\n".join(["Boats sink.", "References", *folded, "The boats of the second winter"]))
        self.assertEqual(parsed["sources"][-1]["text"], " ".join(folded[3:])[3:])

    def test_what_stands_between_two_entries(self):
        """The list goes on behind it, and it is the text."""
        listed = [f"{n}. {one}" for n, one in enumerate(BOATS, 1)]
        lines = ["Boats sink [1].", "References", *listed[:2], *BEHIND["methods"].split("\n"), *listed[2:]]
        reading, parsed = read("", "m.docx", docx("".join(map(paragraph, lines))))
        self.assertEqual([one["text"] for one in parsed["sources"] if one["listed"]], BOATS)
        said = [reading.text[slice(*phrase["at"])] for phrase in parsed["phrases"]]
        self.assertIn("Forty boats were let go in 2019 on a pond of the park.", said)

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


if __name__ == "__main__":
    unittest.main()
