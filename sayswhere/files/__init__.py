# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Files as text."""

from .book import is_book, read_book
from .ending import End, belongs, is_its_address, is_parted
from .listing import AUTHOR, BARE, DRAWN, ENTRY, HEADING, LABELLED, SAME, bare, has_names
from .opening import about, front, read
from .pdf import picture
from .powers import raised
from .reading import ABOVE, CELLS, DocumentError, Reading
from .sections import is_outside
from .speaking import SAYING, small_words, speaks, stands_alone
from .web import decoded, is_html, parse_html, parse_text
from .xml import listed, paper_text

__all__ = [
    "ABOVE",
    "AUTHOR",
    "BARE",
    "CELLS",
    "DRAWN",
    "DocumentError",
    "ENTRY",
    "End",
    "HEADING",
    "LABELLED",
    "Reading",
    "SAME",
    "SAYING",
    "about",
    "bare",
    "belongs",
    "decoded",
    "front",
    "has_names",
    "is_book",
    "is_html",
    "is_its_address",
    "is_outside",
    "is_parted",
    "listed",
    "paper_text",
    "parse_html",
    "parse_text",
    "picture",
    "raised",
    "read",
    "read_book",
    "small_words",
    "speaks",
    "stands_alone",
]
