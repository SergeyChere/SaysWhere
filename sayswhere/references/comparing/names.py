# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Names of a reference beside those of a record."""

from __future__ import annotations

import re

from ...text import is_turned, likeness, plainly
from ..reading import HYPHEN, LOST, PARTICLES, Person, person
from .limits import Spelling

HOW = ("", "first name", "spelling", "same")  # how a person of a reference fits one of a record, the best last
ANOTHER, OTHER_FIRST_NAME, ALIKE, THE_SAME = HOW
SPOILT = re.compile(rf"[{LOST}\x80-\x9f]")  # a record has lost a letter of a name, or has it in the code of old Windows
NICKNAMES = {
    frozenset(pair.split("/"))
    for pair in """
tom/thomas mike/michael jim/james bill/william will/william bob/robert rob/robert tony/anthony dick/richard rick/richard
ted/edward ted/theodore jack/john hank/henry harry/henry larry/lawrence larry/laurence liz/elizabeth beth/elizabeth
betty/elizabeth peggy/margaret meg/margaret maggie/margaret sasha/alexander sasha/aleksandr misha/mikhail
volodya/vladimir kolya/nikolai dima/dmitry dima/dmitri zhenya/evgeny gene/eugene chuck/charles charlie/charles
jerry/gerald gerry/gerald bert/albert al/albert ron/ronald nate/nathan nate/nathaniel gus/august kate/catherine
kathy/catherine cathy/katherine tina/christina trish/patricia pat/patricia patty/patricia sandy/alexander sandy/sandra
hans/johannes jan/johannes pepe/jose paco/francisco nacho/ignacio aleksandr/alexander aleksandr/alexandre aleksei/alexey
aleksey/alexey yury/yuri yuriy/yuri mikhail/michael piotr/peter pyotr/peter petr/peter pavel/paul evgeny/eugene
ilya/ilia vasily/basil joe/joseph joey/joseph fred/alfred jake/jacob luke/lucas geoff/jeffrey becky/rebecca
lisa/elisabeth abby/abigail libby/elizabeth ollie/oliver ginny/virginia lena/elena katya/ekaterina tanya/tatiana
nadya/nadezhda vanya/ivan slava/vyacheslav vova/vladimir natasha/natalia lyuda/liudmila
""".split()
}
UMLAUTS = str.maketrans(
    {"ä": "ae", "ö": "oe", "ü": "ue", "ø": "oe", "å": "aa", "ß": "ss", "æ": "ae", "ł": "l", "ð": "d", "ı": "i"}
)
CARONS = str.maketrans({"č": "ch", "š": "sh", "ž": "zh", "ş": "sh"})  # what English makes of Russian letters
STROKES = str.maketrans({"ł": "l", "ø": "o", "ı": "i", "ß": "ss"})


def forms(word: str) -> set[str]:
    """A name as it may be written elsewhere, without its accents: Muller and Mueller, Novič and Novich."""
    small = word.lower()
    return {
        re.sub(r"\W", "", plainly(one).translate(STROKES))
        for one in (word, small.translate(UMLAUTS), small.translate(CARONS))
    }


def is_one(one: str, other: str) -> bool:
    return bool(forms(one) & forms(other))


def agree(given: list[str], short: str, others: list[str], their: str) -> str:
    """Whether the first names of two people may be those of one: "same", "spelling" where they are alike and not the
    same, or "". `given` and `others` are whole ones, `short` and `their` are initials."""
    if not (given or short) or not (others or their):
        return THE_SAME
    if not given or not others:
        ours = plainly("".join(word[0] for word in given) + short)
        theirs = plainly("".join(word[0] for word in others) + their)
        return THE_SAME if {*ours} & {*theirs} else ANOTHER
    if any(is_one(a, b) for a in given for b in others) or is_one("".join(given), "".join(others)):
        return THE_SAME
    pairs = [sorted((min(forms(a)), min(forms(b))), key=len) for a in given for b in others]
    if any(_is_shortened(*pair) for pair in pairs):
        return THE_SAME
    return ALIKE if any(alike_names(*pair) for pair in pairs) else ANOTHER


def _is_shortened(short: str, long: str) -> bool:
    """Whether one first name is a short form of the other: "Alex" and "Alexander", "Bill" and "William"."""
    common = next((i for i, (x, y) in enumerate(zip(short, long)) if x != y), len(short))
    if common == len(short) or frozenset((short, long)) in NICKNAMES:
        return True
    return common >= 3 and len(short) <= 5 and len(short) - common <= 2


