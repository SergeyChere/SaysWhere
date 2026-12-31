# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Any file, read."""

from __future__ import annotations

from .book import about, is_book
from .formats import FORMATS, Pdf
from .pdf import first_page
from .reading import MAX_TEXT, DocumentError, Reading


def read(name: str, data: bytes) -> Reading:
    """`name`: what the person calls the file, for the words of an error."""
    kind = next((one for one in FORMATS if one.knows(data)), None)
    if kind is None:
        raise DocumentError(f"{name}: neither a PDF, a DOCX nor text")
    reading = kind.read(data)
    if not reading.text.strip():
        raise DocumentError(f"{name}: no text in it (a scan of pages is a picture, not text)")
    if len(reading.text) > MAX_TEXT:
        raise DocumentError(f"{name}: {len(reading.text):,} characters; the most is {MAX_TEXT:,}")
    return reading


def front(data: bytes) -> str:
    """Where a file says which work it is, beside its text: what stands on the first page of a PDF, the margin as well,
    and what an EPUB says of itself; "" for other files."""
    if is_book(data):
        return " ".join(about(data))
    return first_page(data) if Pdf.knows(data) else ""
