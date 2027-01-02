# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 SergeyChere
"""Manuscripts under review: what is checked, what the person answers, and the report."""

from .document import Document
from .home import Home
from .report import report

__all__ = [
    "Document",
    "Home",
    "report",
]
