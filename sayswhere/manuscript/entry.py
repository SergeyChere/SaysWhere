# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""An entry of the list of references, as a citation by author and year looks for it."""

from __future__ import annotations

import re

from .names import acronym, in_words, same_name
from .patterns import PARTICLES, SMALL, UP, YEAR

WORD = re.compile(r"[^\W_]['\u2019\w.-]*")
# "(2018)", "2018;", ", 2018."
YEAR_OF_ENTRY = re.compile(r"\(((?:1[6-9]|20)\d\d)[a-z]?\)|[,.;]\s*((?:1[6-9]|20)\d\d)[a-z]?\s*(?:[;.,:)]|$)")
INITIAL = re.compile(r"(?:[" + UP + r"]\.?){1,3}")
FIRST_AUTHOR = re.compile(r"[^,;:(\"\u201c]{3,60}?(?=[,;(]|\s+(?:and|&)\s)")
READ, BEGINNING, NAMES = (
    600,
    300,
    120,
)  # characters of an entry in which its words, its title and its first author stand


class Entry:
    def __init__(self, text: str):
        self.text = text
        # each word with the character behind it
        self.words = [(m.group(), text[m.end() : m.end() + 1]) for m in WORD.finditer(text[:READ])]
        self.years = {(m[1], m[2] or "") for m in YEAR.finditer(text)}  # with their letters, "2020a"
        self.said = in_words(text[:BEGINNING])
        first = YEAR_OF_ENTRY.search(text)
        self.year = (first[1] or first[2]) if first else ""

    def called(self) -> list[str]:
        """What a text may call this entry by: its first author's family name, or the whole name of an organisation, a
        site or a book without an author."""
        words = self._first_words()
        capitals = [word for word in words if word.isupper() and len(word) > 2]
        while len(words) > 1 and words[-1].lower() in SMALL:  # but "Das, S." and "Van, T." are names
            words.pop()
        names = dict.fromkeys((" ".join(words), *self._behind_given_name(), *capitals[:1]))
        return [name for name in names if len(name) > 1 and name.lower() not in ("the", "a", "an", "in")]

    def _first_words(self) -> list[str]:
        """The words with a capital at the beginning, up to a comma or an initial."""
        out: list[str] = []
        for m in re.finditer(r"[^\W\d_][\w'\u2019-]*", self.text[:NAMES]):
            word, after = m.group(), self.text[m.end() : m.end() + 1]
            initial = len(word) == 1 or word.isupper() and len(word) < 3
            if out if initial else not (word[0].isupper() or word.lower() in SMALL):
                break
            if not initial:
                out.append(word)
            if after and after in ",;:(" or after == "." and not initial:
                break
        return out

    def _behind_given_name(self) -> list[str]:
        """The family name in "Anna B. Smith, Carl Roe"."""
        until = FIRST_AUTHOR.match(self.text)
        if not until or not re.search(r"\b[" + UP + r"]\.", until.group()):
            return []
        return re.findall(r"[" + UP + r"][\w'\u2019-]{2,}", until.group())[-1:]

    def begins_with(self, name: str) -> bool:
        """Whether this name stands first in the entry, or after the given names or their initials."""
        said = name.split()
        want = [word.strip(":;") for word in said if len(word.strip(".")) > 1 and not INITIAL.fullmatch(word)] or said
        if name.isupper() and 1 < len(name) < 9 and " " not in name and self._is_shortened(name):
            return True
        if any(self._is_first(some) for some in (want, want[-1:], want[:1])):
            return True
        return len(want) > 2 and self._begins_with_letters_of(want)

    def _is_shortened(self, name: str) -> bool:
        """Whether capitals stand for the organisation that begins the entry, "WHO"."""
        capitals = acronym([word for word, _ in self.words[:12]])
        return capitals.startswith(name.lower()) or f"({name})" in self.text[:BEGINNING]

    def _begins_with_letters_of(self, want: list[str]) -> bool:
        first = self.words[0][0] if self.words else ""
        return first.isupper() and first.lower() == acronym(want)

    def _is_first(self, want: list[str]) -> bool:
        """Whether these words are the family name of the first author."""
        for i in range(min(5, len(self.words) - len(want) + 1)):
            if all(same_name(word, self.words[i + k][0]) for k, word in enumerate(want)):
                return True
            word, after = self.words[i]
            if after == "," or not (word[0].isupper() or word.lower() in PARTICLES):
                break  # the first author's names are over
        return False

    def holds(self, name: str) -> bool:
        words = [word for word in name.split() if len(word.strip(".")) > 2] or name.split()
        return any(same_name(words[-1], word) or same_name(words[0], word) for word, _ in self.words)
