# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The kinds of files that can be read as a manuscript or a source."""

from __future__ import annotations

from typing import Protocol

from .pdf import pdf_reading
from .plain import plain_reading
from .reading import Reading
from .word import docx_reading


class Format(Protocol):
    """A kind of files; it keeps nothing. To read a new one, write such a class and add it to FORMATS."""

    @staticmethod
    def knows(data: bytes) -> bool:
        """Whether a file is of this kind, by its first bytes."""

    @staticmethod
    def read(data: bytes) -> Reading: ...


class Pdf:
    @staticmethod
    def knows(data: bytes) -> bool:
        return b"%PDF-" in data[:1024]

    @staticmethod
    def read(data: bytes) -> Reading:
        return pdf_reading(data)


class Word:
    @staticmethod
    def knows(data: bytes) -> bool:
        return data[:4] == b"PK\x03\x04"

    @staticmethod
    def read(data: bytes) -> Reading:
        return docx_reading(data)


class Text:
    """In UTF-8, or the encoding it seems to be in."""

    @staticmethod
    def knows(data: bytes) -> bool:
        return b"\x00" not in data[:4096] or data[:2] in (b"\xff\xfe", b"\xfe\xff")

    @staticmethod
    def read(data: bytes) -> Reading:
        return plain_reading(data)


FORMATS: tuple[type[Format], ...] = (Pdf, Word, Text)
