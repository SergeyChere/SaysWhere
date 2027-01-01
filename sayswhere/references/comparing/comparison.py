# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 SergeyChere
"""A reference beside the record of a work."""

from __future__ import annotations

import re
from collections.abc import Iterable

from ...text import plainly, spellings, spelt_out, spread, whole
from ..reading import LOST, WORD, Person, authors_of, is_group, is_paper, is_printed, place_in, title_at, years_in
from .alignment import JOINING, closest
from .differences import Differences, same_hands
from .journals import elsewhere, misplaced
from .limits import Title, Year
from .names import in_one_alphabet, people_of
from .signatures import Signatures, authors, signed_behind
from .spelling import is_misspelt, is_trifle, words_apart

WITHIN = re.compile(r"[,.;]\s*[Ii]n:?\s")
BY = ("by", "par", "von", "m", "mr", "dr")  # words between a title and a name


def compare(work: dict, entry: str) -> Differences:
    """What a reference says otherwise than the record of a work. `work`: "title", "people" (its authors, "Family,
    First" or "First Family") and "year"; "journal", "volume" and "pages" if they are known."""
    return _Comparison(work, entry).differences()


def compare_numbered(work: dict, entry: str) -> tuple[bool | str, Differences]:
    """The same for the work that has the number of a reference; and whether the reference describes another one: its
    title is quite another, and fewer than half of the people whom it names have signed the work. "title" if they have,
    and the two titles have no word in common: a preprint that was renamed has kept one or two."""
    one = _Comparison(work, entry)
    told = one.compared()
    if not one.renamed:
        return False, told
    if one.is_by_others():
        return True, {}
    return ("title", {}) if not one.shares_title() else (False, told)


class _Comparison:
    """`at`: where the title of the reference stands by its form; `place`: where that of the work stands in it."""

    def __init__(self, work: dict, entry: str):
        self.work, self.entry = work, entry
        self.told: Differences = {}
        self.at = title_at(entry)
        self.title = restored(work["title"], entry[slice(*self.at)] if self.at else "")
        self.journal = work.get("journal") or ""
        self.renamed = False  # the reference has quite another title

    def differences(self) -> Differences:
        told = self.compared()
        # of another title the people have to be the same
        return {} if self.renamed and not (same_hands(told) and told["met"] > 1) else told

    def is_by_others(self) -> bool:
        """Whether those whom the reference names have not signed the work. Where nobody could be compared, "CMS
        Collaboration", one of its authors has to stand before the title."""
        if "of" in self.told:
            return not same_hands(self.told)
        before = _plain(WORD.findall(self.entry[: self.place[0]]))
        return not any(called and called <= before for called in map(_called, people_of(self.work)))

    def shares_title(self) -> bool:
        """Whether a word of the title, or its beginning, stands in that of the reference."""
        given = self.entry[slice(*self.place)]
        return bool(_beginnings(self.title) & _beginnings(given))

    def compared(self) -> Differences:
        """All that differs, whatever the title."""
        place = whole(self.title, self.entry)
        differ: list[list[str]] = []
        if not place:
            place, differ = self._closest()
        if not place:
            return {}
        self.place = place
        self._compare_title(differ)
        self._compare_year()
        self._compare_journal()
        if WITHIN.search(self.entry, 0, place[0]):  # "B. Roe, in: A. Lee (Ed.), The book of boats": the book around it
            return self.told
        self._compare_people(authors(self.work))
        return self.told

    def _closest(self) -> tuple[tuple[int, int] | None, list[list[str]]]:
        """Where something like the title stands in the reference, and the words that differ."""
        share, start, end, differ = closest(self.title, self.entry)
        if self.at and self._is_only_misspelt():
            return self.at, words_apart(self.title, self.entry[slice(*self.at)])
        if share >= Title.NEAR:
            return (start, end), differ
        if self.at:
            given = self.entry[slice(*self.at)]
            self.renamed = not self._is_journal(given)
            differ = [[self.title, given]] if self.renamed else differ
        return self.at, differ

    def _is_only_misspelt(self) -> bool:
        """Whether the title is known by its letters alone: that is always told."""
        want, have = _long_words(self.title), _long_words(self.entry)
        return len(want & have) < Title.CHANGED * len(want) and is_misspelt(self.title, self.entry)

    def _is_journal(self, given: str) -> bool:
        """Whether a journal, or next to nothing, stands where others give the title."""
        said = _plain(word for word in WORD.findall(given) if not word.isdigit())
        return len(said) < 3 or said <= _plain(WORD.findall(self.journal))

    def _compare_title(self, differ: list[list[str]]) -> None:
        if differ := [
            pair for pair in differ if not is_trifle(*pair, self.title, self.entry, self.place, self.journal)
        ]:
            self.told["title"] = differ

    def _compare_year(self) -> None:
        if not same_year(self.work, self.entry) and not self.work.get("anew"):
            self.told["year"] = self.work["year"]

    def _compare_journal(self) -> None:
        if other := elsewhere(self.work, self.entry):
            self.told["place"] = other
        elif self.at:
            self.told.update(misplaced(self.work, self.entry))

    def _compare_people(self, people: list[Person]) -> None:
        self._forget_names_in_title(people)
        start = self._people_end(people)
        named, more = authors_of(self.entry, start, self.place[1])
        if people and not named and not more and not re.search(r"[^\W\d_]", self.entry[:start]):
            self._compare_unsigned(people)
        named = [one for one in named if not is_group(one, alone=not more)]  # "Smith et al." is a person
        if named and people and in_one_alphabet(named, people):
            self.told.update(Signatures(self.work, named, people, more).differences())

    def _forget_names_in_title(self, people: list[Person]) -> None:
        """A name may stand before the title with nothing between them, and one behind that of the record, "Memoir on
        boats, by M. Roe": these words are no difference of the titles."""
        if "title" not in self.told:
            return
        known = _plain(word for one in people for word in one.words)
        by = known.union(_plain(WORD.findall(self.entry[: self.place[0]])), BY)
        kept = [
            [theirs, ours]
            for theirs, ours in self.told["title"]
            if theirs and ours or not _plain(WORD.findall(theirs or ours)) <= (by if theirs else known)
        ]
        if kept:
            self.told["title"] = kept
        else:
            del self.told["title"]

    def _people_end(self, people: list[Person]) -> int:
        """Where the title begins by its form, if none of the authors stands between that and where the title of the
        work begins: it is a conference, say."""
        start = self.place[0]
        if not self.at or self.at[0] >= start:
            return start
        between = _spellings(WORD.findall(self.entry[self.at[0] : start]))
        return start if between & _spellings(name for one in people for name in one.words) else self.at[0]

    def _compare_unsigned(self, people: list[Person]) -> None:
        met = signed_behind(people, {*WORD.findall(self.entry[self.place[0] :])} - {*WORD.findall(self.title)})
        if met:
            self.told["met"] = self.told["of"] = met
        elif is_paper(self.entry):  # a page of the web is often signed by nobody
            self.told["unsigned"] = True


