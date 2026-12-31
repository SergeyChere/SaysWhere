# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Pictures of the pages of a PDF."""

from __future__ import annotations

import struct
import zlib

from .document import PDFIUM, opened


def picture(data: bytes, number: int, width: int) -> bytes:
    """A page of a PDF, from 0, as a PNG so many pixels wide."""
    with PDFIUM:
        pdf, _ = opened(data)
        try:
            if not 0 <= number < len(pdf):
                raise ValueError("no such page")
            page = pdf[number]
            bitmap = page.render(scale=width / max(page.get_width(), 1.0), rev_byteorder=True, prefer_bgrx=False)
            pixels, shape = bytes(bitmap.buffer), (bitmap.stride, bitmap.n_channels, bitmap.width, bitmap.height)
            page.close()
        finally:
            pdf.close()
    return _png(_rows(pixels, *shape), shape[2:], shape[1] == 1)


def _rows(pixels: bytes, stride: int, channels: int, width: int, height: int) -> bytes:
    """The rows of a picture as PNG has them, each behind a 0; of four channels the last is empty, and left out."""
    rows = [pixels[r * stride : r * stride + channels * width] for r in range(height)]
    if channels == 4:
        for r, row in enumerate(rows):
            three = bytearray(3 * width)
            three[0::3], three[1::3], three[2::3] = row[0::4], row[1::4], row[2::4]
            rows[r] = bytes(three)
    return b"".join(b"\0" + row for row in rows)


def _png(rows: bytes, size: tuple[int, int], gray: bool) -> bytes:
    header = struct.pack(">IIBBBBB", *size, 8, 0 if gray else 2, 0, 0, 0)
    parts = (b"IHDR", header), (b"IDAT", zlib.compress(rows, 3)), (b"IEND", b"")
    return b"\x89PNG\r\n\x1a\n" + b"".join(_chunk(name, body) for name, body in parts)


def _chunk(name: bytes, body: bytes) -> bytes:
    return struct.pack(">I", len(body)) + name + body + struct.pack(">I", zlib.crc32(name + body))
