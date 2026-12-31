# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""How the words of a language are compared, whatever their endings."""

from __future__ import annotations

import re
from typing import Protocol

MIDDLE = "\u00b7\u2219\u22c5"  # the point of a number that stands in the middle of the line, as in The Lancet
# the commonest words, which join sentences of any subject
ENGLISH_STOP = frozenset(
    (
        "the and was were for with within without that this these those from are his her its their them they has have had "
        "been being also into not but one who which whichever while whilst when whenever where wherever whereas whereby "
        "wherein after afterwards then than there thereby therefore therein thereafter such some somewhat sometimes other "
        "others otherwise only over many most mostly more moreover both about during would could"
    ).split()
)
# those of Russian and Ukrainian by their first four letters
SLAVIC_STOP = frozenset(
    (
        "это как что так для был была были было его она они под при без над или все всё уже ещё такж кото явля этот эта "
        "эти того чтоб був була були було його вона вони під або вже який яка які яке цей щоб післ"
    ).split()
)
ENDING = re.compile(
    r"(?:at(?:ions?|ing|e[ds]?)|ings?|ions?|ments?|ness|[eo]rs?|ed|[ei]s|ly|(?:ic)?al|ive|ic|(?<!s)s|e)$"
)
FROM_CYRILLIC = "Ѐ"  # the first letter that is not Latin or Greek
LONGEST = 7  # so many letters at most tell a word of English


class Form(Protocol):
    """The words of one language, or of several that are alike; it keeps nothing. To add a language, write such a class
    and put it into FORMS before those that know more words."""

    @staticmethod
    def knows(word: str) -> bool:
        """Whether a word, in small letters, is one of this language."""

    @staticmethod
    def key(word: str) -> str:
        """What a word has in common with its other forms; "" for one that says nothing."""


class Number:
    """A number stays whole, however it is written: 1,200 and 1200, 0,5 and 0.50 and 0\u00b75."""

    @staticmethod
    def knows(word: str) -> bool:
        return word[:1].isdecimal()

    @staticmethod
    def key(word: str) -> str:
        parts = "" if re.fullmatch(r"\d{1,3}(?:,\d{3})+", word) else "."
        word = on_the_line(word.replace(",", parts))
        if "." not in word or not word.replace(".", "").isdecimal():
            return word
        return word.rstrip("0").rstrip(".")


class Slavic:
    """Russian and Ukrainian: the first four letters. Whatever is written in other letters is compared so as well."""

    @staticmethod
    def knows(word: str) -> bool:
        return word[:1] >= FROM_CYRILLIC

    @staticmethod
    def key(word: str) -> str:
        return "" if len(word) < 3 or word[:4] in SLAVIC_STOP else word[:4]


class English:
    """A word without its ending, so that "lowers" and "lowered" are one."""

    @staticmethod
    def knows(word: str) -> bool:
        return True

    @staticmethod
    def key(word: str) -> str:
        if len(word) < 3 or word in ENGLISH_STOP:
            return ""
        if len(word) == 4 and word[3] == "s" != word[2]:
            return word[:3]
        ending = ENDING.search(word, 4)
        return (word[: ending.start()] if ending else word)[:LONGEST]


FORMS: tuple[type[Form], ...] = (Number, Slavic, English)


def on_the_line(text: str) -> str:
    """A text whose numbers have their points on the line, 0.5 for 0\u00b75, each character in its place."""
    return re.sub(f"[{MIDDLE}]", ".", text)