def _called(one: Person) -> set[str]:
    """The words by which somebody is known: the family name, or all those of a team."""
    words = WORD.findall(one.said) if is_group(one) else one.family or one.words[-1:]
    return _plain(word for word in words if word.lower() not in JOINING)


def _plain(words: Iterable[str]) -> set[str]:
    return {plainly(word) for word in words}


def _spellings(words: Iterable[str]) -> set[str]:
    return {one for word in words for one in spellings(word)}


def _long_words(text: str) -> set[str]:
    return {spelt_out(word) for word in WORD.findall(text) if len(word) > 2}


def _beginnings(title: str) -> set[str]:
    return {word[:5] for word in _long_words(title) if len(word) > 3}


def restored(title: str, given: str) -> str:
    """The title of a record; as the reference gives it, if nothing differs but letters that the record has lost:
    "M\ufffdwen"."""
    letters = [re.escape(spread(part)[0]) for part in re.split(f"{LOST}+", title)]
    return given if len(letters) > 1 and re.fullmatch(".".join(letters), spread(given)[0]) else title


def same_year(work: dict, entry: str) -> bool:
    """Whether a reference may give the year of a work, give or take one: a preprint is printed up to five years later,
    and a book anew at any time; some journals print a paper two years after they have shown it, and the year is right
    where its page is. True where either has none."""
    years, year = years_in(entry), work.get("year")
    if not year or not years:
        return True
    last = {"preprint": year + Year.PREPRINT, "book": Year.ANY}.get(work.get("kind", ""), year + Year.PAPER)
    if work.get("kind") not in ("preprint", "book") and _gives_first_page(work, entry):
        last += 1
    first = year - _may_be_of_the_year_before(work, entry)
    return any(first <= one <= last for one in years)


def _gives_first_page(work: dict, entry: str) -> bool:
    first = next(iter(re.findall(r"[1-9]\d*", work.get("pages") or "")), "1")
    return str(place_in(entry)[1]) == first != "1"


def _may_be_of_the_year_before(work: dict, entry: str) -> bool:
    """A year before that of arXiv, which knows the day, is that of the conference or the journal which the reference
    names, or the paper has one of the first numbers of January."""
    number = (work.get("ids") or {}).get("arxiv") or ""
    return not number or bool(re.match(r"\d\d01\.0[01]", number)) or is_printed(entry)
