# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The names by which a text cites."""

from __future__ import annotations

import re

from ..text import plainly
from .patterns import AND, BESIDE, ET_AL, NOT_NAMES, PARTICLES, SHORT, SMALL, UMLAUTS, UP


def forms(word: str) -> set[str]:
    """A name as it may be written elsewhere: Muller and Mueller, for the letter with two dots."""
    word = word.lower().strip(".'\u2019,")
    return {
        plainly(word).replace("ß", "ss").replace("ø", "o").replace("\u2019", "'"),
        plainly(word.translate(UMLAUTS)).replace("\u2019", "'"),
    }


def same_name(cited: str, listed: str) -> bool:
    if forms(cited) & forms(listed):
        return True
    a, b = cited.lower().strip(".,"), listed.lower().strip(".,")
    if not ("Ѐ" <= a[:1] <= "ԯ" and "Ѐ" <= b[:1] <= "ԯ") or min(len(a), len(b)) < 3:
        return False
    common = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
    # a name in another case
    return common >= max(5, min(len(a), len(b)) - 2) or (common == len(b) and len(a) - len(b) <= 2)


def is_name(word: str, known: frozenset | set = frozenset()) -> bool:
    """Whether a word may be a name. "He", "You" and "Will" are words of the language; `known` are those that the list
    of references has as names."""
    bare = word.strip(".'\u2019")
    return bool(re.match("[" + UP + "]", word)) and (
        bare.lower() not in NOT_NAMES or (len(word) > 2 and word.isupper()) or bare in known
    )


def names_that_are_words(entry: str) -> set[str]:
    """The names of an entry's authors that are words of the language as well: "He K, Zhang X", "T. Will". Its initials
    tell."""
    # where the authors end: a stop that no initial has
    end = re.search(r"(?<![" + UP + r"])\.\s|\(|[\"\u201c]", entry[:400])
    names = {a or b for a, b in BESIDE.findall(entry[: end.start() + 1 if end else 400])}
    return {name for name in names if name.lower() in NOT_NAMES | PARTICLES and name.lower() != "in"}


Name = tuple[str, int, int]  # with where it begins and ends
TOKEN = re.compile(r"[^\s,;()\[\]]+|[,;()\[\]]")
LONGEST = 200  # characters in which the names stand
INITIALS = re.compile(r"(?:[" + UP + r"]\w?\.-?)+")
TELLING = re.compile(r"[^\W\d_][^\W\d_a-z.]*[a-zß-\uffff]|[" + UP + "]{3}")  # what is more than initials


def names_before(text: str, stop: int, start: int = 0, known: frozenset | set = frozenset()) -> list[Name]:
    """The names that end right before a place of the text: "Smith", "Smith and Lee", "J. Smith, K. Lee, et al.", "van
    der Berg", "World Health Organization [WHO]"; none if something else stands there."""
    start = max(start, stop - LONGEST)
    before = re.sub(r"['\u2019]s?$", "", text[start:stop].rstrip(" ,(["))
    if others := re.search(r"[\s,]*" + ET_AL + r"$", before):
        before = before[: others.start()]
    names: list[list[re.Match]] = [[]]
    for token in _words_of_names([*TOKEN.finditer(SHORT.sub("", before))], known):
        if token.group() == "," or token.group().lower() in AND:
            names.append([])
        else:
            names[-1].append(token)
    names = [name for name in names if name]
    full = [name for name in names if any(TELLING.search(word.group()) for word in name)]
    return [
        (" ".join(word.group() for word in name), start + name[0].start(), start + name[-1].end())
        for name in full or names[:1]
    ]


def _words_of_names(tokens: list[re.Match], known: frozenset | set) -> list[re.Match]:
    """The words at the end that belong to names, and what joins them, back to the first that does not."""
    taken: list[re.Match] = []
    held: list[re.Match] = []  # small words and commas, kept only when a name stands before them
    for token in reversed(tokens):
        word, small = token.group(), token.group().lower()
        if word == "," or small in AND:
            if not taken or word == "," and held and held[-1].group() == ",":
                break
            held.append(token)
        elif small in SMALL and (taken or word not in known):
            if not taken:
                break
            # "van der" is a part of the name
            (taken if small in PARTICLES and not held else held).append(token)
        elif is_name(word, known) and (not word.endswith(".") or INITIALS.fullmatch(word)):
            taken += [*held, token]
            held = []
        else:
            break
    return sorted(taken, key=lambda token: token.start())


def in_words(text: str) -> str:
    return " ".join(re.findall(r"\w+", plainly(text)))


def acronym(words: list[str]) -> str:
    return "".join(w[0] for w in words if w[:1].isupper()).lower()
