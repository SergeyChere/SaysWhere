# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Books as EPUB files: their text, and the pages of the printed book."""

import unittest

from sayswhere import files
from sayswhere.files.book import read_book
from tests.support.files import docx, epub, paragraph

CHAPTERS = [
    '<h1 id="p7">Boats of glass</h1><p>They sink in the first night, <span id="p8">8</span> and nobody weeps.</p>',
    '<p>The ducks sleep.</p><div id="p9"/><p id="note">Then the ice comes.<sup><a href="#n1">1</a></sup></p>',
]
NAV = (
    '<nav epub:type="toc"><a href="text/1%20one.xhtml">Boats</a></nav><nav epub:type="page-list"><ol>'
    '<li><a href="text/1%20one.xhtml#p7">7</a></li><li><a href="text/1%20one.xhtml#p8">Page 8</a></li>'
    '<li><a href="text/2%20one.xhtml#p9">9</a></li></ol></nav>'
)
NCX = "<pageList>{}</pageList>".format(
    "".join(
        f'<pageTarget value="{n}"><navLabel><text>{n}</text></navLabel><content src="text/{part}%20one.xhtml#p{n}"/></pageTarget>'
        for n, part in ((7, 1), (8, 1), (9, 2))
    )
)


class BookTests(unittest.TestCase):
    def test_the_text_of_a_book(self):
        """The chapters in their order, whatever the order in which they are packed."""
        book = read_book(epub(CHAPTERS))
        said = " ".join(book.text.replace("\ue002", "").split())
        self.assertEqual(
            said,
            "Boats of glass They sink in the first night, 8 and nobody weeps. The ducks sleep. Then the ice comes.",
        )
        self.assertEqual((book.pages, book.numbers), ([], []))

    def test_the_pages_of_the_printed_book(self):
        """A page begins where the list of pages says, in the middle of a sentence as well. The number that stands there
        is no word of the book."""
        for lists in (NAV, NCX):
            book = read_book(epub(CHAPTERS, lists))
            self.assertEqual((book.numbers, len(book.pages)), (["7", "8", "9"], len(book.text)))
            self.assertNotIn("8", book.text)
            for said, page in (("Boats", 0), ("night", 0), ("nobody", 1), ("ducks", 1), ("ice", 2)):
                self.assertEqual(book.pages[book.text.index(said)], page, said)

    def test_a_list_that_cannot_be_read(self):
        book = read_book(epub(CHAPTERS, "<nav epub:type='page-list'>&nbsp;</nav>"))
        self.assertEqual((book.numbers, "ducks" in book.text), ([], True))

    def test_what_a_book_says_of_itself(self):
        said = "<dc:title>Boats of glass</dc:title><dc:creator>Mira Lindqvist</dc:creator>"
        data = epub(CHAPTERS, about=f"{said}<dc:identifier>doi:10.1000/boats</dc:identifier>")
        self.assertEqual(files.about(data), ("Mira Lindqvist. Boats of glass", "doi:10.1000/boats"))
        self.assertEqual(files.front(data), "Mira Lindqvist. Boats of glass doi:10.1000/boats")

    def test_a_protected_book(self):
        """It is not opened by force. A book whose fonts are scrambled may be read by everybody."""
        self.assertIn("ducks", read_book(epub(CHAPTERS, locked="OPS/fonts/one.otf")).text)
        with self.assertRaisesRegex(files.DocumentError, "protected"):
            read_book(epub(CHAPTERS, locked="OPS/text/2%20one.xhtml"))

    def test_what_is_no_book(self):
        self.assertFalse(files.is_book(docx(paragraph("Boats of glass"))))
        for broken in (b"PK\x03\x04 META-INF/container.xml", epub(CHAPTERS).replace(b"rootfile ", b"rootfall ")):
            with self.assertRaisesRegex(files.DocumentError, "not an EPUB that can be read"):
                read_book(broken)


if __name__ == "__main__":
    unittest.main()
