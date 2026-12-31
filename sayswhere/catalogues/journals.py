# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""What a journal has printed in a year."""

from __future__ import annotations

from typing import NamedTuple

from .services import Record, Services, telling_words
from .services.europepmc import ENOUGH

LIKEST = 100  # papers of a journal that has printed more than one answer holds


class Found(NamedTuple):
    """`journal`: its name, how many papers of that year which service has, and whether it should have "all" of them;
    {} for a journal that nobody knows. `papers`: those papers, or of a great number the likest. `silent`: who did not
    answer."""

    journal: dict
    papers: list[Record]
    silent: list[str]


def papers_of(services: Services, name: str, year: int, like: str = "", most: int = LIKEST) -> Found:
    """The papers of the journal that a reference names. Crossref knows journals by their full names, Europe PMC those
    of medicine by their short ones as well. Of a very great number the `most` that are `like` the reference."""
    crossref, europepmc = services.crossref, services.europepmc
    if not telling_words(name):
        return Found({}, [], [])
    journal = crossref.journal(name, year)
    if journal and journal.is_whole:
        papers, count = crossref.printed(journal, year, like, most)
        return Found(_known(crossref.name, journal.name, year, count), papers, _if_silent(crossref.works))
    if crossref.works.trouble:
        return Found({}, [], _if_silent(crossref.works))
    count, papers = europepmc.journal(name, year)
    if count >= ENOUGH:
        return Found(_known(europepmc.name, name, year, count), papers, [])
    known = _known(crossref.name, journal.name, year, journal.papers, whole=False) if journal else {}
    return Found(known, [], _if_silent(europepmc))


def _known(at: str, name: str, year: int, count: int, whole: bool = True) -> dict:
    return {"at": at, "name": name, "year": year, "papers": count, "all": whole}


def _if_silent(service) -> list[str]:
    return [service.name] if service.trouble else []
