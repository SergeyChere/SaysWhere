# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""How a text cites: by numbers, by authors and years, in notes, by addresses and by titles."""

from .citations import Citations
from .marks import Mark

__all__ = [
    "Citations",
    "Mark",
]
