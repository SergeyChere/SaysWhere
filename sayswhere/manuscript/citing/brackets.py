# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""What a pair of brackets cites."""

from __future__ import annotations

import re
from collections.abc import Callable

from ..names import names_before
from ..patterns import (
    ET_AL,
    FIRST_PRINT,
    IBID,
    LABEL,
    LEADS,
    NUMBER,
    NUMBERED,
    PART,
    PERIOD,
    PIECES,
    PLACE,
    SHORT,
    SQUARE,
    UNDATED,
    URL,
    YEAR,
)
from .authors import Authors, Name
from .marks import Item, Mark, mark
from .numbers import Numbers

UNKNOWN = re.compile(r"[\s?]*\?[\s?]*|(?:author|citation|ref(?:erence)?)\?", re.I)  # LaTeX, of a source it lacks
NUMBER_AND_WORDS = re.compile("(" + NUMBER + r")\s*[,;(]\D*[^\W\d_]{3}\D*$")  # "3, which nobody has read since"
FEW_SQUARES = 5  # so few numbers in square brackets are intervals, in a text that cites by author and year
MANY = 9  # entries of one year that are no choice for the person
Notes = Callable[[str, tuple[int, int]], list[Item]]


class Pair:
    """A pair of brackets. `inner`: what stands in it; `said`: the same without the words that lead into it, "see,
    e.g.,", and where that stands, `at`; `line`: where the paragraph begins."""

    def __init__(self, m: re.Match, line: int, raised: bool, in_note: bool):
        self.span, self.start, self.line = m.span(), m.start(), line
        self.is_square, self.is_raised, self.in_note = m[1] is not None, raised, in_note
        self.inner = m[1] if self.is_square else m[2]
        lead = LEADS.match(self.inner)
        self.lead = lead.group() if lead else ""
        self.at = m.start(1 if self.is_square else 2) + len(self.lead)
        self.said = FIRST_PRINT.sub(lambda year: " " * len(year[0]), self.inner[len(self.lead) :])

    @property
    def label(self) -> str:
        return self.inner.strip()


