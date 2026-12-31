# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Any file, read."""

from __future__ import annotations

from .pdf import pdf_reading
from .plain import plain_reading
from .reading import MAX_TEXT, DocumentError, Reading
from .word import docx_reading


def read(name: str, data: bytes) -> Reading:
    """A file, read: a PDF, a DOCX, or text in UTF-8 or the encoding it seems to be in."""
    if data[:5] == b"%PDF-" or b"%PDF-" in data[:1024]:
        reading = pdf_reading(data)
    elif data[:4] == b"PK\x03\x04":
        reading = docx_reading(data)
    elif b"\x00" in data[:4096] and not data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        raise DocumentError(f"{name}: neither a PDF, a DOCX nor text")
    else:
        reading = plain_reading(data)
    if not reading.text.strip():
        raise DocumentError(f"{name}: no text in it (a scan of pages is a picture, not text)")
    if len(reading.text) > MAX_TEXT:
        raise DocumentError(f"{name}: {len(reading.text):,} characters; the most is {MAX_TEXT:,}")
    return reading
