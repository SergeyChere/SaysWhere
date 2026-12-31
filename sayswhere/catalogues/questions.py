# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The words of a reference as the services are asked for them."""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import cached_property

from ..references import families, in_full, is_bare, is_paper, title_in, year_in
from ..text import plainly, spelt_out, whole

WORD = re.compile(r"\w+")
FEWEST = 2  # words that a question has to have
LONGEST = 400  # characters of a reference that go out
BEGINNING = 100  # characters of a long list of authors that go out


@dataclass(frozen=True)
class Question:
    """A reference that gives no number, of which the services are asked. `titled`: it is a title and no more."""

    entry: str
    titled: bool = False

    @cached_property
    def title(self) -> str:
        return self.entry if self.titled else title_in(self.entry)

    @cached_property
    def people(self) -> list[str]:
        """The family names of the first three."""
        return families(self.entry, self.title)

    @cached_property
    def year(self) -> int:
        return year_in(self.entry)

    @cached_property
    def is_of_paper(self) -> bool:
        return is_paper(self.entry) or is_bare(self.entry)

    @property
    def has_title(self) -> bool:
        return len(words(self.title)) >= FEWEST


def sent(entry: str) -> str:
    """The words of a reference that go out when it is looked up: 400 characters; of one that begins with a long list of
    authors, the first of them and what stands behind the list. The letters of a journal of astronomy, "A&A", go out as
    its name."""
    said = " ".join(in_full(entry).split())
    if len(said) > LONGEST and (place := whole(title_in(said), said)) and place[0] > BEGINNING:
        said = said[:BEGINNING].rsplit(" ", 1)[0] + " \u2026 " + said[place[0] :]
    return said[:LONGEST]


def phrases(title: str) -> list[str]:
    """A title as the phrases by which it is searched for: the whole, and its two halves, for a word of it may be wrong
    in the reference, and then the other half is still right. A word such as "Let's" parts it, for every service has it
    in its own way."""
    runs = [WORD.findall(part) for part in re.split(r"\w+['\u2019\u02bc]\w+", title)]
    said = max(runs, key=len)
    half = (len(said) + 1) // 2
    return [" ".join(said), *([" ".join(said[:half]), " ".join(said[half:])] if len(said) > 5 else [])]


def long_words(title: str) -> list[str]:
    return sorted({word for word in WORD.findall(plainly(title)) if len(word) > 3})


def words(text: str) -> set[str]:
    return {w for w in WORD.findall(spelt_out(text)) if len(w) > 2}
