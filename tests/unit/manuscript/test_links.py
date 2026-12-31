# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""What a file itself says of its citations: links of a PDF, fields of Word, tables."""

import json
import unittest

from sayswhere import files, manuscript
from tests.support.files import column, docx, field, make_pdf, paragraph
from tests.support.manuscripts import NUMBERED, found, names, read


class LinkTests(unittest.TestCase):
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
        plain = files.read("m.pdf", make_pdf(pages))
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
            plain, links = files.read("m.pdf", make_pdf([page])), []
            for word, y in zip(
                words, {"R": (528, 576, 614, 504), "2": (528, 504, 576), "4": (528, 576, 614, 504)}[words[0][0]]
            ):
                at = plain.text.index(word)
                ((_, left, top, right, bottom),) = plain.rectangles(at, at + len(word))
                links.append((0, (left * 612, (1 - bottom) * 792, right * 612, (1 - top) * 792), (0, 54, y)))
            reading, parsed = read("", "m.pdf", make_pdf([page], links=links))
            self.assertEqual(
                [one["text"] for one in parsed["sources"]], [one["text"] for one in manuscript.parse(plain)["sources"]]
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
            (manuscript.claim_of(reading.text, parsed, p), [n for c in p["cites"] for n in parsed["cites"][c]["found"]])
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


if __name__ == "__main__":
    unittest.main()
