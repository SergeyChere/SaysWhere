# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Papers in XML as text, and their lists of references."""

from .entries import listed
from .paper import paper_text

__all__ = [
    "listed",
    "paper_text",
]
