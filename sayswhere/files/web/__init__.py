# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Pages of the web as text."""

from .formulas import NO_LINE, in_a_line, typed
from .page import Page, decoded, is_html, parse_html, parse_text, tidied

__all__ = [
    "NO_LINE",
    "Page",
    "decoded",
    "in_a_line",
    "is_html",
    "parse_html",
    "parse_text",
    "tidied",
    "typed",
]