class Brackets:
    """`ends`: the notes at the end of the text, the label of each and where it stands; `note`: what a note cites."""

    def __init__(self, numbers: Numbers, authors: Authors, ends: dict[str, tuple[int, int]], note: Notes):
        self.numbers, self.authors, self.ends, self.note = numbers, authors, ends, note
        self.reading, self.text = numbers.reading, numbers.text
        self.sources, self.links = numbers.sources, numbers.links
        self.of_footnotes = {a for a, *_ in self.reading.marks}

    def read(self, m: re.Match, line: int, in_note: bool) -> list[Mark]:
        """What a pair of brackets cites, or what the square ones inside it cite: "(see, e.g., [3])"."""
        marks = []
        for one, sure in self._inside(m):
            for found in self._read(one, line, in_note):
                for item in found.items if not sure else ():
                    item["unsure"] = True
                marks.append(found)
        return marks or self._read(m, line, in_note)

    def _inside(self, m: re.Match) -> list[tuple[re.Match, bool]]:
        """The square brackets inside a pair that may hold numbers of sources, "(see, e.g., [3])", "[e.g. [3], [4]]",
        and whether they surely do. The brackets of a call or of an array hold none, "f(x, pts[1])", "[[1, 2], [3,
        4]]"; nor does an index in a text whose numbers stand apart from the word before them, "(x[1])", though of "(a
        tiller[1])" the person is asked."""
        beside = re.sub(r"\[.*?\]", " ", m[1] or m[2])
        prose = bool(LEADS.match(beside) or re.search(ET_AL, beside))
        if not self.sources.labels:
            return []
        if not prose and (self._is_glued(m.start()) or m[1] and not re.search(r"[^\W\d_]{3}", beside)):
            return []
        apart = self.numbers.style == "raised" or not self.numbers.squares or prose
        found = SQUARE.finditer(self.text, *m.span(1 if m[1] else 2))
        inside = [(one, apart or not self._is_glued(one.start())) for one in found]
        return [(one, sure) for one, sure in inside if sure or self._follows_word(one.start())]

    def _is_glued(self, at: int) -> bool:
        return at > 0 and bool(re.match(r"[\w)\]]", self.text[at - 1]))

    def _follows_word(self, at: int) -> bool:
        return bool(re.search(r"[^\W\d_]{4}$", self.text[max(0, at - 9) : at]))

    def _read(self, m: re.Match, line: int, in_note: bool) -> list[Mark]:
        pair = Pair(m, line, m.start() in self.numbers.raised, in_note)
        for way in (self._unknown, self._label, self._numbers, self._labels, self._ibid, self._address):
            marks = way(pair)
            if marks is not None:
                return marks
        if YEAR.match(pair.said.lstrip()) and not pair.lead:
            return self._behind_names(pair)
        return self._undated(pair) or self._pieces(pair)

    # ---- each of these gives None where the brackets are of another kind, and [] where they cite nothing ----------

    def _unknown(self, pair: Pair) -> list[Mark] | None:
        return mark(pair.span, "unknown", [{"found": []}], closed=True) if UNKNOWN.fullmatch(pair.label) else None

    def _label(self, pair: Pair) -> list[Mark] | None:
        """ "[smi20]"."""
        n = self.sources.labels.get(pair.label.lower())
        if n is None or pair.label.isdecimal():
            return None
        return mark(pair.span, "label", [{"found": self.links.decide([n], *pair.span)}], closed=True)

    def _labels(self, pair: Pair) -> list[Mark] | None:
        """ "[Smi20, Lee19, p. 5]"."""
        labels = self.sources.labels
        if not pair.is_square or all(label.isdecimal() for label in labels):
            return None
        parts = [(part.group().strip(), pair.at + part.start()) for part in re.finditer(r"[^,;]+", pair.said)]
        named = [(part, at) for part, at in parts if part.lower() in labels or LABEL.fullmatch(part)]
        if not named or named[0][0] != parts[0][0]:
            return None
        places = filter(None, (re.search(PLACE, part, re.I) for part, _ in parts))
        page, items = next((found["page"] or "" for found in places), ""), []
        for part, at in named:
            n, span = labels.get(part.lower()), (at, at + len(part))
            items.append({"found": self.links.decide([] if n is None else [n], *span), "at": span, "page": page})
        return mark(pair.span, "label", items, closed=True)

    def _ibid(self, pair: Pair) -> list[Mark] | None:
        if not IBID.match(pair.inner):
            return None
        place = re.search(PLACE, pair.inner, re.I)
        page = (place["page"] or "") if place else ""
        return mark(pair.span, "ibid", [{"found": "ibid", "page": page}], closed=True)

    def _address(self, pair: Pair) -> list[Mark] | None:
        """It is read as an address."""
        said = pair.said.strip()
        return [] if URL.fullmatch(said) or NUMBERED.fullmatch(said) else None

    # ---- numbers -------------------------------------------------------------------------------------------------

    def _numbers(self, pair: Pair) -> list[Mark] | None:
        items = self.numbers.read(pair.said, pair.at) or self._number_and_words(pair)
        if items is None:
            return None
        if pair.is_raised and self.numbers.is_label(*pair.span, pair.line):
            return []
        if pair.is_square and not pair.is_raised and not self.numbers.is_meant(pair.said, pair.start):
            return []
        if self._is_note(pair):
            place = self.ends[pair.label]
            items = [{**item, "at": pair.span, "note": [*place]} for item in self.note(pair.label, place)]
            return mark(pair.span, "note", items, closed=True)
        return mark(pair.span, "number", items, closed=True) if self._cites_by_number(pair, items) else []

    def _number_and_words(self, pair: Pair) -> list[Item] | None:
        """ "[3, which nobody has read since]": the person is asked."""
        if not pair.is_square or self.numbers.style != "square":
            return None
        first = NUMBER_AND_WORDS.match(pair.said)
        n = self.sources.labels.get(first[1]) if first else None
        return None if n is None else [{"found": [n], "unsure": True}]

    @property
    def _are_raised(self) -> bool:
        """Whether the text cites its sources by raised numbers."""
        return self.numbers.style == "raised" and bool(self.sources.labels)

    def _is_mark_of_footnote(self, pair: Pair) -> bool:
        """Whether a raised number belongs to a footnote, which cites nothing."""
        if not pair.is_raised or pair.in_note or pair.start not in self.of_footnotes:
            return False
        return not (self.numbers.style == "raised" and pair.label in self.sources.labels)

    def _is_note(self, pair: Pair) -> bool:
        """Whether a number is that of a note at the end."""
        if pair.in_note or pair.label not in self.ends or self._are_raised or self._is_mark_of_footnote(pair):
            return False
        return pair.is_raised or pair.is_square and not self.sources.labels

    def _cites_by_number(self, pair: Pair, items: list[Item]) -> bool:
        labels = self.sources.labels
        if self._is_mark_of_footnote(pair):
            return False
        if pair.is_raised and not self._are_raised:
            # the mark of a note that is not there, or of an address
            return not labels and bool(self.reading.notes or self.ends or self.sources.are_listed)
        if pair.is_square:
            return bool(labels) or not self.sources.are_listed or self.numbers.squares >= FEW_SQUARES
        if re.search("ref", pair.lead, re.I):
            return True
        named = self.numbers.style == "round" and any(item["found"] for item in items)
        return named and pair.start not in self.numbers.counting(pair.line)

    # ---- authors and years ---------------------------------------------------------------------------------------

    def _names_before(self, pair: Pair) -> list[Name]:
        return names_before(self.text, pair.start, pair.line, self.authors.known)

    def _behind_names(self, pair: Pair) -> list[Mark]:
        """ "Smith et al. (2020, p. 15)"."""
        names, year = self._names_before(pair), YEAR.match(pair.said.lstrip())
        if not names:
            if not PART.match(pair.said.lstrip(), year.end()):
                return []
            fit = self.authors.of_year(year[1])  # "(2017, Section 5.2)", the name a sentence back
            return mark(pair.span, "named", [{"found": fit if len(fit) < MANY else [], "unsure": True}], closed=True)
        between = SHORT.sub("", re.sub(ET_AL, "", self.text[names[-1][2] : pair.start]).rstrip())
        if re.search(r"[^\s'\u2019s]", between):
            return []
        first, *others = PIECES.finditer(pair.said)
        items = self.authors.years(names, first.group(), pair.at)
        if not any(item["found"] for item in items) and not self._cites_nobody_known(pair, names, first.group(), year):
            return []
        # "Smith (2018; see also Lee, 2020)"
        items += [item for one in others for item in self.authors.part(one.group(), pair.at + one.start())]
        return mark((items[0].get("from", names[0][1]), pair.span[1]), "named", items)

    def _cites_nobody_known(self, pair: Pair, names: list[Name], first: str, year: re.Match) -> bool:
        """Whether names and a year that fit no entry are a citation, and not a time, "(2010-2014)"."""
        if not re.fullmatch(r"[\s\w,.\u2013:-]*", first) or PERIOD.match(pair.said.lstrip(), year.end()):
            return False
        return self.authors.say_so(self.text[names[0][1] : pair.start])

    def _undated(self, pair: Pair) -> list[Mark]:
        """ "Smith (in press)", "Inc. (n.d.-a)"."""
        found = UNDATED.match(pair.inner.lstrip())
        names = self._names_before(pair) if found else []
        if not names or self.text[names[-1][2] : pair.start].strip():
            return []
        span = names[0][1], pair.span[1]
        items = self.authors.undated(names, found[0], "", span)
        return mark(span, "named", items) if items[0]["found"] else []

    def _pieces(self, pair: Pair) -> list[Mark]:
        pieces = PIECES.finditer(pair.said)
        items = [item for one in pieces for item in self.authors.part(one.group(), pair.at + one.start())]
        return mark(pair.span, "named", items, closed=True)
