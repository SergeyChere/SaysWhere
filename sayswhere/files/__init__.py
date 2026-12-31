# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Files as text."""

from .listing import AUTHOR, BARE, DRAWN, ENTRY, HEADING, LABELLED, LEGEND, SAME, bare
from .opening import read
from .pdf import picture
from .powers import raised
from .reading import ABOVE, CELLS, DocumentError, Reading
from .web import Page, decoded, is_html, parse_html, parse_text
from .xml import listed, paper_text

__all__ = [
    "ABOVE",
    "AUTHOR",
    "BARE",
    "CELLS",
    "DRAWN",
    "DocumentError",
    "ENTRY",
    "HEADING",
    "LABELLED",
    "LEGEND",
    "Page",
    "Reading",
    "SAME",
    "bare",
    "decoded",
    "is_html",
    "listed",
    "paper_text",
    "parse_html",
    "parse_text",
    "picture",
    "raised",
    "read",
]
