# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""PDF files as text."""

from .document import pdf_reading
from .picture import picture

__all__ = [
    "pdf_reading",
    "picture",
]
