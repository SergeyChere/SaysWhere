# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 SergeyChere
"""The title of a reference."""

from __future__ import annotations

import re
from collections.abc import Iterator
from typing import NamedTuple

from ...text import MONTH
from .beginnings import FULL, goes_on_with_names, is_names, people_end, whole_names_end
from .patterns import STOP, WORD, YEAR
from .people import UNDATED
from .publishers import ABBREVIATED, HOUSE, PRESS
from .venues import NO_TITLE, PLACE, is_journal, is_place

QUOTED = re.compile(
    r"(?:[\u201c\u00ab\u201e]|\"(?=\S))([^\u201c\u201d\"\u00ab\u00bb]{8,400})[\u201d\"\u00bb\u201c]"
    r"|(?<!\w)[\u2018']([^\u2018\u2019']{20,300})[,.?!]?[\u2019'](?!\w)"
)
QUOTE = re.compile('[\u201c\u201d"\u00ab\u00bb]')
_WORD = r"\W?[^\W\d_][\w'\u2019-]*"
_BETWEEN_NAMES = r"(?:and|et|und|y|e|i|de|den|der|van|von|del|della|da|di|dos|la|le|ter|zu)\b|d['\u2019]"
# an initial, and what no name can be: "Lee K. Videos and their", "Lee K. Deep Learning For Cats", not "K. Lee, A."
INITIAL = re.compile(
    rf"(?<=\b[^\W\d_])\.\s+(?=(?!{_BETWEEN_NAMES})[a-z]|{_WORD}"
    rf"(?:\s*:\s|\s+and\s+(?:[a-z]|{_WORD}\s+{_WORD}\s+{_WORD}[\s:])|\s+(?!{_BETWEEN_NAMES})"
    rf"(?:[a-z\d(]|{_WORD}(?:[:?!]|\s+(?!{_BETWEEN_NAMES})\w[\w'\u2019-]*(?!\.?,)))))"
)
COLON = re.compile(rf"[^:]{{3,}}?(?:\b[^\W\d_]\.|\bal\.?|\(\s*{YEAR}\s*\))\s*:\s+")  # "Smith, J., Roe, B.: A title"
_IN_BRACKETS = rf"\s*(?:(?:{MONTH}|{UNDATED})\b\.?,?\s*)?{YEAR}[^()]{{0,20}}"  # "2016-present", "May 2021"
# "Jane Smith. 2020. ", "Smith, J. (2020). "
DATED = re.compile(
    # "GLM-5 Team" may have signed it, "Institute of Ponds (IP)", or "Bo Roe (Eds.)"; and "and 41 others"
    r"((?:[^():\d]|(?<=[^\W_][\w-])\d|\d+(?=\s+others\b)|\((?:[Ee]ds?\.?|[A-Z][\w&-]{1,11})\)){3,}?)"
    rf"[.,;]\s*(?:{YEAR}|\[?n\.\s?d(?:\.\])?)[.:]\s+"
    rf"|((?:[^():]|\([Ee]ds?\.?\)){{3,}}?)\({_IN_BRACKETS}\)\s*[.,:]?\s*"
)
LEFT_OUT = re.compile(r"\.\s?\.\s?\.|\u2026")  # "Roe, A., ... Lee, B.", for the people who are not named
LAST_ONE = re.compile(rf"{LEFT_OUT.pattern}|&\s|and\s")  # what stands before the last of the people
# the last of the people: what looks like one more behind it is a title, "Ann Roe and Bo Lee. Deep Ponds"
CLOSED = re.compile(
    r"(?:\band|&)\s+[^\W\d_a-z][\w'\u2019-]+\s+(?:[^\W\d_]\.\s+)*[^\W\d_a-z][\w'\u2019-]+$|\bet\.?\s+al$"
)
# what stands between the people and the title: a stop, a year
BEHIND = re.compile(
    r"(?:\s*,?\s*\(?\b(?:eds?|editors?|hrsg|dir|red|ред)\b\.?\)?)?"
    rf"(?:\s*[,.]?\s*\({_IN_BRACKETS}\)\s*[.,:;]?\s*"
    rf"|\s*[,.]?\s*\(?\s*\b{YEAR}(?:,?\s*{MONTH}\b\.?(?:\s*\d{{1,2}})?)?\s*\)?\s*[.,:;]?\s*"
    rf"|\s*[,.]?\s*\((?:{UNDATED})\)\s*[.,:;]?\s*|\s*[.,:;]\s*|\s+)",
    re.I,
)
# what is no part of a title
BESIDE = re.compile(
    r",\s+(?=[Ii]n:?\s+(?:Proc|[A-Z0-9])|[Vv]ol(?:ume|\.)?\s*\d+\s+of\s+[A-Z]|(?:Proceedings|Proc\."
    r"|Transactions)\s|(?:doi|DOI)\b|(?:\d+(?:st|nd|rd|th)|first|second|third|fourth|fifth|sixth|seventh|eighth"
    r"|ninth|tenth|rev(?:ised)?\.?)\s+[Ee]d)|\s+(?=https?://|[Aa]r[Xx]iv(?!\s+(?!e?-?print|preprint|abs\b)[a-z]))"
    r"|,\s+(?=\d{4}\.\d{5}\b)|\u201d(?=\s)"
)
# the words are parted for sure, or capitals in a row could be cut in a million ways
LAST = re.compile(r"[,;]\s+((?:(?:[A-Z][\w.&'\u2019-]*|of|and|the|for)(?:\s+|$))+)$")
IN_BRACKETS = re.compile(r"\s+\(([^()]{3,90})\)?$")
OPEN = re.compile(r"\s*\([^()]*$")  # "Boats and ponds (Vol", "Boats and ponds (pp": the volume, the pages
TAIL = re.compile(  # a year behind nothing but a space is a part of it: "A census of ponds 2010"
    rf"(?:[,.;]\s*{YEAR}\b\)?|\s*\(\s*{YEAR}\b\)?"
    r"|[,.;]?\s*(?:\b(?:vol(?:ume|\.)?|no\.|pp?\.)\s*\d+\S*|\[[^\]]*\]"
    r"|\((?:\d+(?:st|nd|rd|th)|rev(?:ised)?|first|second|third)\s+ed[^)]*\)"
    rf"|\b{MONTH}\b\.?(?:\s+\d{{1,2}})?(?:,?\s+{YEAR}\b)?))+\s*[.,]*$",
    re.I,
)
LATEX = re.compile(r"\\[\"'`^~=.uvHcdbkr](?:\s*\{(\w)\}|(?<=[\"'`^~=.])(\w))")  # "Sch\\"olkopf", as BibTeX has it
# in a title in small letters only names have a capital: it has ended, or a journal, a series or a publisher follows
NEW_PIECE = re.compile(
    r",\s+(?=[A-Z](?![IVX]*\b)|(?:to appear|in press|preprint|submitted|accepted|unpublished|forthcoming)\b)"
)
SIGNED = re.compile(r"(?:[\w'\u2019/+-]+,?\s+){1,4}[Cc]ollaborations?,\s+")  # as particle physicists write it
LEAD = re.compile(r"\s*(?:\[[^\]]{1,20}\]|\(?\d{1,3}[.)])\s+")  # the number of a reference in its list
# a sentence of small words stands before the year: "Smith, J. Boats of paper and ponds. 2020."
SENTENCE = re.compile(rf"\.\s+[^.]*\b(?!{_BETWEEN_NAMES})[a-z]{{3,}}[^.]*$")
WITHOUT_STOP = re.compile(rf",\s+|(?<=[a-z])\s+(?=(?:{ABBREVIATED})\.)")  # "flows J. Stat. Phys. 133 435-47"
QUESTIONS = ("A", "An", "On", "How", "What", "Why", "Towards", "Toward")
LONGEST = 30  # words of a title that are searched for


