# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""A work that no service has, on the lists of references of those that are cited beside it: a clue that there is such a
work, and no proof, for a mistake is copied with a reference."""

from __future__ import annotations

import re
from collections.abc import Iterable
from functools import lru_cache
from typing import NamedTuple

from ...text import plainly
from ..reading import families, title_in, year_in

ENOUGH = 0.75  # of the words of a title: whoever cites a work writes it a little otherwise


class Neighbour(NamedTuple):
    """Another source of the same text."""

    called: str  # "[12]"
    entry: str
    listed: list[str]  # the references on its own list


def with_neighbours(item: dict, entry: str, neighbours: Iterable[Neighbour]) -> dict:
    """What is known of a reference, and, if no service has its work, who of the others cites it: under "beside" how
    they are called, "by", the reference as the first of them has it, "said", and the year of the oldest, "since"."""
    if not (item.get("why") or "").startswith("not at "):
        return item
    title = title_in(entry)
    want, name = _words(title), _words(" ".join(families(entry, title)[:1]))
    if len(want) < 2 or not name:
        return item
    found = [(one, said) for one in neighbours if (said := _on_list(one.listed, want, name))]
    if not found:
        return item
    years = [year for one, _ in found if (year := year_in(one.entry))]
    beside = {"by": [one.called for one, _ in found], "said": found[0][1], "since": min(years, default=0)}
    return {**item, "beside": beside}


def _on_list(listed: list[str], title: frozenset[str], name: frozenset[str]) -> str:
    """The reference that has the name and the title, and every number in it, "part 2"; "" for none."""
    exact = name.union(word for word in title if word.isdecimal())
    for said in listed:
        words = _words(said)
        if exact <= words and len(title & words) >= ENOUGH * len(title):
            return said
    return ""


@lru_cache(1 << 16)  # the lists of all sources of a manuscript, for each of its references that nobody has
def _words(text: str) -> frozenset[str]:
    return frozenset(re.findall(r"\w{3,}|\d+", plainly(text)))
