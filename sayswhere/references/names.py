# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Names of a reference beside those of a record."""

from __future__ import annotations

import difflib
import re

from ..text import plainly
from .people import LOST, PARTICLES, Person, person
from .spelling import LIKE, is_turned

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


def forms(word: str) -> set[str]:
    """A name as it may be written elsewhere, without its accents: Muller and Mueller, Novič and Novich."""
    umlauts = word.lower().translate(
        str.maketrans(
            {"ä": "ae", "ö": "oe", "ü": "ue", "ø": "oe", "å": "aa", "ß": "ss", "æ": "ae", "ł": "l", "ð": "d", "ı": "i"}
        )
    )
    # and what English makes of Russian letters
    carons = word.lower().translate(str.maketrans({"č": "ch", "š": "sh", "ž": "zh", "ş": "sh"}))
    return {
        re.sub(r"\W", "", plainly(one).replace("ł", "l").replace("ø", "o").replace("ı", "i").replace("ß", "ss"))
        for one in (word, umlauts, carons)
    }


def agree(given: list[str], short: str, others: list[str], their: str) -> str:
    """Whether the first names of two people may be those of one: "same", "spelling" where they are alike and not the
    same, or "". `given` and `others` are whole ones, `short` and `their` are initials."""
    if not (given or short) or not (others or their):
        return "same"
    ours, theirs = (
        plainly("".join(word[0] for word in given) + short),
        plainly("".join(word[0] for word in others) + their),
    )
    if not given or not others:
        return "same" if {*ours} & {*theirs} else ""
    if any(forms(a) & forms(b) for a in given for b in others) or forms("".join(given)) & forms("".join(others)):
        return "same"
    spelt = ""
    for a in given:
        for b in others:
            short_, long_ = sorted((min(forms(a)), min(forms(b))), key=len)
            common = next((i for i, (x, y) in enumerate(zip(short_, long_)) if x != y), len(short_))
            if (
                common == len(short_)
                or common >= 3
                and len(short_) <= 5
                and len(short_) - common <= 2
                or frozenset((short_, long_)) in NICKNAMES
            ):
                return "same"
            if alike_names(short_, long_):
                spelt = "spelling"
    return spelt


def alike_names(one: str, other: str) -> bool:
    return min(len(one), len(other)) > 2 and (
        difflib.SequenceMatcher(None, one, other, autojunk=False).ratio() >= LIKE or is_turned(one, other)
    )


def people_of(work: dict) -> list[Person]:
    """The authors of a work, as its record names them: "Family, First" or "First Family"."""
    return [
        one
        for name in work.get("people") or []
        if (one := person(name.replace(",", " "), name.split(",")[0] if "," in name else ""))
    ]


HOW = ("", "first name", "spelling", "same")  # how a person of a reference fits one of a record, the best last


def given(words: list[str], family: set[int], initials: str) -> list[str]:
    """The first names among the words of a name, without the particles that stand before the family name: "C. Van Der
    Ven" has none but the initial. "Di Wu" is called Di."""
    rest, begin = [n for n in range(len(words)) if n not in family], min(family, default=0)
    while begin and begin - 1 not in family and words[begin - 1].lower() in PARTICLES:
        begin -= 1
    apart = [words[n] for n in rest if not begin <= n < min(family, default=0)]
    return apart if apart or initials or len(rest) > 1 else [words[n] for n in rest]


