# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""A place of the text that cites."""

from __future__ import annotations

from dataclasses import dataclass, field

# A source that is meant: "found", the numbers of the sources that it may be, one if that is sure; "at", where it is
# named; "page", the place in it; "unsure", whether the person is to look; "note", where the note stands that names it
Item = dict


@dataclass
class Mark:
    """`how` it is written: "number", "label", "named", "ibid", "note", "field", "address", "title", "link" or
    "unknown". `closed`: it stands apart from the words of the sentence, in brackets, say."""

    span: tuple[int, int]
    how: str
    items: list[Item] = field(default_factory=list)
    closed: bool = False


def mark(span: tuple[int, int], how: str, items: list[Item], closed: bool = False) -> list[Mark]:
    """A mark, if it names anything."""
    return [Mark(span, how, items, closed)] if items else []
