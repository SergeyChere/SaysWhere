# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The entries of one list of references, as its lines come one after another."""

from __future__ import annotations

import re
from collections.abc import Iterator
from itertools import islice, takewhile

from ..files import (
    AUTHOR,
    BARE,
    ENTRY,
    HEADING,
    LABELLED,
    SAYING,
    End,
    bare,
    belongs,
    has_names,
    is_its_address,
    is_outside,
    is_parted,
    small_words,
    speaks,
    stands_alone,
)
from .patterns import DATED, NUMBERED, UNDATED, URL, YEAR

FEWEST = 3  # entries that show how a list is written
NEAR, CLOSE = 15, 3  # lines behind one that is no entry: among so many two others are looked for, or one very near
SKIPPED = 3  # numbers that may have been read badly between two entries
TITLE = 2  # small words by which a line has a title, and not names alone
WITH_INITIALS = re.compile(r"[^\W\d_a-z][\w'\u2019-]+(?:,\s+[^\W\d_a-z]\.|\s+[A-Z]{1,3}[,.])")  # "Roe, A.", "Roe AB,"
DAY = re.compile(r"\b(?:19|20)\d\d-\d\d-\d\d\b")  # when somebody looked, or when a manuscript was sent
Lines = list[tuple[int, str]]  # each with the place where it begins
POINT = re.compile(r"\s*[-*\u2022]\s+")
# an entry of an office, or of nobody: "Ponds Office. The lake. Oslo; 2010.", "“Boats.” 2010.", "(2010). Boats."
IN_PARTS = re.compile(r"(?!doi\b|https?:|www)\W{0,2}(?:[^\W\da-z_]|\d{4}\)).{2,}?[.?!)\u201d\"]\s+\S")


def says_when_or_where(text: str) -> bool:
    text = DAY.sub(" ", text)
    return any(sign.search(text) for sign in (YEAR, URL, NUMBERED, UNDATED))


def looks_like_entry(one: dict) -> bool:
    return bool(one["label"] or AUTHOR.match(one["text"])) and says_when_or_where(one["text"])


def number_of(line: str) -> int:
    entry = ENTRY.match(line) or BARE.match(line)
    return int(next(one for one in entry.groups() if one and one.isdecimal())) if entry else 0


def has_form(said: str) -> bool:
    """Whether words look like an entry: they say when, and begin with names, or with an office or a title."""
    if not says_when_or_where(said) or speaks(said):
        return False
    return has_names(said) or bool(IN_PARTS.match(said)) and not SAYING.search(said)


