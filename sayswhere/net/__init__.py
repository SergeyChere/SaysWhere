# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Requests to services and sites."""

from .addresses import clean
from .fetch import Web
from .gate import RANK, Gate
from .request import agent

__all__ = [
    "Gate",
    "RANK",
    "Web",
    "agent",
    "clean",
]