def alike_names(one: str, other: str) -> bool:
    return min(len(one), len(other)) > 2 and (likeness(one, other) >= Spelling.NAME or is_turned(one, other))


def people_of(work: dict) -> list[Person]:
    """The authors of a work, as its record names them: "Family, First" or "First Family"."""
    return [
        one
        for name in work.get("people") or []
        if (one := person(name.replace(",", " "), name.split(",")[0] if "," in name else ""))
    ]


def given(words: list[str], family: set[int], initials: str) -> list[str]:
    """The first names among the words of a name, without the particles that stand before the family name: "C. Van Der
    Ven" has none but the initial. "Di Wu" is called Di."""
    rest, first = [n for n in range(len(words)) if n not in family], min(family, default=0)
    begin = first
    while begin and begin - 1 not in family and words[begin - 1].lower() in PARTICLES:
        begin -= 1
    apart = [words[n] for n in rest if not begin <= n < first]
    return apart if apart or initials or len(rest) > 1 else [words[n] for n in rest]


def fits(one: Person, other: Person) -> str:
    """How a person of a reference fits one of a record: "same"; "spelling" where the name is alike and not the same;
    "first name" where the family name is the same and the first is another; "" for somebody else."""
    ours, theirs = _parts(one), _parts(other)
    if not ours or not theirs:
        return ANOTHER
    if is_one("".join(ours), "".join(theirs)) or is_one("".join(sorted(ours)), "".join(sorted(theirs))):
        return THE_SAME
    if joined := _with_joined_particle(ours, theirs, other):
        return fits(one, joined)
    if _is_turned_round(one, ours, theirs, other):
        return THE_SAME
    # "Nguyen Van An" may begin with it, and "Pilar Quist Brandt" sign with the first of two
    families = [other.family] if other.family else [theirs[-1:], theirs[:1], *([word] for word in theirs[1:-1])]
    best = max((_by_family(one, ours, other, theirs, family) for family in families), key=HOW.index)
    return THE_SAME if best == ALIKE and SPOILT.search(other.said) else best


def _parts(one: Person) -> list[str]:
    return [part for word in one.words for part in HYPHEN.split(word) if part]


def _with_joined_particle(ours: list[str], theirs: list[str], other: Person) -> Person | None:
    """The person of the record with his particle in one word with the name, if the reference has it so: "DelMagno" for
    "Del Magno"."""
    for n, (particle, name) in enumerate(zip(theirs, theirs[1:])):
        joined = particle + name
        if particle.lower() in PARTICLES | {"mc", "mac"} and any(is_one(joined, word) for word in ours):
            return Person(other.said, [*theirs[:n], joined, *theirs[n + 2 :]], other.initials, joined)
    return None


def _is_turned_round(one: Person, ours: list[str], theirs: list[str], other: Person) -> bool:
    """Whether the record has the family name for the first one: "Eric, Roe J."."""
    if not other.family or len(ours) != 1 or one.initials[:1].lower() != plainly(other.family[0])[:1]:
        return False
    return any(is_one(ours[0], word) for word in theirs if word not in other.family)


def _by_family(one: Person, ours: list[str], other: Person, theirs: list[str], family: list[str]) -> str:
    """How two people fit if the words of `family` are the family name of the one in the record."""
    exactly = {n for n, word in enumerate(ours) if any(is_one(word, name) for name in family)}
    held = exactly or _alike_places(ours, family)
    if not held:
        return ANOTHER
    known = {n for n, word in enumerate(theirs) if any(is_one(word, name) for name in family)}
    how = agree(given(ours, held, one.initials), one.initials, given(theirs, known, other.initials), other.initials)
    if not how:
        return OTHER_FIRST_NAME if exactly else ANOTHER
    return THE_SAME if how == THE_SAME and exactly else ALIKE


def _alike_places(words: list[str], family: list[str]) -> set[int]:
    """Where the words stand that are like those of a family name: "Brand" for "Brandt"."""
    alike = (
        next((n for n, word in enumerate(words) if alike_names(min(forms(word)), min(forms(name)))), None)
        for name in family
    )
    return {n for n in alike if n is not None}


def in_one_alphabet(named: list[Person], people: list[Person]) -> bool:
    return _is_latin(named) == _is_latin(people)


def _is_latin(people: list[Person]) -> bool:
    return sum(word[0] < "\u0250" for one in people for word in one.words) * 2 >= sum(len(one.words) for one in people)
