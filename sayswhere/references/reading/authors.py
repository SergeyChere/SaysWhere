# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Who has signed the work of a reference."""

from __future__ import annotations

import re

from ...text import plainly, whole
from .people import Person, family, is_group, people_in

BEHIND_STROKE = re.compile(
    r"\s*(?:\[[^\]]*\]\s*)?(?:(?<=\s)/|/(?=\s))(?!/)\s*(.+?)(?:\s*//|\s*\[|\.\s+[-\u2013\u2014]|$)"
)
BEGINNING = 80  # characters of a reference in which its people stand, if its title is not found


def authors_of(entry: str, start: int, end: int) -> tuple[list[Person], bool]:
    """The people whom a reference names, its title standing from `start` to `end`: before the title, or, as in "Title /
    A. Smith, B. Roe // Journal", behind a stroke after it."""
    people, more = people_in(entry[:start].rstrip(' "\u201c\u00ab'))
    behind = BEHIND_STROKE.match(entry[end:])
    if not behind:
        return people, more
    named, others = people_in(behind[1])
    return named or people, others or not named and more


def signers(entry: str, title: str) -> list[Person]:
    """The people whom a reference names before its title, without a group."""
    return [one for one in _before(entry, title) if one.words and not is_group(one, alone=False)]


def signer(entry: str, title: str) -> str:
    """The family name of the first person whom a reference names; "" where there is none, or a group comes first."""
    people, first = signers(entry, title), next(iter(_before(entry, title)), None)
    return family(people[0]) if people and first and people[0].said == first.said else ""


def families(entry: str, title: str) -> list[str]:
    """The family names of the first three people of a reference, plainly; of one who stands alone the first name as
    well."""
    people = signers(entry, title)[:3]
    names = [family(one) for one in people]
    if len(people) == 1 and len(people[0].words) == 2:
        names = [" ".join([*(word for word in people[0].words if word != names[0]), names[0]])]
    return [name for one in names if (name := re.sub(r"[^\w\s-]", "", plainly(one)).strip())]


def _before(entry: str, title: str) -> list[Person]:
    place = whole(title, entry)
    return people_in(entry[: place[0]] if place else entry[:BEGINNING])[0]
