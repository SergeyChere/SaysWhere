# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The services that know papers, and the search for a cited work among them."""

from .journals import papers_of
from .questions import Question, sent, words
from .works import Works

__all__ = [
    "Question",
    "Works",
    "papers_of",
    "sent",
    "words",
]
