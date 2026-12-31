# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Titles with mistakes of the pen in them."""

from __future__ import annotations

import difflib
import re

from ..text import plainly
from .beginnings import WORD, is_journal
from .letters import spelt_out, spread
from .titles import title_at, title_in

# what stands between two words of a reference where a title begins,
BEFORE = re.compile(r"[.?!;:,)\d\u201c\u201d\"\u00ab\u00bb]")
AFTER = re.compile(r"[.?!;,(\[\u201c\u201d\"\u00ab\u00bb]|//|\s[-\u2013\u2014]\s")  # and where it ends
LONGEST = 60  # words of a title that are compared
# another one of these is no other title
JOINING = frozenset("a an the and of for in on to with by from at via using through towards toward".split())
LIKE = 0.8  # how alike two spellings of one word are at least, or two names (difflib)
SAME, NEAR = 0.92, 0.6  # of the words of two titles, this share is common to them: the same title, and one like it
# of the letters of a title, so many at most are otherwise where it is misspelt: three of 36, and "lake" is no misspelt
# "river"
SLIPS = 1 / 12
ROMAN_NUMBERS = {roman: str(n) for n, roman in enumerate("I II III IV V VI VII VIII IX X XI XII".split(), 1)}


def alike(one: str, other: str) -> bool:
    """Whether two words are one word: spelled otherwise, or in the plural."""
    return (
        one == other
        or min(len(one), len(other)) > 3
        and one[:2] == other[:2]
        and difflib.SequenceMatcher(None, one, other, autojunk=False).ratio() >= LIKE + 0.05
    )


def closest(title: str, entry: str) -> tuple[float, int, int, list[list[str]]]:
    """The piece of a reference that is most like a title: how alike they are, where the piece stands, and the words
    that differ, those of the title and those of the reference."""
    words = [*WORD.finditer(title)][:LONGEST]
    want = [m.group() for m in words]
    have = [(spelt_out(m.group()), m.start(), m.end()) for m in WORD.finditer(entry)]
    stops = (
        [n for n in range(1, len(have)) if re.search(r"[.?!]\W*\s", entry[have[n - 1][2] : have[n][1]])]
        if not re.search(r"[.?!]\s+\w", title)
        else []
    )
    plain, best = [spelt_out(word) for word in want], (0.0, 0, 0)
    for first in range(len(have)) if want else ():
        if have[first][0] in plain[:4]:
            window = [
                word for word, _, _ in have[first : min([first + len(want) + 1, *(n for n in stops if n > first)])]
            ]
            blocks = [
                b for b in difflib.SequenceMatcher(None, plain, window, autojunk=False).get_matching_blocks() if b.size
            ]
            same = sum(b.size for b in blocks)
            if blocks and same / len(want) > best[0]:
                best = (same / len(want), first + blocks[0].b, first + blocks[-1].b + blocks[-1].size - 1)
    if not best[0]:
        return 0.0, 0, 0, []
    _, first, last = best
    # The piece goes on to the stops around it, or to where the title of the reference ends by its form: a word may have
    # been
    # changed at its beginning or its end.
    at, between = title_at(entry) or (0, len(entry)), lambda n: entry[have[n][2] : have[n + 1][1]]
    while first and have[first][1] > at[0] and not BEFORE.search(between(first - 1)) and len(have[first - 1][0]) > 1:
        first -= 1
    while (
        last + 1 < len(have)
        and have[last][2] < at[1]
        and not AFTER.search(between(last))
        and have[last + 1][0] != "in"
        and not have[last + 1][0].isdecimal()
        and not is_journal(entry, have[last + 1][1])
    ):
        last += 1
    piece = [entry[a:b] for _, a, b in have[first : last + 1]]
    # "A name: what it is", as a whole, and either half alone
    marks = [
        n
        for n in range(1, len(want))
        if re.search(r":|\s[-\u2013\u2014]\s", title[words[n - 1].end() : words[n].start()])
    ]
    best = (0.0, [])
    for a, b in [(0, len(want)), *((0, n) for n in marks), *((n, len(want)) for n in marks)]:
        pairs, same = [], 0
        for kind, i, j, k, m in difflib.SequenceMatcher(
            None, plain[a:b], [spelt_out(word) for word in piece], autojunk=False
        ).get_opcodes():
            left, right = plain[a + i : a + j], [spelt_out(word) for word in piece[k:m]]
            if (
                kind == "equal"
                or "".join(left) == "".join(right)
                or left
                and len(left) == len(right)
                and all(map(alike, left, right))
                or JOINING.issuperset([*left, *right])
            ):
                same += len(left)
            else:
                pairs.append([" ".join(want[a + i : a + j]), " ".join(piece[k:m])])
        best = max(best, (2 * same / (b - a + len(piece)), pairs), key=lambda one: one[0])
    return best[0], have[first][1], have[last][2], best[1]


def words_apart(title: str, given: str) -> list[list[str]]:
    """The words of a misspelt title that differ from those of the work; the whole of both where many do, or where they
    are cut otherwise."""
    ours, theirs, out = WORD.findall(title), WORD.findall(given), []
    for kind, i, j, k, m in difflib.SequenceMatcher(
        None, [*map(spelt_out, ours)], [*map(spelt_out, theirs)], autojunk=False
    ).get_opcodes():
        if kind != "equal" and not JOINING.issuperset(map(spelt_out, [*ours[i:j], *theirs[k:m]])):
            out += (
                [[one, other] for one, other in zip(ours[i:j], theirs[k:m])]
                if j - i == m - k
                else [[" ".join(ours[i:j]), " ".join(theirs[k:m])]]
            )
    return out if len(out) < 4 and all(len(one.split()) < 4 for pair in out for one in pair) else [[title, given]]


