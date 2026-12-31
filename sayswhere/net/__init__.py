# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Requests to services and sites."""

from .fetch import Web, agent, clean
from .gate import RANK, Gate

__all__ = [
    "Gate",
    "RANK",
    "Web",
    "agent",
    "clean",
]