def fits(one: Person, other: Person) -> str:
    """How a person of a reference fits one of a record: "same"; "spelling" where the name is alike and not the same;
    "first name" where the family name is the same and the first is another; "" for somebody else."""
    ours = [part for word in one.words for part in re.split(r"[-\u2010\u2011]", word) if part]
    theirs = [part for word in other.words for part in re.split(r"[-\u2010\u2011]", word) if part]
    if not ours or not theirs:
        return ""
    if forms("".join(ours)) & forms("".join(theirs)) or forms("".join(sorted(ours))) & forms("".join(sorted(theirs))):
        return "same"
    for n, (particle, name) in enumerate(zip(theirs, theirs[1:])):
        # "DelMagno" for "Del Magno"
        if particle.lower() in PARTICLES | {"mc", "mac"} and any(forms(particle + name) & forms(word) for word in ours):
            return fits(
                one,
                Person(other.said, [*theirs[:n], particle + name, *theirs[n + 2 :]], other.initials, particle + name),
            )
    if (
        other.family
        and len(ours) == 1
        and one.initials[:1].lower() == plainly(other.family[0])[:1]
        and any(forms(ours[0]) & forms(word) for word in theirs if word not in other.family)
    ):
        return "same"  # the record has the family name for the first one: "Eric, Roe J."
    best = ""
    # "Nguyen Van An" may begin with it, and "Pilar Quist Brandt" sign with the first of two
    families = [other.family] if other.family else [theirs[-1:], theirs[:1], *([word] for word in theirs[1:-1])]
    for family in families:
        whole_ = [n for n, word in enumerate(ours) if any(forms(word) & forms(name) for name in family)]
        held = whole_ or {
            n
            for n in (
                next((n for n, word in enumerate(ours) if alike_names(min(forms(word)), min(forms(name)))), None)
                for name in family
            )
            if n is not None
        }
        if held:
            known = {n for n, word in enumerate(theirs) if any(forms(word) & forms(name) for name in family)}
            how = agree(
                given(ours, {*held}, one.initials), one.initials, given(theirs, known, other.initials), other.initials
            )
            if how or whole_:
                best = max(
                    best, "first name" if not how else "same" if how == "same" and whole_ else "spelling", key=HOW.index
                )
    return "same" if best == "spelling" and SPOILT.search(other.said) else best


def called_there(n: int, fit: list[list[str]], people: list[Person], names: list[str]) -> str:
    """How a record calls the author whom a reference names with another first name: the one with his family name who
    has his place in the list, counted from its beginning or its end, or beside one whom both know; "" if that is
    somebody else, whose family name is as common. `names`: the authors as the record has them, "Family, First"."""

    def knows(i, k):
        return 0 <= i < len(fit) and 0 <= k < len(people) and fit[i][k] in HOW[2:]

    one = next(
        (
            people[k]
            for k, how in enumerate(fit[n])
            if how == HOW[1]
            and (k == n or len(people) - k == len(fit) - n or knows(n - 1, k - 1) or knows(n + 1, k + 1))
        ),
        None,
    )
    return next((name for name in names if one and name.replace(",", " ").split() == one.said.split()), "")


def same_signers(work: dict, named: list[Person]) -> float:
    """How much says that the people whom a reference names have signed a work, whatever its title: 1 for each whose
    first name is written out, a half for one with an initial, and 1 more if nobody else has signed it; 0 if one of them
    has not, or of many a quarter."""
    people = people_of(work)
    met = [
        min(2, *(len(who.words) for who in (one, other))) / 2
        for one in named
        if (other := next((other for other in people if fits(one, other) in HOW[2:]), None))
    ]
    return (
        sum(met) + (len(people) == len(named))
        if met and (len(met) == len(named) or len(met) > 2 and 4 * len(met) >= 3 * len(named))
        else 0.0
    )


def is_crowd(one: Person, people: list[Person]) -> bool:
    """Whether what was read as one person is several of the authors, with no comma between them: "Roe R. Lee S. Fox G"."""
    return (
        len(one.words) > 2
        and sum(
            any(forms(word) & forms(name) for word in one.words for name in other.family or other.words[-1:])
            for other in people
        )
        > 1
    )


def in_one_alphabet(named: list[Person], people: list[Person]) -> bool:
    def latin(some):
        return sum(word[0] < "\u0250" for one in some for word in one.words) * 2 >= sum(len(one.words) for one in some)

    return latin(named) == latin(people)
