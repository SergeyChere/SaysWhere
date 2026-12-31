# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Open Library."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from . import Services


def editions(at: Services, query: dict) -> dict:
    isbn = query["bibkeys"]
    return {isbn: at.editions[isbn]} if isbn in at.editions else {}


def books(at: Services, query: dict) -> dict:
    title, author = query["title"].lower(), query.get("author", "").lower()
    return {
        "docs": [
            one
            for one in at.books
            if title in one["title"].lower().replace("'", " ") and author in one["author_name"][0].lower()
        ]
    }
