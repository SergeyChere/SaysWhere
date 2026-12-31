# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Citations by number, "[3, 7-9]", and how a text writes them."""

from __future__ import annotations

import re

from ..links import Links
from ..patterns import AND, DASH, GLUED, IN_NUMBERS, INTERVAL, NUMBER, PARTICLES, ROUND
from ..sources import Sources
from ..text import Manuscript
from .marks import Item

LONGEST_RANGE = 60  # sources: "[1-300]" is an interval
SQUARES = re.compile(r"\[(" + NUMBER + r"(?:(?:" + DASH + r"|\s*[,;]\s*)" + NUMBER + r")*)\]")
SQUARES_APART = re.compile(r"(?<![\w)\]])\[(\d[\d,;\s\u2013-]*)\]")  # not glued to a word, as in a program


def numbers_of(said: str) -> list[int]:
    """The numbers of "3, 5" or "7-9"."""
    out: list[int] = []
    for part in re.split(r"[,;]", said):
        ends = [int(n) for n in re.findall(r"\d+", part)]
        is_range = len(ends) == 2 and 0 < ends[1] - ends[0] <= LONGEST_RANGE
        out += range(ends[0], ends[1] + 1) if is_range else ends
    return out


def _counted(marks: list[str]) -> int:
    """How far the numbers of these marks count from one on, in the order in which they come: 1, 2, 1, 3 to three."""
    last = 0
    for n in (n for said in marks for n in numbers_of(said)):
        last += n == last + 1
    return last