def is_trifle(theirs: str, ours: str, title: str, entry: str, place: tuple[int, int], journal: str) -> bool:
    """Whether words that differ say nothing: they are cut otherwise, "γ γ", or spelt as in England; one is a Roman
    number; the record has a letter of a formula twice, or not at all, or the number of the paper before its title, or
    that of a book of Princeton behind it; or they belong to what stands behind the title in the reference, the name of
    the journal, say."""
    one, other = ("".join(spelt_out(word) for word in WORD.findall(text)) for text in (theirs, ours))
    if (
        one == other
        or spread(theirs)[0] == spread(ours)[0] != ""
        or ROMAN_NUMBERS.get(theirs) == ours
        or ROMAN_NUMBERS.get(ours) == theirs
        or in_america(one) == in_america(other)
    ):
        return True
    if ours and theirs:
        return False
    if ours:
        return all(
            len(word) < 2 or word.isdecimal() or plainly(word) in map(plainly, WORD.findall(journal))
            for word in WORD.findall(ours)
        )
    return (
        all(len(word) < 3 and word in WORD.findall(entry[slice(*place)]) for word in WORD.findall(theirs))
        or bool(re.fullmatch(r"[IVXLC]+|\d{1,3}", theirs))
        and title.startswith(theirs)
        or bool(re.fullmatch(r"AM \d+(?: Volume \d+)?", theirs))
        or spread(entry[place[1] : place[1] + 3 * len(theirs)])[0].startswith(spread(theirs)[0])
    )


def in_america(word: str) -> str:
    """A word as it is spelt there: "modelling" is "modeling", and "behaviour" "behavior"."""
    for britain, america in (
        ("ll", "l"),
        ("our", "or"),
        ("is", "iz"),
        ("ys", "yz"),
        ("ae", "e"),
        ("oe", "e"),
        ("tre", "ter"),
        ("ogue", "og"),
        ("dgement", "dgment"),
        ("ence", "ense"),
        ("amme", "am"),
    ):
        word = word.replace(britain, america)
    return word


def apart(one: str, other: str) -> int:
    """How many letters have to be changed, added or left out to make one text of another (Levenshtein), counted as
    Myers does (1999): a column of the table is two numbers, whose bits say where the count goes up and where it goes
    down."""
    places: dict[str, int] = {}
    for n, letter in enumerate(one):
        places[letter] = places.get(letter, 0) | 1 << n
    every, last = (1 << len(one)) - 1, 1 << len(one) >> 1
    up, down, count = every, 0, len(one)
    for letter in other if one else ():
        same = places.get(letter, 0) | down
        level = ((same & up) + up ^ up) | same
        right, left = down | ~(level | up) & every, up & level
        count += bool(right & last) - bool(left & last)
        right, left = (right << 1 | 1) & every, left << 1 & every
        up, down = left | ~(same | right) & every, right & same
    return count if one else len(other)


def is_turned(one: str, other: str) -> bool:
    """Whether two letters that stand side by side have changed places: "thye"."""
    unlike = [n for n, (a, b) in enumerate(zip(one, other)) if a != b]
    return (
        len(one) == len(other)
        and len(unlike) == 2
        and unlike[1] == unlike[0] + 1
        and one[unlike[0]] == other[unlike[1]]
        and one[unlike[1]] == other[unlike[0]]
    )


def is_misspelt(title: str, entry: str) -> bool:
    """Whether the title that a reference gives is this one with mistakes of the pen: a few letters are otherwise,
    however either is cut into words, "purific ation"; or a letter or two of any of its words, "thye". Another word is
    no mistake of the pen, unless it is a little one, or says once more what stands before it, "Structural intervention
    distance (SID)"."""
    at, given = title_at(entry), title_in(entry)
    if not at or not given:
        return False
    ours, theirs = ([plainly(word) for word in WORD.findall(one)] for one in (title, given))
    if len(theirs) < len(ours) <= 2 * len(theirs):  # a stop in the midst of the title: "HYSYS.Plant"
        longer = [plainly(word) for word in WORD.findall(entry[at[0] :])[: len(ours)]]
        if is_same_text(ours, longer):
            return True
    return is_same_text(ours, theirs)


def is_same_text(ours: list[str], theirs: list[str]) -> bool:
    want, said = "".join(ours), "".join(theirs)
    most = max(len(want), len(said))
    unlike = apart(want, said) if min(len(want), len(said)) > 0.6 * most else most
    if most > 15 and unlike <= SLIPS * most or unlike > 0.4 * most:
        return unlike <= SLIPS * most

    def same(one, other):
        return apart(one, other) <= (len(one) > 2) + (len(one) > 4) or is_turned(one, other)

    at, initials = 0, "".join(word[0] for word in ours)
    for word in theirs:
        while at < len(ours) and ours[at] in JOINING and not same(ours[at], word):
            at += 1
        if at < len(ours) and same(ours[at], word):
            at += 1
        elif word not in JOINING and not (len(word) > 1 and word in initials):
            return False
    return len(ours) > 2 and JOINING.issuperset(ours[at:])
