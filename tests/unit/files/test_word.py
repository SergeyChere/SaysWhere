# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""A DOCX: its text, lists, tables and notes, and the fields of reference managers."""

import base64
import json
import unittest

from sayswhere import files
from tests.support.files import docx, field, paragraph, run
from tests.support.manuscripts import cited


class WordTests(unittest.TestCase):
    def test_text(self):
        body = (
            paragraph("Soul Food was directed by George Tillman Jr.", run("3,4", True), " It drew on ", "his family.")
            + paragraph("The 19", run("th", True), " century.", "<w:r><w:tab/><w:t>After a tab.</w:t></w:r>")
            + paragraph(
                "A board of 10",
                run("9", True),
                " squares, of side n",
                run("2", True),
                ", at 10",
                run("\u22129", True),
                " a step.\u00b2",
            )
        )
        reading = files.read("a.docx", docx(body))
        self.assertEqual(
            reading.text,
            "Soul Food was directed by George Tillman Jr.[3,4] It drew on his family.\n"
            "The 19th century.\tAfter a tab.\nA board of 10^9 squares, of side n^2, at 10^-9 a step.[2]",
        )
        self.assertEqual([reading.text[a:b] for a, b in reading.raised], ["[3,4]", "[2]"])

    def test_a_list_whose_numbers_word_counts(self):
        entries = [
            "Doe J. Aspirin and stroke. A trial in 2001.",
            "Roe A, Poe B. Bleeding. A trial in 2002.",
            "Lee C. Cancer. A trial in 2003.",
        ]
        in_list = '<w:numPr><w:ilvl w:val="0"/><w:numId w:val="%d"/></w:numPr>'
        numbering = "".join(
            f'<w:abstractNum w:abstractNumId="{i}"><w:lvl w:ilvl="0"><w:start w:val="1"/><w:numFmt w:val="{form}"/></w:lvl>'
            f"</w:abstractNum>"
            for i, form in ((0, "decimal"), (1, "bullet"))
        )
        numbering += "".join(f'<w:num w:numId="{i + 1}"><w:abstractNumId w:val="{i}"/></w:num>' for i in (0, 1))
        styles = f'<w:style w:type="paragraph" w:styleId="Source"><w:pPr>{in_list % 1}</w:pPr></w:style>'
        start = paragraph("Aspirin lowers the risk [1]. Bleeding is more common [2, 3].") + paragraph("References")
        for properties in (in_list % 1, '<w:pStyle w:val="Source"/>'):
            data = docx(
                start + "".join(paragraph(entry, properties=properties) for entry in entries),
                numbering=numbering,
                styles=styles,
            )
            self.assertEqual([found for _, found in cited("m.docx", data)], [["Doe"], ["Roe", "Lee"]], properties)
        bullets = docx(
            paragraph("One.", properties=in_list % 1)
            + paragraph("References")
            + paragraph("Doe J. 2001.", properties=in_list % 2),
            numbering=numbering,
        )
        self.assertEqual(files.read("m.docx", bullets).text, "One.\nReferences\nDoe J. 2001.")

    def test_a_table(self):
        def cell(*inside):
            return "<w:tc>" + "".join(paragraph(one) for one in inside) + "</w:tc>"

        rows = [["Work", "Patients"], ["Peto [1]", "Twelve towns"], ["Doe [2]", "Older patients"]]
        body = (
            paragraph("Before the table.")
            + "<w:tbl>"
            + "".join("<w:tr>" + "".join(cell(one) for one in row) + "</w:tr>" for row in rows[:2])
            + "<w:tr>"
            + cell("Doe [2]")
            + cell("Older patients", "in two towns")
            + "</w:tr></w:tbl>"
            + paragraph("After it.")
        )
        reading = files.read("a.docx", docx(body))
        self.assertEqual(
            reading.text,
            "Before the table.\nWork | Patients\nPeto [1] | Twelve towns\nDoe [2] "
            "| Older patients in two towns\nAfter it.",
        )
        self.assertEqual(
            [(reading.text[a:b], said) for a, (b, said) in reading.rows.items()],
            [
                ("Work | Patients", ""),
                ("Peto [1] | Twelve towns", "Work | Patients"),
                ("Doe [2] | Older patients in two towns", "Work | Patients"),
            ],
        )
        frame = files.read("a.docx", docx("<w:tbl><w:tr>" + cell("A box around text.") + "</w:tr></w:tbl>"))
        self.assertEqual((frame.text, frame.rows), ("A box around text.", {}))

    def test_notes(self):
        mark = '<w:r><w:%sReference w:id="%d"/></w:r>'
        notes = (
            '<w:footnote w:id="0"/><w:footnote w:id="2">'
            + paragraph("<w:r><w:footnoteRef/></w:r>", " Doe J. Aspirin and stroke. Lancet 2001.")
            + "</w:footnote>"
        )
        end = '<w:endnote w:id="5">' + paragraph("Roe A. Bleeding.") + paragraph("BMJ 2002.") + "</w:endnote>"
        reading = files.read(
            "m.docx",
            docx(
                paragraph("It lowers the risk.", mark % ("footnote", 2), " It bleeds.", mark % ("endnote", 5)),
                footnotes=notes,
                endnotes=end,
            ),
        )
        self.assertEqual(reading.text[: reading.end], "It lowers the risk.[1] It bleeds.[1]")
        self.assertEqual(
            [(reading.text[a:b], reading.text[slice(*reading.notes[n][:2])].strip()) for a, b, n in reading.marks],
            [("[1]", "Doe J. Aspirin and stroke. Lancet 2001."), ("[1]", "Roe A. Bleeding. BMJ 2002.")],
        )

    def test_what_reference_managers_write(self):
        """Zotero, Mendeley (its fields and its newer boxes) and EndNote (its record in the field, or packed beside
        it)."""
        item = {
            "itemData": {
                "title": "Aspirin <i>and</i> stroke",
                "author": [{"family": "Doe", "given": "Jane"}],
                "issued": {"date-parts": [["2001", 5]]},
                "container-title": "Lancet",
                "volume": 5,
                "page": "1-9",
                "DOI": "10.1000/ONE",
            },
            "locator": "7",
        }
        zotero = "ADDIN ZOTERO_ITEM CSL_CITATION " + json.dumps({"citationItems": [item]})
        record = (
            "<EndNote><Cite><Pages>7</Pages><record><contributors><authors><author>Doe, "
            "Jane</author></authors></contributors><titles><title>"
            "<style>Aspirin and stroke</style></title><secondary-title>Lancet</secondary-title></titles><pages>1-"
            "9</pages><volume>5</volume>"
            "<dates><year>2001</year></dates><electronic-resource-num>10.1000/one</electronic-resource-num></reco"
            "rd></Cite></EndNote>"
        )
        packed = base64.b64encode(record.encode()).decode()
        nested = (
            '<w:r><w:fldChar w:fldCharType="begin"/></w:r><w:r><w:instrText> ADDIN EN.CITE </w:instrText></w:r>'
            f'<w:r><w:fldChar w:fldCharType="begin"><w:fldData>{packed[:50]}\n{packed[50:]}</w:fldData></w:fldChar></w:r>'
            '<w:r><w:instrText> ADDIN EN.CITE.DATA </w:instrText></w:r><w:r><w:fldChar w:fldCharType="end"/></w:r>'
            '<w:r><w:fldChar w:fldCharType="separate"/></w:r>'
            + run("(Doe, 2001)")
            + '<w:r><w:fldChar w:fldCharType="end"/></w:r>'
        )
        box = (
            '<w:sdt><w:sdtPr><w:tag w:val="MENDELEY_CITATION_v3_'
            + base64.b64encode(json.dumps({"citationItems": [item]}).encode()).decode()
            + '"/></w:sdtPr><w:sdtContent>'
            + run("(Doe, 2001)")
            + "</w:sdtContent></w:sdt>"
        )
        for name, inside in {
            "Zotero": field(zotero, "(Doe, 2001)"),
            "Mendeley": field("ADDIN CSL_CITATION " + json.dumps({"citationItems": [item]}), "(Doe, 2001)"),
            "Mendeley's box": box,
            "EndNote": field(" ADDIN EN.CITE " + record, "(Doe, 2001)"),
            "EndNote, packed": nested,
        }.items():
            reading = files.read("m.docx", docx(paragraph("It lowers the risk ", inside, ".")))
            self.assertEqual(reading.text, "It lowers the risk (Doe, 2001).", name)
            ((a, b, sources),) = reading.links
            self.assertEqual((reading.text[a:b], len(sources)), ("(Doe, 2001)", 1), name)
            self.assertEqual(
                {k: sources[0][k] for k in ("title", "year", "doi", "page")},
                {"title": "Aspirin and stroke", "year": "2001", "doi": "10.1000/one", "page": "7"},
                name,
            )
            self.assertRegex(
                sources[0]["text"],
                r"^Doe,? J\w*\. Aspirin and stroke\. Lancet\. 2001;5:1-9\. doi:10\.1000/one\.$",
                name,
            )
        broken = files.read(
            "m.docx",
            docx(paragraph("It lowers the risk ", field("ADDIN ZOTERO_ITEM CSL_CITATION {broken", "(Doe, 2001)"), ".")),
        )
        self.assertEqual((broken.text, broken.links), ("It lowers the risk (Doe, 2001).", []))

    def test_the_list_that_a_reference_manager_wrote_and_an_address(self):
        listed = (
            '<w:r><w:fldChar w:fldCharType="begin"/></w:r><w:r><w:instrText>ADDIN ZOTERO_BIBL {} '
            "CSL_BIBLIOGRAPHY</w:instrText></w:r>"
            '<w:r><w:fldChar w:fldCharType="separate"/></w:r>'
        )
        body = (
            paragraph(
                "It lowers the risk (Doe, 2001). It is on ",
                f'<w:hyperlink xmlns:r="x" r:id="a">{run("this page")}</w:hyperlink>'.replace('xmlns:r="x" ', ""),
                ".",
            )
            + paragraph(listed, "Doe J. Aspirin and stroke. Lancet 2001.")
            + paragraph("Roe A. Bleeding. BMJ 2002.", '<w:r><w:fldChar w:fldCharType="end"/></w:r>')
        )
        data = docx(body, rels='<Relationship Id="a" Target="https://example.org/a"/>')
        reading = files.read("m.docx", data)
        self.assertEqual(
            reading.text[slice(*reading.listed)], "Doe J. Aspirin and stroke. Lancet 2001.\nRoe A. Bleeding. BMJ 2002."
        )
        self.assertEqual(
            [(reading.text[a:b], what) for a, b, what in reading.links], [("this page", "https://example.org/a")]
        )
        self.assertEqual([found for _, found in cited("m.docx", data)], [["Doe"], ["htt"]])


if __name__ == "__main__":
    unittest.main()