class Numbers:
    """`style`: how the text writes the numbers of its sources: "square" in square brackets, "round" in round ones,
    "raised", or "glued", raised once and glued to the word since. `squares`: how many square brackets with numbers
    stand apart from the words, if they count from one."""

    def __init__(self, manuscript: Manuscript, sources: Sources, links: Links):
        self.manuscript, self.sources, self.links = manuscript, sources, links
        self.reading, self.text = manuscript.reading, manuscript.text
        self.raised = {a for a, _ in self.reading.raised}
        self.begins = manuscript.begins()
        body = "".join(f"{line}\n" for _, line in manuscript.body)
        apart = [numbers_of(said) for said in SQUARES_APART.findall(body)]
        self.squares = len(apart) if {1, 2} <= {n for one in apart for n in one} else 0
        self.style = self._style(body)

    # ---- how the text writes them --------------------------------------------------------------------------------

    def _style(self, body: str) -> str:
        """The form with the most marks that name entries of the list. Raised ones that count through half of the list,
        each new one a step further, go before square ones that do not: those are arrays, "[[3, 3], [3, 2]]"."""
        above, square = self._in_square_brackets()
        if _counted(above) >= max(3, 0.5 * len(self.sources.labels)) and _counted(square) < 3:
            square = []
        counts = {
            "square": len(square),
            "raised": len(above),
            "round": sum(self._is_round(m, body) for m in ROUND.finditer(body)),
            "glued": sum(self.are_listed(m[1] or m[2]) for m in GLUED.finditer(body)) if self._may_be_glued else 0,
        }
        best = max(counts, key=lambda style: counts[style])
        return best if counts[best] else "square"

    def _in_square_brackets(self) -> tuple[list[str], list[str]]:
        """The marks in square brackets that name entries, those that were raised, and the others."""
        above, square = [], []
        for m in SQUARES.finditer(self.text[: self.manuscript.end]):
            if self.are_listed(m[1]) and not self.manuscript.is_apart(m.start()):
                (above if m.start() in self.raised else square).append(m[1])
        return above, square

    def _is_round(self, m: re.Match, body: str) -> bool:
        """Whether round brackets hold numbers of sources; a single one has to stand at the end of a clause."""
        at_end = not m[1].isdecimal() or re.match(r"\s*(?:[.,;:]|$)", body[m.end() : m.end() + 9])
        return bool(at_end) and self.are_listed(m[1])

    @property
    def _may_be_glued(self) -> bool:
        """A PDF, and a file with raised numbers, tell which are raised."""
        return not self.reading.at and not self.raised

    def are_listed(self, said: str) -> bool:
        return all(str(n) in self.sources.labels for n in numbers_of(said))

    # ---- what a piece of the text says ---------------------------------------------------------------------------

    def read(self, said: str, at: int) -> list[Item] | None:
        """The numbered sources of "12", "1, 3", "7-9", "12, p. 45", "3, Theorem 2.1" or "1, see also 2"; None for
        anything else. `at`: where it stands."""
        out: list[Item] = []
        for m in IN_NUMBERS.finditer(said):
            if m["other"] or m["place"] and not out:
                return None
            if m["place"]:
                out[-1]["page"] = m["page"] or ""
            elif m["number"] or m["range"]:
                ends, span = [int(n) for n in re.findall(r"\d+", m.group())], (at + m.start(), at + m.end())
                if self._is_interval(ends):
                    return None
                out += self._items(ends, span)
        return out or None

    def _is_interval(self, ends: list[int]) -> bool:
        if 0 in ends and "0" not in self.sources.labels:
            return True
        return len(ends) == 2 and not 0 < ends[1] - ends[0] <= LONGEST_RANGE

    def _items(self, ends: list[int], span: tuple[int, int]) -> list[Item]:
        if len(ends) == 1:
            return [{"found": self.links.decide(self.numbered(ends[0]), *span), "at": span}]
        return [{"found": self.numbered(n), "at": span} for n in range(ends[0], ends[1] + 1)]

    def numbered(self, n: int) -> list[int]:
        return [self.sources.labels[str(n)]] if str(n) in self.sources.labels else []

    # ---- whether a number is that of a source --------------------------------------------------------------------

    def is_label(self, a: int, b: int, start: int) -> bool:
        """Whether a raised number is no source's: it stands before its text, as the number of an address does, or
        behind a name in the line of the authors, which may hold no more than the last one's family name. Where the text
        has begun, such a line is a cell of a table or a point of a list, "Deep Policy Gradient [9]", unless it names
        three people or more. `start`: where the line begins."""
        before, line, late = self.text[start:a], self.manuscript.line_at(start), start > self.begins
        if not before.strip() or before[-1].isspace() and self.text[b : b + 1].isalpha():
            return True
        raised = sum(start <= at < start + len(line) for at in self.raised)
        if start in self.reading.rows or late and raised < 3:
            return False
        words = re.findall(r"[^\W\d_][\w'\u2019-]*", re.sub(r"\[[^\]]*\]", " ", line))
        small = sum(word[0].islower() and word not in AND | PARTICLES for word in words)
        return len(words) > late and small < 0.1 * len(words)

    def is_meant(self, said: str, start: int) -> bool:
        """Whether a number in square brackets may be a source's, and not a piece of a program, of a formula or of a
        finding: "state[748]", "C[, 2]", "[0, 1]", "95% CI [2, 9]"."""
        if not said.strip()[:1].isdecimal() or INTERVAL.search(self.text[max(0, start - 40) : start]):
            return False
        most = max((int(label) for label in self.sources.labels if label.isdecimal()), default=0)
        if most:
            return all(int(n) <= 3 * most + 50 for n in re.findall(r"\d+", said)[:1])
        glued = start > 0 and (self.text[start - 1].isalnum() or self.text[start - 1] in "_)]")
        return not (glued and self.sources.are_listed)

    def counting(self, start: int) -> set[int]:
        """Where the paragraph that begins at `start` counts things in round brackets: "(1) to ask and (2) to tell"
        cites nothing. Numbers inside a clause, from one on, each one more than the last."""
        inside = [*re.finditer(r"\((\d{1,2})\)(?!\s*(?:[.,;:]|$))", self.manuscript.line_at(start))]
        if len(inside) < 2 or [int(m[1]) for m in inside] != [*range(1, len(inside) + 1)]:
            return set()
        return {start + m.start() for m in inside}
