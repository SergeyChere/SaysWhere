# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Who has signed the work of a reference."""

from __future__ import annotations

import re

from ..text import plainly
from .letters import whole
from .people import Person, family, is_group, people_in


def authors_of(entry: str, start: int, end: int) -> tuple[list[Person], bool]:
    """The people whom a reference names, its title standing from `start` to `end`: before the title, or, as in "Title /
    A. Smith, B. Roe // Journal", behind a stroke after it."""
    people, more = people_in(entry[:start].rstrip(' "\u201c\u00ab'))
    behind = re.match(
        r"\s*(?:\[[^\]]*\]\s*)?(?:(?<=\s)/|/(?=\s))(?!/)\s*(.+?)(?:\s*//|\s*\[|\.\s+[-\u2013\u2014]|$)", entry[end:]
    )
    if behind:
        named, others = people_in(behind[1])
        return named or people, others or not named and more
    return people, more


def signers(entry: str, title: str) -> list[Person]:
    """The people whom a reference names before its title, without a group."""
    place = whole(title, entry)
    return [
        one
        for one in people_in(entry[: place[0]] if place else entry[:80])[0]
        if one.words and not is_group(one, alone=False)
    ]


def signer(entry: str, title: str) -> str:
    """The family name of the first person whom a reference names; "" where there is none, or a group comes first."""
    place, people = whole(title, entry), signers(entry, title)
    first = next(iter(people_in(entry[: place[0]] if place else entry[:80])[0]), None)
    return family(people[0]) if people and first and people[0].said == first.said else ""


def families(entry: str, title: str) -> list[str]:
    """The family names of the first three people of a reference, plainly; of one who stands alone the first name as
    well."""
    people = signers(entry, title)[:3]
    names = [family(one) for one in people]
    if len(people) == 1 and len(people[0].words) == 2:
        names = [" ".join([*(word for word in people[0].words if word != names[0]), names[0]])]
    return [name for one in names if (name := re.sub(r"[^\w\s-]", "", plainly(one)).strip())]
