# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""PDF files."""

from __future__ import annotations

import ctypes
import threading
import time
from collections import Counter

from ..reading import DocumentError, Reading
from .assembly import assembled
from .lines import Line, page_lines
from .links import page_links
from .margins import PAGE, printed_numbers, without_line_numbers, without_lone_numbers, without_running_lines

PDFIUM = threading.RLock()  # PDFium is not made for several threads at once


def frame_of(page, raw):
    """How a page's own coordinates become shares of the page as it is shown, whatever its edges and its rotation."""
    whole = 1_000_000
    x, y = ctypes.c_int(), ctypes.c_int()
    points = []
    for a, b in ((0.0, 0.0), (1000.0, 0.0), (0.0, 1000.0)):
        raw.FPDF_PageToDevice(page, 0, 0, whole, whole, 0, a, b, ctypes.byref(x), ctypes.byref(y))
        points.append((x.value / whole, y.value / whole))
    (e, f), (ax, ay), (bx, by) = points
    ax, ay, bx, by = (ax - e) / 1000, (ay - f) / 1000, (bx - e) / 1000, (by - f) / 1000

    def frame(left: float, top: float, right: float, bottom: float) -> tuple:
        u = sorted((left * ax + top * bx + e, right * ax + bottom * bx + e))
        v = sorted((left * ay + top * by + f, right * ay + bottom * by + f))
        return u[0], v[0], u[1], v[1]

    return frame


def opened(data: bytes):
    """A PDF opened by PDFium, and PDFium's own functions."""
    import pypdfium2
    from pypdfium2 import raw

    try:
        return pypdfium2.PdfDocument(data), raw
    except pypdfium2.PdfiumError as error:
        raise DocumentError(f"not a PDF that can be read: {error}") from None


def pdf_reading(data: bytes) -> Reading:
    """A PDF in its reading order: a paragraph on a line, an entry of the list of references on a line."""
    places: list[tuple] = []
    pages: list[list[Line]] = []
    alone: list[set[int]] = []  # of each page, the numbers that stand on a line of their own
    links, sizes, frames = [], [], []
    with PDFIUM:
        pdf, raw = opened(data)
    try:
        for n in range(len(pdf)):
            # page by page: a long book must not keep the window waiting for the pictures of the manuscript
            with PDFIUM:
                page = pdf[n]
                height = max(page.get_height(), 1.0)
                sizes.append((page.get_width(), height))
                frame, textpage = frame_of(page, raw), page.get_textpage()
                lines = page_lines(textpage, raw, n, frame, height, places)
                alone.append(
                    {int(found[2]) for l in lines if not 0.1 < l.base < 0.9 and (found := PAGE.fullmatch(l.text))}
                )
                pages.append(without_lone_numbers(lines, height))
                frames.append((frame, height))
                links += [(n, where, what) for where, what in page_links(pdf, page, raw, frame)]
                textpage.close()
                page.close()
            time.sleep(0.001)
        pages = without_line_numbers(pages)
        with PDFIUM:
            numbers = printed_numbers(pdf, raw, pages, alone)
    finally:
        with PDFIUM:
            pdf.close()
    pages = without_running_lines(pages, numbers)
    weights = Counter()  # the size of the text: of most of its letters, footnotes at the foot of the pages not counted
    for l in (l for lines in pages for l in lines):
        weights[round(l.size, 1)] += len(l.text) * (10 if l.base > 0.4 else 1)
    body = weights.most_common(1)[0][0] if weights else 0.0
    for k, (n, where, what) in enumerate(links):
        if isinstance(what, tuple):  # where it leads, in shares of the page as it is shown
            to, x, y = what
            frame, height = frames[to]
            left, top, _, _ = frame(x or 0.0, height if y is None else y, x or 0.0, height if y is None else y)
            links[k] = (n, where, (to, None if x is None else left, None if y is None else top))
    return assembled(pages, body, Reading("", places=places, pages=sizes, numbers=numbers), links)


def picture(data: bytes, number: int, width: int) -> bytes:
    """A page of a PDF, from 0, as a PNG so many pixels wide."""
    import struct
    import zlib

    with PDFIUM:
        pdf, _ = opened(data)
        try:
            if not 0 <= number < len(pdf):
                raise ValueError("no such page")
            page = pdf[number]
            bitmap = page.render(scale=width / max(page.get_width(), 1.0), rev_byteorder=True, prefer_bgrx=False)
            channels, stride, size = bitmap.n_channels, bitmap.stride, (bitmap.width, bitmap.height)
            pixels = bytes(bitmap.buffer)
            page.close()
        finally:
            pdf.close()
    if channels == 4:  # the fourth is empty
        rows = []
        for r in range(size[1]):
            row = pixels[r * stride : r * stride + 4 * size[0]]
            three = bytearray(3 * size[0])
            three[0::3], three[1::3], three[2::3] = row[0::4], row[1::4], row[2::4]
            rows.append(b"\0" + bytes(three))
    else:
        rows = [b"\0" + pixels[r * stride : r * stride + channels * size[0]] for r in range(size[1])]

    def chunk(name: bytes, body: bytes) -> bytes:
        return struct.pack(">I", len(body)) + name + body + struct.pack(">I", zlib.crc32(name + body))

    header = struct.pack(">IIBBBBB", *size, 8, 0 if channels == 1 else 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(b"".join(rows), 3))
        + chunk(b"IEND", b"")
    )
