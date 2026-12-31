# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The people whom a reference names."""

from __future__ import annotations

import re

ET_AL = re.compile(
    r"(?-i:(?<=[a-z][a-z])et al\.)|(?:\band\s+|&\s*)?\b(?:et\.?\s+al(?:ii|ia)?\b\.?|others\b|u\.\s?a\."
    r"|и\s+др(?:угие)?\b\.?|та\s+ін\b\.?)|\u2026|\.\.\.",
    re.I,
)
UNDATED = r"forthcoming|in press|to appear|submitted|accepted|n\.\s?d\."  # what stands in the place of a year
ASIDE = re.compile(
    rf"\((?:[^()]*\b(?:1[5-9]|20)\d\d[^()]*|{UNDATED}|eds?\.?|editors?|hrsg\.?|ред\.?)\)|\b(?:1[5-9]|20)\d\d[a-z]?\b|\beds?\.|\beditors?\b|\bedited by\b|^\s*(?:\[[^\]]{{1,20}}\]|\(?\d{{1,3}}[.)])|[*\u2020\u2021\u00a7]",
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
PARTICLES = frozenset(
    "d de da do dos das di del della der den van von zu zur la le el al bin ibn ben ter ten af av y e i und".split()
)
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


def is_initials(word: str) -> bool:
    letters = re.sub(r"[.\-\u2010\u2011]", "", word)
    # "J.D.B.J."
    return (0 < len(letters) <= 3 or word.count(".") >= len(letters) - 1) and letters.isalpha() and letters.isupper()


class Person:
    """A name, as a reference or a record has it: its words, and the initials beside them."""

    def __init__(self, said: str, words: list[str], initials: str, family: str = ""):
        self.said, self.words, self.initials = said, words, initials
        self.family = [
            part
            for word in family.split()
            for part in re.split(r"[-\u2010\u2011]", word)
            if part and part.lower() not in PARTICLES
        ]


def person(said: str, family: str = "", numbered: bool = False) -> Person | None:
    """A name out of its words; None for what is none. `family` is known of what a record gives apart. Capitals behind a
    family name alone are initials, "Smith MD", "Smith JR", and "Ivanov II" as well, unless he is the second of his name
    (`numbered`)."""
    apart = re.sub(r"(?<![^\W\d_])([^\W\d_])\.(?=[^\W\d_]{2})", r"\1. ", said)  # "A.B.Smith"
    every = re.findall(rf"[^\W\d_](?:[^\W\d_]|['\u2019\u02bc`\u00b4.\-\u2010\u2011{LOST}](?=[^\W\d_]))*\.?", apart)
    tokens = [one for one in every if one.strip(".").lower() not in SUFFIX]
    if (
        len(every) == 2
        and tokens == every[:1]
        and not is_initials(every[0])
        and is_initials(every[1])
        and not (numbered and every[1] in ROMAN)
    ):
        tokens = every
    words, short = (
        [one.strip(".") for one in tokens if not is_initials(one)],
        [one for one in tokens if is_initials(one)],
    )
    # "LI X", "NG A"
    if not words and len(short) > 1 and (names := [one for one in short if len(one) > 1 and one.isalpha()]):
        words, short = names[:1], [one for one in short if one is not names[0]]
    # "Van den Berg"
    words = [
        one
        for one, after in zip(words, [*words[1:], ""])
        if one not in PARTICLES and not (after in PARTICLES and one.lower() in PARTICLES)
    ]
    return (
        Person(" ".join(said.split()), words, "".join(re.findall(r"[^\W\d_]", "".join(short))), family)
        if words or short
        else None
    )


def people_in(said: str) -> tuple[list[Person], bool]:
    """The people whom the beginning of a reference names, and whether it says that there are others."""
    said, more = ET_AL.subn(" ; ", ASIDE.sub(" ", GLUED.sub(" ", said)))

    def alone(one):
        return len(one.words) == 1 and not one.initials

    chunks = []  # what stands between two commas, and whether it begins another person for sure
    for group in JOINS.split(said):
        pieces, last = re.split(r"[,:]", group.rstrip(" .")), None
        for n, piece in enumerate(pieces):
            one = person(piece.strip(" ."), numbered=n + 1 < len(pieces) and not SHORTLY.fullmatch(pieces[n + 1]))
            if not one and last and alone(last) and is_initials(piece.strip(" .")):  # "Smith, MD, Jones, AB"
                one = Person(piece.strip(" ."), [], re.sub(r"\W", "", piece))
            # "LI, P. H., WU, F."
            elif (
                n + 1 < len(pieces)
                and CAPITALS.fullmatch(piece)
                and LETTERS.fullmatch(pieces[n + 1])
                and not (last and alone(last))
            ):
                one = Person(piece.strip(), [piece.strip()], "")
            if one:
                chunks.append((one, n == 0))
            last = one
    if (
        len(chunks) > 2
        and all(alone(one) for one, _ in chunks)
        and chunks[-1][1]
        and not any(first for _, first in chunks[1:-1])
    ):
        # "Roe, Lee, Fox, and Berg": family names alone, for the last one has no first name
        return [one for one, _ in chunks], more > 0
    out: list[Person] = []
    n = 0
    while n < len(chunks):
        one = chunks[n][0]
        after = chunks[n + 1] if n + 1 < len(chunks) else None
        if after and not after[1] and one.words and not one.initials and not after[0].words:  # "Smith, J."
            out.append(Person(f"{one.said}, {after[0].said}", one.words, after[0].initials))
            n += 1
        # "Smith, John", "Smith, John A."
        elif (
            after
            and not after[1]
            and alone(one)
            and len(after[0].words) <= 2
            and (not n or alone(after[0]) or after[0].initials)
        ):
            out.append(Person(f"{one.said}, {after[0].said}", [*one.words, *after[0].words], after[0].initials))
            n += 1
        elif one.words:
            out.append(one)
        n += 1
    return out, more > 0


def is_group(one: Person, alone: bool = True) -> bool:
    """Whether a name is that of a group, or may be: a word that stands `alone`, "Nvidia", unless it is known for a
    family name."""
    words = [word.lower() for word in one.words]
    return (
        any(part in GROUPS for word in words for part in re.split(r"[-\u2010]", word))
        or alone
        and len(words) == 1
        and not one.initials
        and not one.family
        or len(words) > 5
    )


def family(one: Person) -> str:
    # "Smith, John", "Smith JA"; not "J. A. Smith"
    first = "," in one.said or one.initials and is_initials(one.said.split()[-1])
    return one.words[0 if first else -1]
