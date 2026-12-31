# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The services that know papers."""

from .questions import sent, words
from .records import of_datacite
from .works import Works

__all__ = [
    "Works",
    "of_datacite",
    "sent",
    "words",
]