def title_at(entry: str) -> tuple[int, int] | None:
    """Where the title of a reference stands, as far as its form tells: in quotation marks; or behind the authors, or
    the year behind them, up to the next stop, or the journal. None where there is none, as in "O. Virtanen, Agron. 3,
    44-50 (1999)"."""
    return _in_quotes(entry) or _Unquoted(entry).title()


def title_in(entry: str) -> str:
    """The words of the title that a reference gives; "" where there is none."""
    entry = LATEX.sub(r"\1\2", entry)
    at = title_at(entry)
    return " ".join(WORD.findall(entry[slice(*at)])[:LONGEST]) if at else ""


def _in_quotes(entry: str) -> tuple[int, int] | None:
    quoted = QUOTED.search(entry)
    if not quoted or not _is_title(quoted[1] or quoted[2], entry[: quoted.start()].rstrip()):
        return None
    n = 1 if quoted[1] else 2
    start, end = quoted.start(n), quotes_end(entry, quoted.start(n)) if n == 1 else quoted.end(n)
    return start, start + len(entry[start:end].rstrip(" ,."))


def _is_title(said: str, before: str) -> bool:
    """Whether what stands in quotation marks is a title: one word may be a word of the title, as in "The meaning of
    "likely" in talk", or a title behind the people."""
    words = WORD.findall(said)
    return len(words) > 1 or len(words) == 1 and len(words[0]) > 6 and before[-1:] in tuple(".,:;)")


