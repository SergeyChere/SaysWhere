# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Addresses and numbers without the marks of the sentence around them."""

from __future__ import annotations

STOPS = ".,;:!?'\"*"


def trimmed(text: str, stops: str = STOPS) -> str:
    """Without the stops at its end, and without a bracket that closes there and has not opened inside."""
    before = ""
    while text != before:
        before = text
        text = text.rstrip(stops)
        for opening, closing in ("()", "[]"):
            if text.endswith(closing) and text.count(closing) > text.count(opening):
                text = text[:-1]
    return text
