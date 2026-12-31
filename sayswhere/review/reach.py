# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""How far a manuscript can be checked: what there is to read for its phrases, and which rest on nothing sure."""

from __future__ import annotations

from typing import TYPE_CHECKING

from .view import NOT_YET

if TYPE_CHECKING:
    from .document import Document

FULL = "full text"  # what the reader calls it
# the best that the sources of a phrase give to read, from the best down; COMING: one of them is still looked for
WHOLE, PART, COMING, NOTHING, UNTIED = READ = "whole", "part", "coming", "nothing", "untied"
WRONG, UNFOUND = "wrong", "unfound"


def reach(document: Document, sources: dict[str, dict]) -> dict[str, list[int]]:
    """The phrases that cite something, by the best that can be read for each; and among them those that rest on
    references alone with something wrong, or on works alone that were not found. `sources`: what is told of each."""
    out: dict[str, list[int]] = {kind: [] for kind in (*READ, WRONG, UNFOUND)}
    for i, is_mute in enumerate(document.paper.mute):
        told = [] if is_mute else [sources.get(one["source"]) for one in document.checks.of(i)]
        if told:
            out[min(map(_gives, told), key=READ.index)].append(i)
        if told and all(one and (one[WRONG] or one[UNFOUND]) for one in told):
            out[WRONG if any(one[WRONG] for one in told) else UNFOUND].append(i)
    return out


def _gives(source: dict | None) -> str:
    """What there is to read of a source; None: the citation is tied to none."""
    if source is None:
        return UNTIED
    if source["state"] in NOT_YET:
        return COMING
    if source["outcome"] != "read":
        return NOTHING
    return WHOLE if source["part"] == FULL else PART
