# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Files of other kinds: text in two encodings, Word on the web, and what is refused."""

import io
import threading
import time
import unittest
import zipfile
from unittest import mock

from sayswhere import files
from sayswhere.files.pdf.lines import page_lines
from tests.support.files import W, docx, make_pdf, paragraph
from tests.support.manuscripts import ARTICLE


class OpeningTests(unittest.TestCase):
    def test_text(self):
        self.assertEqual(
            files.read("a.txt", "\ufeffParis is a city.\r\nSo is Kyiv.".encode("utf-8")).text,
            "Paris is a city.\nSo is Kyiv.",
        )
        cyrillic = "Київ є столицею України."
        self.assertEqual(files.read("a.txt", cyrillic.encode("cp1251")).text, cyrillic)
        self.assertEqual(
            files.read("a.txt", "A caf\ufb01 of \ufb01ne co\ufb00ee.\u00b9\u00b2 On 5 cm\u00b2.".encode("utf-8")).text,
            "A caffi of fine coffee.[12] On 5 cm^2.",
        )  # a ligature is its letters
        self.assertEqual(
            files.read(
                "a.txt", "There are 8\u207f of them, 10\u207b\u2079 of all, as is known.\u2079".encode("utf-8")
            ).text,
            "There are 8^n of them, 10^-9 of all, as is known.[9]",
        )
        self.assertEqual(
            files.read("a.docx", docx(paragraph("There are 8\u207f, 10\u207b\u2079 of all.\u2079"))).text,
            "There are 8^n, 10^-9 of all.[9]",
        )

        # as LibreOffice writes it
        def higher(text):
            return f'<w:r><w:rPr><w:position w:val="8"/><w:sz w:val="19"/></w:rPr><w:t>{text}</w:t></w:r>'

        self.assertEqual(
            files.read(
                "a.docx", docx(paragraph("There are 10", higher("5"), " cells, as is known.", higher("2")))
            ).text,
            "There are 10^5 cells, as is known.[2]",
        )

    def test_what_stands_in_the_margin_of_the_first_page(self):
        """It is no part of the text, but there arXiv says which paper it is."""
        stamp = "arXiv:2601.01234v2 [physics.pop-ph] 5 Jan 2026"
        said = "Boats of glass sink in the first night."
        data = make_pdf([[(72, 700, 12, said), (30, 200, 14, f"|{stamp}")], [(72, 700, 12, "Nobody knows why.")]])
        self.assertEqual(files.read("boats.pdf", data).text, f"{said}\n\nNobody knows why.")
        front = files.front(data)
        self.assertEqual([one in front for one in (said, stamp, "Nobody")], [True, True, False])
        self.assertEqual(files.front(said.encode()), "")

    def test_word_on_the_web(self):
        """It names its parts document2.xml and footnotes2.xml, and says so in the file."""
        whole = docx(
            paragraph("It helps.", '<w:r><w:footnoteReference w:id="2"/></w:r>'),
            footnotes=f'<w:footnote w:id="2">{paragraph("Smith A. Aspirin. Lancet 2001;1:1.")}</w:footnote>',
        )
        kind, moved = "http://schemas.openxmlformats.org/officeDocument/2006/relationships", io.BytesIO()
        with zipfile.ZipFile(io.BytesIO(whole)) as old, zipfile.ZipFile(moved, "w") as new:
            new.writestr(
                "_rels/.rels",
                f'<Relationships><Relationship Type="{kind}/officeDocument" Target="/word/document2.xml" Id="r1"/></Relationships>',
            )
            new.writestr(
                "word/_rels/document2.xml.rels",
                f'<Relationships><Relationship Type="{kind}/footnotes" Target="footnotes2.xml" Id="r1"/></Relationships>',
            )
            for part in ("document", "footnotes"):
                new.writestr(f"word/{part}2.xml", old.read(f"word/{part}.xml"))
        reading = files.read("a.docx", moved.getvalue())
        self.assertEqual(reading.text, files.read("a.docx", whole).text)
        self.assertIn("Smith A. Aspirin.", reading.text)

    def test_a_long_file_keeps_nobody_waiting(self):
        """While a source of many pages is read, the window still gets the pictures of the manuscript."""
        real, long = (
            page_lines,
            make_pdf([[(72, 720, 10.0, f"This is page {n} of a long book.")] for n in range(60)]),
        )
        with mock.patch("sayswhere.files.pdf.document.page_lines", lambda *more: time.sleep(0.02) or real(*more)):
            reading = threading.Thread(target=files.read, args=("long.pdf", long))
            reading.start()
            time.sleep(0.1)
            files.picture(ARTICLE, 0, 100)
            self.assertTrue(reading.is_alive())
            reading.join()

    def test_what_is_refused(self):
        for name, data, why in (
            ("empty.txt", b"  \n", "no text"),
            ("picture.bin", b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR", "neither"),
            ("broken.pdf", b"%PDF-1.4\nnothing of a PDF follows", "not a PDF"),
            ("other.docx", b"PK\x03\x04 not a zip at all", "not a DOCX"),
            ("blank.pdf", make_pdf([[]]), "no text"),
        ):
            with self.assertRaisesRegex(files.DocumentError, why, msg=name):
                files.read(name, data)
        other = io.BytesIO()
        with zipfile.ZipFile(other, "w") as archive:
            archive.writestr("mimetype", "something else")
        with self.assertRaisesRegex(files.DocumentError, "not a DOCX"):
            files.read("other.zip", other.getvalue())
        self.assertIn("wordprocessingml", W)


if __name__ == "__main__":
    unittest.main()