class ListReader:
    """The entries at the beginning of some lines, up to the text behind the last one. `labels`: of each label which of
    the entries has it; `last`: the last line of the list; `foreign`: the lines between two entries that belong to
    neither."""

    def __init__(self, lines: Lines):
        self.lines = lines
        self.entries: list[dict] = []
        self.labels: dict[str, int] = {}
        self.last = 0
        self.foreign: list[int] = []
        self.open: dict | None = None  # the entry that the next line may go on with
        self.following = 1  # the number that an entry without a mark would have, 0 once others have marks
        self.numbered, self.number = 0, 0  # entries that have a mark, and the number of the last one
        self.after_gap, self.parted = True, 0  # whether an empty line came last, and how many entries stand behind one
        self.pointed = False  # whether the last entry stands behind a point, as in "- Roe A. ..."
        for i, (start, line) in enumerate(lines):
            if not self._take(i, start, line):
                break

    def _take(self, i: int, start: int, line: str) -> bool:
        """False where the list has ended."""
        if not line.strip():
            self.open, self.after_gap = None, True
            return True
        if HEADING.match(line):
            return False
        if found := self._marked(i, line) or self._unmarked(i, line):
            self.parted += self.after_gap
            self.after_gap, self.last = False, i
            self._begin(start, line, *found)
            return True
        if not self.entries:
            return True
        between = self._comes_more(i)
        apart = self.parted == len(self.entries) > 1  # so an empty line would stand above the next one
        end = End.MAYBE if between or apart else End.SURE
        if self.open and belongs(self.open["text"], line, end):
            self.open["text"] += " " + line.strip()
            self.open["at"][1], self.last = start + len(line), i
        elif between:
            self.open = None
            self.foreign.append(i)
        return between or self.last == i

    def _marked(self, i: int, line: str) -> tuple[str, str] | None:
        """The label and the words of an entry with a number or a label."""
        entry, has_labels = ENTRY.match(line), self.numbered == len(self.entries) and not self.number
        label = LABELLED.match(line) if has_labels else None
        unmarked = bare(line, self.following) if self.following > 1 or not self.entries else None
        if entry and self._is_numbered_otherwise(i, *entry.groups()):
            entry = None
        if unmarked and self.entries and unmarked[2][0].islower() and not says_when_or_where(line):
            unmarked = None  # "5 minutes after"
        if not entry and not label and not unmarked:
            return None
        self.following = self.following + 1 if unmarked else 0 if self.following == 1 else self.following
        self.numbered += 1
        return (entry[1] or entry[2], entry[3]) if entry else (unmarked or label).groups()

    def _is_numbered_otherwise(self, i: int, in_brackets: str | None, number: str | None, said: str) -> bool:
        """Whether a line with a number is no entry, but a question behind the list, say, or a heading, "6. Outlook"."""
        if int(in_brackets or number) <= self.number or len(self.entries) >= FEWEST and not self.numbered:
            return not has_form(said)
        if not self.entries or not number or says_when_or_where(said):
            return False
        return stands_alone(said) and not self._comes_more(i)

    def _unmarked(self, i: int, line: str) -> tuple[str, str] | None:
        """The words of an entry that nothing marks but its year."""
        point = POINT.match(line)
        body = line[point.end() :] if point else line
        if is_outside(line) or self._is_out(line) or not self._is_entry(i, line, body):
            return None
        self.pointed = bool(point)
        return "", body

    def _is_entry(self, i: int, line: str, body: str) -> bool:
        """Whether a line without a mark is one: by its form; or by its year alone, if others come below it."""
        if self.numbered:  # its number was lost, or it had none
            return bool(DATED.match(line)) and not speaks(line) and (has_names(line) or self._comes_more(i))
        if self.open and line[:1].isspace() and not DATED.match(line):
            return False
        if self._is_surely_entry(i):
            return True
        if not says_when_or_where(line) or self.open and self._breaks_off(i, line):
            return False
        is_new_point = body != line and bool(self.entries) and not self.pointed
        return has_form(body) and not is_new_point or self._comes_more(i)

    def _is_surely_entry(self, i: int) -> bool:
        """Whether a line begins with names and says when, or one of the next two does if it is broken in the middle."""
        line = self.lines[i][1]
        if speaks(line) or not has_names(line) and (not DATED.match(line) or SAYING.search(line)):
            return False
        if says_when_or_where(line):
            return True
        if not WITH_INITIALS.match(line) or small_words(line) < TITLE:
            return False
        rest = takewhile(lambda one: one.strip() and not has_names(one), (one for _, one in self.lines[i + 1 : i + 3]))
        return any(map(says_when_or_where, rest))

    def _breaks_off(self, i: int, line: str) -> bool:
        """Whether the last entry has the rest of its words, or its address, on a line."""
        said = self.open["text"]
        return is_parted(said, line) or is_its_address(said, line) and self._comes_more(i)

    def _is_out(self, line: str) -> bool:
        """Whether a line behind an empty one is the text again."""
        if not self.after_gap or len(self.entries) < FEWEST:
            return False
        return self.numbered >= FEWEST or not (AUTHOR.match(line) or DATED.match(line) or YEAR.search(line[:120]))

    def _comes_more(self, i: int) -> bool:
        """Whether the list goes on behind a line: with the next number, or with lines that begin with names and say
        when."""
        behind = self._behind(i)
        if 2 * self.numbered > len(self.entries):
            return any(map(self._is_next, behind))
        near = [*islice(behind, NEAR)]
        if any(map(self._is_surely_entry, near[:CLOSE])) and not self.after_gap and not is_outside(self.lines[i][1]):
            return True
        sure = sum(map(self._is_surely_entry, near))
        return sure > 1 and 3 * sure >= len(near)

    def _behind(self, i: int) -> Iterator[int]:
        """The lines below this one that say something, up to the next list."""
        below = (k for k in range(i + 1, len(self.lines)) if self.lines[k][1].strip())
        return takewhile(lambda k: not HEADING.match(self.lines[k][1]) and number_of(self.lines[k][1]) != 1, below)

    def _is_next(self, i: int) -> bool:
        """Whether the next entry of a list with marks begins with a line, which may be broken before its year."""
        line, below = self.lines[i][1], self.lines[i + 1 : i + CLOSE]
        if not says_when_or_where(line) and (
            stands_alone(line) or not any(says_when_or_where(one) for _, one in below)
        ):
            return False
        if entry := ENTRY.match(line):
            return 0 < int(entry[1] or entry[2]) - self.number <= SKIPPED
        return bool(bare(line, self.following) or not self.number and LABELLED.match(line))

    def _begin(self, start: int, line: str, label: str, body: str) -> None:
        at = [start + line.index(body), start + len(line)]
        self.open = {"text": body.strip(), "label": label, "at": at, "listed": True, "ids": {}}
        if label:  # what begins again with [1] is no part of the list
            self.labels.setdefault(label.lower(), len(self.entries))
        self.number = max(self.number, int(label)) if label.isdecimal() else self.number
        self.entries.append(self.open)
