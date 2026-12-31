# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""PDF files as text."""

from .document import first_page, pdf_reading
from .picture import picture

__all__ = [
    "first_page",
    "pdf_reading",
    "picture",
]
