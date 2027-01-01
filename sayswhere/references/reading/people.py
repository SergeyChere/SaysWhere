# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 SergeyChere
"""The people whom a reference names."""

from __future__ import annotations

import re
from collections.abc import Iterator
from typing import NamedTuple

from ...text import AND_OTHERS
from ...text import PARTICLES as OF_NAMES

ET_AL = re.compile(  # "and 41 others" as well
    r"(?-i:(?<=[a-z][a-z])et al\.)|(?:(?:\band\s+|&\s*)(?:\d+\s+)?)?"
    rf"\b(?:{AND_OTHERS}|others\b|u\.\s?a\.)|\u2026|\.\.\.",
    re.I,
)
# what stands in the place of a year
UNDATED = r"forthcoming|in press|in prep(?:aration|\.)?|to appear|submitted|accepted|n\.\s?d\."
ASIDE = re.compile(
    rf"\((?:[^()]*\b(?:1[5-9]|20)\d\d[^()]*|{UNDATED}|eds?\.?|editors?|hrsg\.?|ред\.?)\)|\b(?:1[5-9]|20)\d\d[a-z]?\b"
    r"|\beds?\.|\beditors?\b|\bedited by\b|^\s*(?:\[[^\]]{1,20}\]|\(?\d{1,3}[.)])|[*\u2020\u2021\u00a7]",
    re.I,
)
# between two people; "Y." is an initial
JOINS = re.compile(r"\s*(?:;|&|\b(?:and|AND|And|und|et|y|e|и|та)\b(?!\.))\s*")
# "Roe S.andLee K.", out of a PDF
GLUED = re.compile(r"(?<=\.)(?=(?:and|und)[A-Z])|(?<=[a-z])(?=and[A-Z]\.)|(?<=[.a-z]and)(?=[A-Z])|(?<=\.und)(?=[A-Z])")
LOST = "\ufffd"  # a letter of a name that a record has lost
SUFFIX = frozenset("jr sr ii iii iv phd md dr prof".split())
ROMAN = frozenset(("II", "III", "IV"))
# "Smith JA", but not "John A."
SHORTLY = re.compile(
    r"\s*[^\W\d_][\w'\u2019\u2010-]+(?:\s+[^\W\d_][\w'\u2019\u2010-]+)?\s+(?:(?![a-z])[^\W\d_]){1,3}\s*"
)
# in a list also those between the two family names of one person: "Ortega y Gasset"
PARTICLES = OF_NAMES | {"d", "do", "ben", "y", "e", "i", "und"}
GROUPS = frozenset(
    """
team group groups collaboration collaborations consortium institute institution university college school department
ministry office agency commission committee council organization organisation association society federation foundation
bank center centre laboratory laboratories lab labs network project initiative inc ltd llc gmbh corp corporation company
community contributors developers authors press government administration bureau service services union nations world
national international european research ai openai google deepmind centers centres meta microsoft nvidia anthropic
wikipedia github
""".split()
)
# a family name in capitals that looks like initials, and what stands behind it
CAPITALS, LETTERS = re.compile(r"\s*[A-Z]{2,3}\s*"), re.compile(r"\s*[A-Z](?:\.(?:[\s-]*[A-Z]\.)*(?:[\s-]*[A-Z])?)?\s*")
GLUED_INITIAL = re.compile(r"(?<![^\W\d_])([^\W\d_])\.(?=[^\W\d_]{2})")  # "A.B.Smith"
NAME = re.compile(rf"[^\W\d_](?:[^\W\d_]|['\u2019\u02bc`\u00b4.\-\u2010\u2011{LOST}](?=[^\W\d_]))*\.?")
HYPHEN = re.compile(r"[-\u2010\u2011]")


class Person:
    """A name, as a reference or a record has it: its words, and the initials beside them."""

    def __init__(self, said: str, words: list[str], initials: str, family: str = ""):
        self.said, self.words, self.initials = said, words, initials
        self.family = [
            part for word in family.split() for part in HYPHEN.split(word) if part and part.lower() not in PARTICLES
        ]

    @property
    def is_one_word(self) -> bool:
        return len(self.words) == 1 and not self.initials


class Piece(NamedTuple):
    """What stands between two commas, read as a name; `first`: whether it begins another person for sure."""

    one: Person
    first: bool


def is_initials(word: str) -> bool:
    letters = re.sub(r"[.\-\u2010\u2011]", "", word)
    # "J.D.B.J."
    return (0 < len(letters) <= 3 or word.count(".") >= len(letters) - 1) and letters.isalpha() and letters.isupper()


