# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Works that several of the sources of a text cite, and the text does not. That is a clue: whoever knows the subject
sees whether they belong there."""

from __future__ import annotations

import math
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from typing import TypedDict

from .questions import words
from .services import Record, Services

FEW = 3  # sources that cite a work, at least
SHOWN, SPARE = 10, 5  # works that are told, and that are looked up beside them: some are cited after all, without a DOI
IN_ENTRY = 0.8  # so many of the words of a title in a reference, and it is that work
AT_ONCE = 3


class Missed(TypedDict):
    work: Record
    by: list[str]  # the sources that cite it


class Missing:
    """`services` name the works, for the lists of references have but their DOIs."""

    def __init__(self, services: Services):
        self.services = services
        self.named: dict[str, Record] = {}

    def of(self, lists: dict[str, list[str]], own: set[str], entries: list[str]) -> list[Missed]:
        """The works that are cited most. `lists`: of each source, the DOIs of the works that it cites; `own`:
        those of the works that the text cites; `entries`: its references."""
        often = often_cited(lists, own)[: SHOWN + SPARE]
        self._name([doi for doi, _ in often if doi not in self.named])
        said = [words(one) for one in entries]
        found = [(self.named[doi], by) for doi, by in often if doi in self.named]
        return [{"work": work, "by": by} for work, by in found if not _is_among(work, said)][:SHOWN]

    def _name(self, dois: list[str]) -> None:
        """One for which Crossref does not answer is asked for the next time."""
        with ThreadPoolExecutor(AT_ONCE) as pool:
            found = pool.map(self.services.crossref.record, dois)
        self.named.update({doi: one for doi, one in zip(dois, found) if one})


def often_cited(lists: dict[str, list[str]], own: set[str]) -> list[tuple[str, list[str]]]:
    """The DOIs that FEW sources cite and the text does not, each with these sources; those first that most of them
    cite, where a source counts the more, the more of its own list the text cites as well."""
    by: dict[str, list[str]] = defaultdict(list)
    for source, dois in lists.items():
        for doi in dois:
            by[doi].append(source)
    near = {source: (1 + len(own & {*dois})) / math.sqrt(1 + len(dois)) for source, dois in lists.items()}
    often = [(doi, sources) for doi, sources in by.items() if len(sources) >= FEW and doi not in own]
    return sorted(often, key=lambda one: -math.fsum(near[source] for source in one[1]))


def _is_among(work: Record, entries: list[set[str]]) -> bool:
    """Whether one of the references has the title of a work."""
    title = words(work["title"])
    return any(len(title & one) >= IN_ENTRY * len(title) for one in entries) if title else False
