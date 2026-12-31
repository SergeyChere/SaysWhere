# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The characters of a page as PDFium has them."""

from __future__ import annotations

import ctypes
import math
import unicodedata
from collections.abc import Iterator
from typing import NamedTuple

# LaTeX's fonts that are pictures of letters do not say what they are: ligatures, dashes and quotes
LATEX = dict(
    zip(
        [*range(0x0B, 0x10), *range(0x1B, 0x20), *range(0x10, 0x17)],
        "\ufb00\ufb01\ufb02\ufb03\ufb04" * 2 + "\u201c\u201d\u201e\u00ab\u00bb\u2013\u2014",
    )
)
# of Word's font of symbols
SYMBOLS = {0xF000 + code: chr(code) for code in range(0x21, 0x7F) if not chr(code).isalpha()}
# the raised and lowered digits of Cambria Math, which Word calls letters of Oriya
SMALL = {0x0B34 + n: sign for n, sign in enumerate("0123456789+\u2212=()")}
ORIYA = range(0x0B05, 0x0B34)


class Glyph(NamedTuple):
    """A character and where it stands, in points; it has no size if PDFium has put it there, a space or a break."""

    text: str
    size: float | None = None
    base: float = 0.0
    left: float = 0.0
    right: float = 0.0


class Glyphs:
    """Goes through the characters of a page, those that are set sideways left out."""

    def __init__(self, textpage, raw):
        self.textpage, self.raw = textpage, raw
        self.count = raw.FPDFText_CountChars(textpage)
        self.matrix = raw.FS_MATRIX()
        self.x, self.y, self.left, self.right, self.bottom, self.top = (ctypes.c_double() for _ in range(6))

    def __iter__(self) -> Iterator[Glyph]:
        i = 0
        while i < self.count:
            code, halves = self._code(i)
            character = chr(code) if not 0xD800 <= code < 0xE000 else "\ufffd"
            if self.raw.FPDFText_IsGenerated(self.textpage, i) == 1:
                yield Glyph(character)
            elif (size := self._size(i)) is not None:
                yield self._glyph(i, self._named(code, character), size)
            i += halves

    def _code(self, i: int) -> tuple[int, int]:
        """The number of a character, and how many of PDFium's it is: a letter of mathematics or an emoji, beyond
        Unicode's first plane, comes in two halves."""
        code = self._unicode(i)
        if 0xD800 <= code < 0xDC00 and i + 1 < self.count and 0xDC00 <= (low := self._unicode(i + 1)) < 0xE000:
            return 0x10000 + ((code - 0xD800) << 10) + low - 0xDC00, 2
        return code, 1

    def _unicode(self, i: int) -> int:
        return self.raw.FPDFText_GetUnicode(self.textpage, i)

    def _named(self, code: int, character: str) -> str:
        """The character that is meant where the file does not name it, or names another one."""
        if code != 2 and unicodedata.category(character) in ("Cc", "Co"):
            return LATEX.get(code) or SYMBOLS.get(code) or " "
        if code in SMALL and not any(self._unicode(n) in ORIYA for n in range(self.count)):
            return SMALL[code]
        return character

    def _size(self, i: int) -> float | None:
        """How high a character is; None if it is set sideways: a stamp in the margin, a table turned round."""
        size, matrix = self.raw.FPDFText_GetFontSize(self.textpage, i), self.matrix
        if self.raw.FPDFText_GetMatrix(self.textpage, i, ctypes.byref(matrix)):
            if abs(matrix.b) > 0.1 * math.hypot(matrix.a, matrix.b):
                return None
            size *= math.hypot(matrix.c, matrix.d) or 1.0
        return size

    def _glyph(self, i: int, character: str, size: float) -> Glyph:
        self.raw.FPDFText_GetCharOrigin(self.textpage, i, ctypes.byref(self.x), ctypes.byref(self.y))
        box = map(ctypes.byref, (self.left, self.right, self.bottom, self.top))
        self.raw.FPDFText_GetCharBox(self.textpage, i, *box)
        return Glyph(character, size, self.y.value, self.left.value, self.right.value)