def person(said: str, family: str = "", numbered: bool = False) -> Person | None:
    """A name out of its words; None for what is none. `family` is known of what a record gives apart. Capitals behind a
    family name alone are initials, "Smith MD", "Smith JR", and "Ivanov II" as well, unless he is the second of his name
    (`numbered`)."""
    tokens = _tokens(said, numbered)
    words = [one.strip(".") for one in tokens if not is_initials(one)]
    short = [one for one in tokens if is_initials(one)]
    if not words:
        words, short = _name_in_capitals(short)
    words = _without_particles(words)
    if not words and not short:
        return None
    return Person(" ".join(said.split()), words, "".join(re.findall(r"[^\W\d_]", "".join(short))), family)


def _tokens(said: str, numbered: bool) -> list[str]:
    every = NAME.findall(GLUED_INITIAL.sub(r"\1. ", said))
    tokens = [one for one in every if one.strip(".").lower() not in SUFFIX]
    if len(every) != 2 or tokens != every[:1] or is_initials(every[0]) or not is_initials(every[1]):
        return tokens
    return tokens if numbered and every[1] in ROMAN else every


def _name_in_capitals(short: list[str]) -> tuple[list[str], list[str]]:
    """The word and the initials of "LI X" and "NG A"."""
    names = [one for one in short if len(one) > 1 and one.isalpha()] if len(short) > 1 else []
    return names[:1], [one for one in short if not names or one is not names[0]]


def _without_particles(words: list[str]) -> list[str]:
    """The words without those of "van den" and the like, however the first of several is written: "Van den Berg"."""
    return [
        one
        for one, after in zip(words, [*words[1:], ""])
        if one not in PARTICLES and not (after in PARTICLES and one.lower() in PARTICLES)
    ]


def people_in(said: str) -> tuple[list[Person], bool]:
    """The people whom the beginning of a reference names, and whether it says that there are others."""
    said, others = ET_AL.subn(" ; ", ASIDE.sub(" ", GLUED.sub(" ", said)))
    pieces = [piece for group in JOINS.split(said) for piece in _pieces(group)]
    if _are_family_names(pieces):
        return [piece.one for piece in pieces], others > 0
    return _joined(pieces), others > 0


def _pieces(group: str) -> Iterator[Piece]:
    """What stands between the commas of a group, "Smith, J., Roe, A.", each piece read with regard to its
    neighbours."""
    parts = re.split(r"[,:]", group.rstrip(" ."))
    last = None
    for n, part in enumerate(parts):
        behind = parts[n + 1] if n + 1 < len(parts) else None
        alone_before = last is not None and last.is_one_word
        one = person(part.strip(" ."), numbered=behind is not None and not SHORTLY.fullmatch(behind))
        if not one and alone_before and is_initials(part.strip(" .")):  # "Smith, MD, Jones, AB"
            one = Person(part.strip(" ."), [], re.sub(r"\W", "", part))
        elif not alone_before and behind is not None and CAPITALS.fullmatch(part) and LETTERS.fullmatch(behind):
            one = Person(part.strip(), [part.strip()], "")  # "LI, P. H., WU, F."
        if one:
            yield Piece(one, first=n == 0)
        last = one


def _are_family_names(pieces: list[Piece]) -> bool:
    """Whether these are family names alone, for the last one has no first name: "Roe, Lee, Fox, and Berg"."""
    return (
        len(pieces) > 2
        and all(piece.one.is_one_word for piece in pieces)
        and pieces[-1].first
        and not any(piece.first for piece in pieces[1:-1])
    )


def _joined(pieces: list[Piece]) -> list[Person]:
    """The people whom the pieces make: a family name and what stands behind its comma are one."""
    people, n = [], 0
    while n < len(pieces):
        one, behind = pieces[n].one, pieces[n + 1] if n + 1 < len(pieces) else None
        if behind and not behind.first and _is_one_person(one, behind.one, first=not n):
            said, words = f"{one.said}, {behind.one.said}", [*one.words, *behind.one.words]
            people.append(Person(said, words, behind.one.initials))
            n += 1
        elif one.words:
            people.append(one)
        n += 1
    return people


def _is_one_person(one: Person, behind: Person, first: bool) -> bool:
    """Whether two pieces are "Smith" and "J.", or "Smith" and "John A."."""
    if one.words and not one.initials and not behind.words:
        return True
    return one.is_one_word and len(behind.words) <= 2 and (first or behind.is_one_word or bool(behind.initials))


def is_group(one: Person, alone: bool = True) -> bool:
    """Whether a name is that of a group, or may be: a word that stands `alone`, "Nvidia", unless it is known for a
    family name."""
    parts = (part.lower() for word in one.words for part in re.split(r"[-\u2010]", word))
    if len(one.words) > 5 or any(part in GROUPS for part in parts):
        return True
    return alone and one.is_one_word and not one.family


def family(one: Person) -> str:
    # "Smith, John", "Smith JA"; not "J. A. Smith"
    first = "," in one.said or one.initials and is_initials(one.said.split()[-1])
    return one.words[0 if first else -1]
