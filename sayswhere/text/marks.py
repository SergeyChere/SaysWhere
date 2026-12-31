# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The signs that stand in a text for what was left out of it."""

from __future__ import annotations

GAP = "\ue001"  # stands in a source's text where something was left out: a formula, the number of a reference
REF = "\ue002"  # stands for a gap where a reference was, until the text is cut into sentences
CITED = "\ue000"  # stands in the manuscript's text, while it is cut, for each character of a citation
