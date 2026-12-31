# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The lists of references of a manuscript, and the notes at its end."""

from __future__ import annotations

from itertools import takewhile

from ..files import ENTRY, HEADING
from ..references import identifiers
from .dashes import with_names
from .entries import FEWEST, Lines, ListReader, looks_like_entry, number_of
from .folding import unfolded
from .patterns import NOTES, URL, YEAR
from .sources import Sources
from .text import Manuscript

SHARE = 0.6  # of the entries of one of several lists that look like some
RUN = 5  # numbered lines after which a line or two of the text may stand between them


def read_lists(manuscript: Manuscript, sources: Sources) -> dict[str, tuple[int, int]]:
    """The entries of the lists of references go into `sources`: what follows the heading, what a reference manager
    marked as its list, or, without either, a run of numbered entries at the end of the text. A manuscript that was put
    together with its supplement, or a thesis, has several lists. Returned are the notes at the end, the label of each
    and where it stands."""
    firsts = _first_lines(manuscript)
    for first in firsts:
        _add_list(manuscript, sources, first, only=len(firsts) == 1)
    if firsts and not sources.lists:
        _add_list(manuscript, sources, firsts[-1], only=True)
    return _read_notes(manuscript, firsts[0] if firsts else len(manuscript.lines))


def _read_notes(manuscript: Manuscript, before: int) -> dict[str, tuple[int, int]]:
    """The notes at the end, up to the next heading or the list of references."""
    lines, ends, label = manuscript.lines, {}, ""
    heading = next((i for i, (_, line) in enumerate(lines) if NOTES.match(line) and _has_entry_behind(lines, i)), None)
    if heading is None:
        return {}
    stop = next((i for i in range(heading + 1, len(lines)) if HEADING.match(lines[i][1]) or i >= before), len(lines))
    for start, line in lines[heading + 1 : stop]:
        if entry := ENTRY.match(line):
            label = entry[1] or entry[2]
            ends[label] = (start + entry.start(3), start + len(line))
    manuscript.apart.append((lines[heading][0], lines[stop][0] if stop < len(lines) else manuscript.end + 1))
    return ends


def _has_entry_behind(lines: Lines, i: int) -> bool:
    near = takewhile(lambda one: not HEADING.match(one[1]), lines[i + 1 : i + 4])
    return any(ENTRY.match(line) for _, line in near)


# where a list begins


def _first_lines(manuscript: Manuscript) -> list[int]:
    lines, listed = manuscript.lines, manuscript.reading.listed
    if listed:
        return [i for i, (start, line) in enumerate(lines) if start + len(line) > listed[0]][:1]
    headings = [i + 1 for i, (_, line) in enumerate(lines) if HEADING.match(line)]
    return [i for i in headings if any(line.strip() for _, line in lines[i:])] or _run_of_numbers(lines)


def _run_of_numbers(lines: Lines) -> list[int]:
    """A list without a heading: [1], [2], [3], most of them with a year."""
    best, run, last, other = [], [], 0, 0
    for i, (_, line) in enumerate(lines):
        number = number_of(line)
        if number == 1:
            run, last, other = [i], 1, 0
        elif run and 0 < number - last <= 1 + 2 * (len(run) >= RUN):  # a number may be read badly
            run, last, other = [*run, i], number, 0
        elif line.strip() and run and not line[:1].isspace():
            other += 1
            run = run if len(run) >= RUN and other <= 2 else []
        if len(run) >= FEWEST and _most_are_dated([lines[k][1] for k in run]):
            best = run[:1]
    return best


def _most_are_dated(lines: list[str]) -> bool:
    return 2 * sum(bool(YEAR.search(line) or URL.search(line)) for line in lines) >= len(lines)


# one list


def _add_list(manuscript: Manuscript, sources: Sources, first: int, only: bool) -> None:
    """One of several lists has to look like one, or its heading was a line of the contents, or the name of a
    section."""
    lines = manuscript.lines
    found = ListReader(unfolded(lines[first:]) if manuscript.reading.folded else lines[first:])
    entries = found.entries
    for before, one in zip(entries, entries[1:]):
        one["text"] = with_names(one["text"], before["text"])
    if not entries or not only and sum(map(looks_like_entry, entries)) < max(FEWEST, SHARE * len(entries)):
        return
    start, line = found.lines[found.last]
    heading = lines[first - 1] if first and HEADING.match(lines[first - 1][1]) else lines[first]
    manuscript.apart += _without(heading[0], start + len(line) + 1, [found.lines[i] for i in found.foreign])
    links = [link for link in manuscript.reading.links if isinstance(link[2], str)]
    addresses = [link for link in links if heading[0] <= link[0] <= start + len(line)]
    for one in entries:
        _find_numbers(one, addresses)
    labels = {label: len(sources.all) + n for label, n in found.labels.items()}
    sources.add_list(start + 1, labels, entries)


def _without(start: int, end: int, foreign: Lines) -> list[tuple[int, int]]:
    """A part of the text without some of its lines."""
    ends = [at for at, _ in foreign] + [end]
    starts = [start] + [at + len(line) + 1 for at, line in foreign]
    return [(a, b) for a, b in zip(starts, ends) if a < b]


def _find_numbers(entry: dict, links: list[tuple[int, int, str]]) -> None:
    """The numbers of an entry, as its words have them, or an address behind the words, which may be cut there."""
    (a, b), text = entry["at"], entry["text"]
    hidden = [what for start, end, what in links if start < b and a < end]
    behind = next(filter(None, map(identifiers, hidden)), {})
    said = {kind: one for kind, one in identifiers(text).items() if not behind.get(kind, "").startswith(one)}
    entry["ids"] = {**behind, **said}
    if not entry["ids"] and not URL.search(text) and hidden and "scholar.google" not in hidden[0]:
        entry["address"] = hidden[0]
