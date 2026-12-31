# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The lists of references of a manuscript, and the notes at its end."""

from __future__ import annotations

import re
from itertools import takewhile

from ..files import AUTHOR, BARE, ENTRY, HEADING, LABELLED, LEGEND, bare
from ..references import identifiers
from .dashes import with_names
from .patterns import DATED, NOTES, NUMBERED, UNDATED, URL, YEAR
from .sources import Sources
from .text import Manuscript

FEWEST, SHARE = 3, 0.6  # entries of one of several lists that look like some, and their share
RUN = 5  # numbered lines after which a line or two of the text may stand between them
Lines = list[tuple[int, str]]


def _says_when_or_where(text: str) -> bool:
    return any(sign.search(text) for sign in (YEAR, URL, NUMBERED, UNDATED))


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


# ---- where a list begins ---------------------------------------------------------------------------------------------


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
        number = _number_of(line)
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


def _number_of(line: str) -> int:
    entry = ENTRY.match(line) or BARE.match(line)
    return int(next(one for one in entry.groups() if one and one.isdecimal())) if entry else 0


# ---- one list --------------------------------------------------------------------------------------------------------


def _add_list(manuscript: Manuscript, sources: Sources, first: int, only: bool) -> None:
    """One of several lists has to look like one, or its heading was a line of the contents, or the name of a
    section."""
    lines, found = manuscript.lines, _ListReader(manuscript.lines, first)
    entries = found.entries
    for before, one in zip(entries, entries[1:]):
        one["text"] = with_names(one["text"], before["text"])
    if not entries or not only and sum(map(_looks_like_entry, entries)) < max(FEWEST, SHARE * len(entries)):
        return
    start, line = lines[found.last]
    heading = lines[first - 1] if first and HEADING.match(lines[first - 1][1]) else lines[first]
    manuscript.apart.append((heading[0], start + len(line) + 1))
    links = [link for link in manuscript.reading.links if isinstance(link[2], str)]
    addresses = [link for link in links if heading[0] <= link[0] <= start + len(line)]
    for one in entries:
        _find_numbers(one, addresses)
    labels = {label: len(sources.all) + n for label, n in found.labels.items()}
    sources.add_list(start + 1, labels, entries)


def _looks_like_entry(one: dict) -> bool:
    return bool(one["label"] or AUTHOR.match(one["text"])) and _says_when_or_where(one["text"])


def _find_numbers(entry: dict, links: list[tuple[int, int, str]]) -> None:
    """The numbers of an entry, as its words have them, or an address behind the words, which may be cut there."""
    (a, b), text = entry["at"], entry["text"]
    hidden = [what for start, end, what in links if start < b and a < end]
    behind = next(filter(None, map(identifiers, hidden)), {})
    said = {kind: one for kind, one in identifiers(text).items() if not behind.get(kind, "").startswith(one)}
    entry["ids"] = {**behind, **said}
    if not entry["ids"] and not URL.search(text) and hidden and "scholar.google" not in hidden[0]:
        entry["address"] = hidden[0]


class _ListReader:
    """The entries from a line on, up to the next heading, a figure or the text again. `labels`: of each label which of
    the entries has it; `last`: the last line of the list."""

    def __init__(self, lines: Lines, first: int):
        self.entries: list[dict] = []
        self.labels: dict[str, int] = {}
        self.last = first
        self.open: dict | None = None  # the entry that the next line may go on with
        self.following = 1  # the number that an entry without a mark would have, 0 once others have marks
        self.numbered, self.after_gap = 0, True
        for i in range(first, len(lines)):
            if not self._take(i, *lines[i]):
                break

    def _take(self, i: int, start: int, line: str) -> bool:
        """False where the list has ended."""
        if not line.strip():
            self.open, self.after_gap = None, True
            return True
        if found := self._marked(line) or self._unmarked(line):
            self.after_gap, self.last = False, i
            self._begin(start, line, *found)
            return True
        if self._has_ended(line):
            return False
        if self.open:
            self.open["text"] += " " + line.strip()
            self.open["at"][1], self.last = start + len(line), i
        return True

    def _marked(self, line: str) -> tuple[str, str] | None:
        """The label and the words of an entry with a number or a label."""
        entry, label, unmarked = ENTRY.match(line), LABELLED.match(line), bare(line, self.following)
        if not entry and not label and not unmarked:
            return None
        if unmarked:
            self.following += 1
        elif self.following == 1:
            self.following = 0
        self.numbered += 1
        return (entry[1] or entry[2], entry[3]) if entry else (unmarked or label).groups()

    def _unmarked(self, line: str) -> tuple[str, str] | None:
        """The words of an entry that nothing marks but its year."""
        if self._has_ended(line):
            return None
        goes_on = self.numbered or self.open and line[:1].isspace()
        if not DATED.match(line) and (goes_on or not _says_when_or_where(line)):
            return None
        return "", re.sub(r"^\s*[-*\u2022]\s+", "", line)

    def _has_ended(self, line: str) -> bool:
        """Figures, tables and appendices after the list are the text again."""
        if HEADING.match(line) or self.entries and LEGEND.match(line):
            return True
        if not self.after_gap or len(self.entries) < FEWEST:
            return False
        return self.numbered >= FEWEST or not (AUTHOR.match(line) or DATED.match(line) or YEAR.search(line[:120]))

    def _begin(self, start: int, line: str, label: str, body: str) -> None:
        at = [start + line.index(body), start + len(line)]
        self.open = {"text": body.strip(), "label": label, "at": at, "listed": True, "ids": {}}
        if label:  # what begins again with [1] is no part of the list
            self.labels.setdefault(label.lower(), len(self.entries))
        self.entries.append(self.open)