def quotes_end(entry: str, begin: int) -> int:
    """Where the quotation marks close that have opened before `begin`, those of a word inside left out: "The meaning of
    "likely" in talk"."""
    marks = [m.start() for m in QUOTE.finditer(entry[begin : begin + 400])]
    inside = 0
    for at in marks:
        if at and _opens(entry, begin + at):
            inside += 1
        elif not inside:
            return begin + at
        else:
            inside -= 1
    return begin + next((at for at in marks if at > 7), 0)


def _opens(entry: str, at: int) -> bool:
    return entry[at - 1].isspace() and at + 1 < len(entry) and not entry[at + 1].isspace()


class _Stop(NamedTuple):
    """A place where a title may end: where it does, where the next piece begins, and whether it `asks` a question."""

    at: int
    behind: int
    asks: bool


class _Unquoted:
    """A reference without quotation marks: first its people, then its title, up to a stop."""

    def __init__(self, entry: str):
        self.entry = entry
        lead = LEAD.match(entry)
        self.begin = lead.end() if lead else 0
        signed = SIGNED.match(entry, self.begin)
        self.is_signed = bool(signed) and not people_end(entry, signed.end())  # and nobody is named
        self.begin = signed.end() if signed else self.begin

    def title(self) -> tuple[int, int] | None:
        for start, by_commas in self._starts():
            end = self._end(start)
            # behind people with whole names nothing but commas may stand, and one may end the title as well
            if by_commas and (piece := NEW_PIECE.search(self.entry, start, end)):
                end = piece.start()
            said = _without_publisher(self._up_to_journal(start, end))
            # more people: "Bo Lee, C. Roe, D. Fox, and E. Holm" was read in the wrong pairs
            if said and (":" in said or not is_names(said, first=False)):
                return None if self._is_none(said, start) else (start, start + len(said))
        return None

    def _starts(self) -> Iterator[tuple[int, bool]]:
        """Where the title may begin, the likeliest first, and whether nothing but a comma parts it from the people."""
        if self.is_signed:
            yield self.begin, True
        ways = (self._behind_initials, self._behind_colon, self._behind_year, self._behind_whole_names)
        yield from filter(None, (way() for way in (*ways, self._behind_pieces)))
        after = whole_names_end(self.entry, self.begin)
        yield after, after > self.begin

    def _behind_initials(self) -> tuple[int, bool] | None:
        """ "Roe, J., Lee, B. The title", where each of the people has his initials."""
        people = people_end(self.entry, self.begin)
        behind = BEHIND.match(self.entry, people) if people else None
        if not behind:
            return None
        mark = behind.group().strip()
        if self.entry[people - 1] != "." and not mark and not self.entry[:people].endswith("others"):
            return None
        at = behind.end()
        if mark in ("", ",") and (goes_on_with_names(self.entry, at) or self._go_on_to_the_year(at)):
            return None
        after = whole_names_end(self.entry, behind.end()) if mark == "," else 0  # "J. Roe, Bo Lee, A title"
        return max(after, behind.end()), after > behind.end()

    def _behind_colon(self) -> tuple[int, bool] | None:
        colon = COLON.match(self.entry, self.begin)
        return (colon.end(), False) if colon and is_names(colon[0].rstrip(": ")) else None

    def _go_on_to_the_year(self, at: int) -> bool:
        """Whether more people stand here: ", ... Roe, A. (2020)", ", & Ponds Team. (2020)", or others behind one who
        gives no more than a nickname."""
        dated = DATED.match(self.entry, at)
        return bool(dated) and (bool(LAST_ONE.match(self.entry, at)) or is_names(dated[1] or dated[2], first=False))

    def _behind_year(self) -> tuple[int, bool] | None:
        dated = DATED.match(self.entry, self.begin)
        if not dated:
            return None
        named = LEFT_OUT.split(dated[1] or dated[2])[0]
        said = SENTENCE.search(named) or any(CLOSED.search(named, 0, m.start()) for m in STOP.finditer(named))
        return (dated.end(), False) if is_names(named) and not said else None

    def _behind_whole_names(self) -> tuple[int, bool] | None:
        """ "Ann Roe and Bo Lee, The title, J. Ponds 5 (2010)", where no stop comes before the next comma, and nobody
        else behind it."""
        after = whole_names_end(self.entry, self.begin)
        piece, following = [*self.entry[after:].split(", ", 2), ""][:2]
        if after == self.begin or STOP.search(piece) or INITIAL.search(piece):
            return None
        if FULL.fullmatch(following) or re.match(rf"(?:and|&)\s+{FULL.pattern}", following):
            return None
        return after, True

    def _behind_pieces(self) -> tuple[int, bool] | None:
        """Behind the last of the pieces between stops that hold nothing but names."""
        stops = {
            (m.end(), m.start(), way is STOP) for way in (STOP, INITIAL) for m in way.finditer(self.entry, self.begin)
        }
        start = self.begin
        for after, before, stopped in sorted(stops):
            if not is_names(self.entry[start : before + 1], start == self.begin):
                break
            closed = CLOSED.search(self.entry, start, before)
            if stopped or not goes_on_with_names(self.entry, after):  # "Ann F. Lee Roe and Bo Fox. A title"
                start = after
            if stopped and closed:
                break
        return (start, False) if start > self.begin else None

    def _end(self, start: int) -> int:
        """The next stop, unless a question goes on behind it; or what is no part of a title before that."""
        found = [m for way in (STOP, INITIAL) for m in way.finditer(self.entry, start + 3)]
        stops = sorted(
            _Stop(m.start() + (m[0][0] in "?!"), m.end(), m[0][0] in "?!" and "." not in m[0]) for m in found
        )
        end = len(self.entry)
        for stop, following in zip(stops, [*stops[1:], _Stop(end, end, False)]):
            more = self.entry[stop.behind : following.at]
            if not (goes_on(more) if stop.asks else self._is_name(start, stop.at) and _explains(more)):
                end = stop.at
                break
        beside = BESIDE.search(self.entry, start, end)
        return beside.start() if beside else end

    def _is_name(self, start: int, end: int) -> bool:
        """Whether a title would be a single word."""
        return len(self.entry[start:end].split()) == 1

    def _up_to_journal(self, start: int, end: int) -> str:
        marks = WITHOUT_STOP.finditer(self.entry[start : end + 1])
        place = next((m.start() for m in marks if is_journal(self.entry, start + m.end())), None)
        said = TAIL.sub("", self.entry[start : start + place if place else end])
        return OPEN.sub("", said).rstrip(" .,;:")

    def _is_none(self, said: str, start: int) -> bool:
        """Whether what was found is no title: too little, a journal, or the rest of the names."""
        words = [word for word in WORD.findall(said) if len(word) > 1 and not word[0].isdigit()]
        if len(words) < 2 and not (len(said) > 6 and said[:1].isupper()):
            return True
        if NO_TITLE.match(said) or is_journal(self.entry, start) or is_place(said):
            return True
        return len(said) < 30 and bool(re.search(r"\bet\.? al$", said))


def _without_publisher(said: str) -> str:
    """A title without "Oslo University Press" behind it, or "(Oslo University Press, 2001)"."""
    while last := LAST.search(said) or IN_BRACKETS.search(said):
        if not PRESS.search(last[1]) and not HOUSE.search(last[1]):
            break
        said = said[: last.start()]
    return said


def _explains(piece: str) -> bool:
    """Whether what stands behind the name of a program is the title still: "Boatpy. A library of small boats"."""
    if PLACE.match(piece) or PRESS.search(piece) or "http" in piece:
        return False
    return sum(word.islower() and len(word) > 3 for word in WORD.findall(piece)) > 1


def goes_on(piece: str) -> bool:
    """Whether what stands behind a question mark is still the title: "Forgery? Investigating Replication in Models"."""
    said = WORD.findall(piece)
    if len(said) < 3 or PLACE.match(piece) or re.search(r"\d", piece):
        return False
    telling = any(word.islower() and word not in ("of", "and", "the", "for", "in") for word in said)
    return telling or len(said) > 4 or said[0] in QUESTIONS
