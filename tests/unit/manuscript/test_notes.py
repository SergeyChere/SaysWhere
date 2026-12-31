# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Footnotes and endnotes that cite."""

import unittest

from tests.support.files import column, docx, make_pdf, paragraph
from tests.support.manuscripts import NAMED, found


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


if __name__ == "__main__":
    unittest.main()
