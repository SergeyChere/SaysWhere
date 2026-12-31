# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Words as they are compared: without their endings, their accents and their case."""

from __future__ import annotations

import re
import unicodedata

from .marks import GAP

MIDDLE = "\u00b7\u2219\u22c5"  # the point of a number that stands in the middle of the line, as in The Lancet
# a number is one word: 0.5, 0,5, 0\u00b75, 1,200; 2\u00b710^6 is more
TOKEN = re.compile(r"\d{1,3}(?:,\d{3})+(?!\d)|\d+(?:(?:[.,]|[" + MIDDLE + "](?!10" + GAP + r"?\^))\d+)?|\w+")
# The commonest words of English, Russian and Ukrainian: they join sentences of any subject. The English ones are whole
# words,
# for "ther" is the beginning of "therapy" as well; the others are as keys(), their first four letters.
STOP = frozenset(
    """
the and was were for with within without that this these those from are his her its their them they has have had been
being also into not but one who which whichever while whilst when whenever where wherever whereas whereby wherein after
afterwards then than there thereby therefore therein thereafter such some somewhat sometimes other others otherwise only
over many most mostly more moreover both about during would could это как что так для был была были было его она они под
при без над или все всё уже ещё такж кото явля этот эта эти того чтоб був була були було його вона вони під або вже який
яка які яке цей щоб післ
""".split()
)
ENDING = re.compile(
    r"(?:at(?:ions?|ing|e[ds]?)|ings?|ions?|ments?|ness|[eo]rs?|ed|[ei]s|ly|(?:ic)?al|ive|ic|(?<!s)s|e)$"
)


def key_of(word: str) -> str:
    """A word as it is compared, "" for one that says nothing: an English one without its ending, so that "lowers" and
    "lowered" are one, one of Russian or Ukrainian by its first four letters; a number stays whole, however it is
    written: 1,200 and 1200, 0,5 and 0.50 and 0\u00b75."""
    word = word.lower()
    if word[:1].isdecimal():
        word = on_the_line(word.replace(",", "" if re.fullmatch(r"\d{1,3}(?:,\d{3})+", word) else "."))
        return (word.rstrip("0").rstrip(".") if "." in word else word) if word.replace(".", "").isdecimal() else word
    if len(word) < 3 or (word if word[0] < "Ѐ" else word[:4]) in STOP:
        return ""
    if word[0] >= "Ѐ":
        return word[:4]
    if len(word) == 4 and word[3] == "s" != word[2]:
        return word[:3]
    ending = ENDING.search(word, 4)
    return (word[: ending.start()] if ending else word)[:7]


def on_the_line(text: str) -> str:
    """A text whose numbers have their points on the line, 0.5 for 0\u00b75, each character in its place."""
    return re.sub(f"[{MIDDLE}]", ".", text)


def keys(text: str) -> set[str]:
    return {key for key in map(key_of, TOKEN.findall(text)) if key}


def plainly(text: str) -> str:
    """A text in lower case without accents, so that "Müller" is found where "Muller" is written; the letters of
    formulas are letters."""
    return "".join(c for c in unicodedata.normalize("NFKD", text).lower() if not unicodedata.combining(c))


def short(text: str, limit: int = 300) -> str:
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    return (text[:limit].rsplit(" ", 1)[0] or text[:limit]) + "\u2026"
