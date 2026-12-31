# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 SergeyChere
"""PDF files, read page by page."""

from __future__ import annotations

import ctypes
import threading
import time
from collections import Counter

from ...text import Worded
from ..reading import DocumentError, Reading
from .assembly import assembled
from .line_numbers import without_line_numbers
from .lines import Line, page_lines
from .links import page_links
from .lone_numbers import PAGE, without_lone_numbers
from .page_numbers import printed_numbers
from .running_lines import without_running_lines

PDFIUM = threading.RLock()  # PDFium is not made for several threads at once


def opened(data: bytes):
    """A PDF opened by PDFium, and PDFium's own functions."""
    import pypdfium2
    from pypdfium2 import raw

    try:
        return pypdfium2.PdfDocument(data), raw
    except pypdfium2.PdfiumError as error:
        raise DocumentError(Worded("not a PDF that can be read: {0}", error)) from None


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


def pdf_reading(data: bytes) -> Reading:
    """A PDF in its reading order: a paragraph on a line, an entry of the list of references on a line."""
    with PDFIUM:
        pdf, raw = opened(data)
    try:
        return PdfReader(pdf, raw).read()
    finally:
        with PDFIUM:
            pdf.close()


def first_page(data: bytes) -> str:
    """All words of a PDF's first page as they come, and those in its margin with them, where arXiv puts the number of a
    paper."""
    with PDFIUM:
        pdf, _ = opened(data)
        try:
            return pdf[0].get_textpage().get_text_range()
        finally:
            pdf.close()


class PdfReader:
    """Reads an open PDF: first the lines of each page, then all of them together."""

    def __init__(self, pdf, raw):
        self.pdf, self.raw = pdf, raw
        self.places: list[tuple] = []
        self.pages: list[list[Line]] = []
        self.alone: list[set[int]] = []  # of each page, the numbers that stand on a line of their own
        self.sizes: list[tuple[float, float]] = []
        self.frames: list = []  # of each page, how its coordinates become shares of it as it is shown
        self.links: list[tuple] = []

    def read(self) -> Reading:
        for n in range(len(self.pdf)):
            with (
                PDFIUM
            ):  # page by page: a long book must not keep the window waiting for the pictures of the manuscript
                self._read_page(n)
            time.sleep(0.001)
        pages = without_line_numbers(self.pages)
        with PDFIUM:
            numbers = printed_numbers(self.pdf, self.raw, pages, self.alone)
        pages = without_running_lines(pages, numbers)
        self.links = [self._as_shown(link) for link in self.links]
        reading = Reading("", places=self.places, pages=self.sizes, numbers=numbers)
        return assembled(pages, _size_of_the_text(pages), reading, self.links)

    def _read_page(self, n: int) -> None:
        page = self.pdf[n]
        height = max(page.get_height(), 1.0)
        frame, textpage = frame_of(page, self.raw), page.get_textpage()
        lines = page_lines(textpage, self.raw, n, frame, height, self.places)
        edges = [found for line in lines if not 0.1 < line.base < 0.9 and (found := PAGE.fullmatch(line.text))]
        self.alone.append({int(found[2]) for found in edges})
        self.pages.append(without_lone_numbers(lines, height))
        self.sizes.append((page.get_width(), height))
        self.frames.append((frame, height))
        self.links += [(n, where, what) for where, what in page_links(self.pdf, page, self.raw, frame)]
        textpage.close()
        page.close()

    def _as_shown(self, link: tuple) -> tuple:
        """A link inside the file, the place to which it leads in shares of the page as it is shown."""
        n, where, what = link
        if not isinstance(what, tuple):
            return link
        to, x, y = what
        frame, height = self.frames[to]
        point = x or 0.0, height if y is None else y
        left, top, _, _ = frame(*point, *point)
        return n, where, (to, None if x is None else left, None if y is None else top)


def _size_of_the_text(pages: list[list[Line]]) -> float:
    """The size of most letters; the lower part of the pages, where the footnotes stand, counts little."""
    weights: Counter = Counter()
    for line in (line for lines in pages for line in lines):
        weights[round(line.size, 1)] += len(line.text) * (10 if line.base > 0.4 else 1)
    return weights.most_common(1)[0][0] if weights else 0.0
