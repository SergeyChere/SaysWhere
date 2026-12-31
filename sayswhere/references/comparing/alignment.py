# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The piece of a reference that is most like a title."""

from __future__ import annotations

import difflib
import re
from typing import NamedTuple

from ...text import likeness, spelt_out
from ..reading import WORD, is_journal, title_at
from .limits import Spelling, Title

# what stands between two words of a reference where a title begins,
BEFORE = re.compile(r"[.?!;:,)\d\u201c\u201d\"\u00ab\u00bb]")
AFTER = re.compile(r"[.?!;,(\[\u201c\u201d\"\u00ab\u00bb]|//|\s[-\u2013\u2014]\s")  # and where it ends
# another one of these is no other title
JOINING = frozenset("a an the and of for in on to with by from at via using through towards toward".split())
HALVES = re.compile(r":|\s[-\u2013\u2014]\s")  # between a name and what it is: "Quist: boats of paper"
FIRST_WORDS = 4  # with one of these of the title the piece begins


class Closest(NamedTuple):
    """How alike the piece and the title are, from 0 to 1, where the piece stands, and the words that differ: those of
    the title and those of the reference."""

    share: float
    start: int
    end: int
    differ: list[list[str]]


class _Word(NamedTuple):
    plain: str
    start: int
    end: int


def closest(title: str, entry: str) -> Closest:
    """The piece of a reference that is most like a title."""
    return _Search(title, entry).found()


class _Search:
    """A title looked for among the words of a reference."""

    def __init__(self, title: str, entry: str):
        self.title, self.entry = title, entry
        self.words = [*WORD.finditer(title)][: Title.LONGEST]
        self.want = [m.group() for m in self.words]
        self.plain = [spelt_out(word) for word in self.want]
        self.have = [_Word(spelt_out(m.group()), m.start(), m.end()) for m in WORD.finditer(entry)]

    def found(self) -> Closest:
        share, first, last = self._best_window()
        if not share:
            return Closest(0.0, 0, 0, [])
        first, last = self._widened(first, last)
        share, differ = self._compared([self.entry[word.start : word.end] for word in self.have[first : last + 1]])
        return Closest(share, self.have[first].start, self.have[last].end, differ)

    def _between(self, n: int) -> str:
        """What stands behind the word `n` of the reference, up to the next one."""
        return self.entry[self.have[n].end : self.have[n + 1].start]

    def _best_window(self) -> tuple[float, int, int]:
        """The words, the first and the last, among which most of the title stands, and what share of it."""
        size, best = len(self.want), (0.0, 0, 0)
        stops = self._stops()
        for first in range(len(self.have)) if size else ():
            if self.have[first].plain not in self.plain[:FIRST_WORDS]:
                continue
            end = min([first + size + 1, *(n for n in stops if n > first)])
            window = [word.plain for word in self.have[first:end]]
            matcher = difflib.SequenceMatcher(None, self.plain, window, autojunk=False)
            blocks = [block for block in matcher.get_matching_blocks() if block.size]
            share = sum(block.size for block in blocks) / size
            if share > best[0]:
                best = share, first + blocks[0].b, first + blocks[-1].b + blocks[-1].size - 1
        return best

    def _stops(self) -> list[int]:
        """The words of the reference with which a sentence begins, unless the title is of several sentences itself."""
        if re.search(r"[.?!]\s+\w", self.title):
            return []
        return [n for n in range(1, len(self.have)) if re.search(r"[.?!]\W*\s", self._between(n - 1))]

    def _widened(self, first: int, last: int) -> tuple[int, int]:
        """The piece up to the stops around it, or to where the title of the reference ends by its form: a word may
        have been changed at its beginning or its end."""
        begin, end = title_at(self.entry) or (0, len(self.entry))
        while first and self.have[first].start > begin and self._goes_back(first):
            first -= 1
        while last + 1 < len(self.have) and self.have[last].end < end and self._goes_on(last):
            last += 1
        return first, last

    def _goes_back(self, n: int) -> bool:
        return not BEFORE.search(self._between(n - 1)) and len(self.have[n - 1].plain) > 1

    def _goes_on(self, n: int) -> bool:
        following = self.have[n + 1]
        return (
            not AFTER.search(self._between(n))
            and following.plain != "in"
            and not following.plain.isdecimal()
            and not is_journal(self.entry, following.start)
        )

    def _compared(self, piece: list[str]) -> tuple[float, list[list[str]]]:
        """How alike the title and the piece are, and what differs: "A name: what it is", as a whole, and either half
        alone."""
        size, best = len(self.want), (0.0, [])
        behind = (self.title[a.end() : b.start()] for a, b in zip(self.words, self.words[1:]))
        marks = [n for n, between in enumerate(behind, 1) if HALVES.search(between)]
        for a, b in [(0, size), *((0, n) for n in marks), *((n, size) for n in marks)]:
            same, pairs = _pairs(self.want[a:b], self.plain[a:b], piece)
            best = max(best, (2 * same / (b - a + len(piece)), pairs), key=lambda one: one[0])
        return best


def _pairs(want: list[str], plain: list[str], piece: list[str]) -> tuple[int, list[list[str]]]:
    """How many words of a title a piece has as well, and those that differ in both."""
    said, same, pairs = [spelt_out(word) for word in piece], 0, []
    for kind, i, j, k, m in difflib.SequenceMatcher(None, plain, said, autojunk=False).get_opcodes():
        if kind == "equal" or _say_the_same(plain[i:j], said[k:m]):
            same += j - i
        else:
            pairs.append([" ".join(want[i:j]), " ".join(piece[k:m])])
    return same, pairs


def _say_the_same(ours: list[str], theirs: list[str]) -> bool:
    """Whether words are the same ones, cut or spelt otherwise, or only such as join the others."""
    if "".join(ours) == "".join(theirs) or JOINING.issuperset([*ours, *theirs]):
        return True
    return 0 < len(ours) == len(theirs) and all(map(_is_one_word, ours, theirs))


def _is_one_word(one: str, other: str) -> bool:
    """Whether two words are one: spelled otherwise, or in the plural."""
    if one == other:
        return True
    return min(len(one), len(other)) > 3 and one[:2] == other[:2] and likeness(one, other) >= Spelling.WORD
