# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Entries that begin with a long dash in place of the names of the entry before."""

from __future__ import annotations

import re

from ..files import DRAWN, SAME
from ..references import people_in, title_at
from .entry import Entry
from .patterns import AND, SMALL, UP, YEAR

NAMES_END = re.compile(YEAR.pattern + r"|(?<![" + UP + r"])\.\s|\(|[\"\u201c]")
OTHERS_FOLLOW = re.compile(r"\s*(?:[,;]\s*(?!\(?\d)|and\b|&)")
BESIDE_NAMES = AND | SMALL | {"others", "al", "ed", "eds", "editor", "editors"}


def with_names(entry: str, before: str) -> str:
    """An entry with the names for which a long dash at its beginning stands: those of the entry before, or the first of
    them alone where other names follow it, or where they do not end at a year or a title in quotes. The dash may be a
    line that is drawn, and then the entry begins with the comma behind it, or with "and"."""
    if drawn := DRAWN.match(entry):
        return _with_drawn_names(entry, before, drawn)
    dash = SAME.match(entry)
    end = NAMES_END.search(before[:400]) if dash else None
    if not dash or not end:
        return entry
    names, rest = before[: end.start()].rstrip(" ,;:"), entry[dash.end() :]
    if OTHERS_FOLLOW.match(rest) or {*re.findall(r"(?<![\w'\u2019-])[a-z]\w*", names)} - BESIDE_NAMES:
        names = next(iter(Entry(before).called()), "")
    if not names:
        return entry
    return (names.removesuffix(".") if rest[:1] == "." else names) + rest


def _with_drawn_names(entry: str, before: str, drawn: re.Match) -> str:
    """The same for a dash that is no letter: where nobody else is named behind it, it stands for all the authors of the
    entry before, and else each of them for one, "<line>, <line>, and Rachel Goldman"."""
    at = title_at(before)
    people = [one.said for one in people_in(before[: at[0]])[0]] if at else []
    if not people:
        return entry
    rest = entry[drawn.end() :].lstrip()
    behind = title_at(f"{people[0]}, {rest}")
    if drawn.group()[0] == "," and behind and behind[0] <= len(people[0]) + 2:
        return f"{before[: at[0]].rstrip(' ,;:.')}, {rest}"
    said, rest = [], entry
    while len(said) < len(people) and (found := re.match(r"\s*(,(?:\s*and\b)?|and\b)\s*", rest)):
        comma, word = "," if found[1][0] == "," else "", " and" if found[1].endswith("and") else ""
        said.append(people[len(said)] + comma + word)
        rest = rest[found.end() :]
    return " ".join([*said, rest])
