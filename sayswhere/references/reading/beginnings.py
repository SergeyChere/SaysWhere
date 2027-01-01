# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 SergeyChere
"""Where the people of a reference end, and its title begins."""

from __future__ import annotations

import re

from .patterns import STOP, WORD, YEAR
from .people import ASIDE, ET_AL, PARTICLES
from .venues import PLACE, is_journal

# words of the name of a group that signs a work
SIGNS = frozenset(
    """
team group collaboration consortium institute institutes institution department ministry office agency commission
committee council organization organisation association society foundation centre center centres centers panel
investigators trialists network initiative authority bureau administration board federation academy academies
contributors developers
""".split()
)
BETWEEN = frozenset("of for the on in to and at de la du des et und für der".split())
# People with their initials, in all the ways of writing them; a capital is any letter that is no small one, Latin or
# Cyrillic
_BIG = r"[^\W\d_a-zß-öø-ÿа-џ]"
_SMALL = (
    r"(?:de|da|do|dos|das|dal|dalla|di|du|del|della|der|den|van|von|vom|zu|zur|la|las|le|los|el|al|bin|ibn|ben|ter|ten|op"
    r"|het|in|['\u2019]t|af|av)"
)
_FAMILY = (
    rf"(?:{_SMALL}\s+)*"
    rf"(?:[dlDLO]['\u2019])?{_BIG}[\w'\u2019\u02bc-]+"
    rf"(?:\s+(?:(?:de|da|van|von|der|la|di)\s+)*{_BIG}[\w'\u2019-]+){{0,2}}"
)
_DOTTED = rf"{_BIG}[^\W\d_A-Z]?\.(?:\s?-\s?\w\.|\s?{_BIG}[^\W\d_A-Z]?\.){{0,4}}"
_BEHIND = rf"(?:(?:\s{_SMALL})+(?=[,;.(]|\s(?:[(&]|and\b)))?"  # "Smith, J. A. van der,"
# "Smith, J. A.", "Smith J.", "Smith JA", "Smith J A 2001", "J. A. Smith"
NAMED = [
    re.compile(one)
    for one in (
        rf"{_FAMILY},?\s*{_DOTTED}{_BEHIND}",
        rf"{_FAMILY},?\s+(?:{_BIG}(?:\s{_BIG}){{1,3}}(?=\s*(?:[,;:(]|{YEAR}\b|(?:and|&|et)\s))"
        rf"|{_BIG}{{1,3}}(?:-{_BIG}{{1,2}})?(?![\w-]))",
        rf"{_DOTTED}\s*{_FAMILY}",
    )
]
# "Ann B. Smith", "J. Ann Roe", "A. Smith"
FULL = re.compile(rf"(?:{_DOTTED}\s*)?{_BIG}[\w'\u2019-]+(?:\s+{_DOTTED})?\s+{_FAMILY}|{_DOTTED}\s*{_FAMILY}")
MIDDLE = re.compile(rf"\s*{_FAMILY}(?:[,;.:]|\s+(?:and|et|und|y|e)\s+{_BIG}|\s*&)")  # "Ann B." may be "Ann B. Smith, "
STOPPED = re.compile(rf"\s*(?:[.:]|\(?{YEAR}\b|\((?:eds?|editors?|hrsg|dir|red)\b)", re.I)
JUNIOR = re.compile(r",?\s+(?:Jr|Sr|II|III)\b\.?|(?<=\b[JS]r)\.")
NEXT = re.compile(
    r"(?:\.(?=\s+and\s))?\s*(?:[,;]\s*(?:(?:and|und|et|y|e|и)\s+(?!al\b)|&\s*)?|\s(?:and|und|et|y|e|и)\s+(?!al\b)|&\s*)"
)
OTHERS = re.compile(
    r"\s*[,;]?\s*(?:(?:and|&)\s+(?:\d+\s+)?)?(?:et\.?\s+al(?:ii|ia)?\b\.?|others\b\.?|co-?workers\b|и\s+др\.|та\s+ін\.)",
    re.I,
)
# and what stands behind it, if nothing but a comma parts the people from the title
WHOLE_NAME = re.compile(r"([^,;:]{3,60}?)(?:,\s+(?:(?:and|&)\s+)?|\s+(?:and|&)\s+)")
OPENS = re.compile(r"(?:The|An?|On|How|Why|What|Towards?)\s")  # a title, and no name
JOURNAL_BEHIND = re.compile(r",\s+(?=J\.)")  # "Open Ponds, J. Boats 5, 1"


def is_names(piece: str, first: bool = True) -> bool:
    """Whether a piece of a reference names people, or whoever signs it, and says nothing: the `first` one, or what
    comes after it, where an initial has to show it."""
    said = re.findall(r"\w[\w'\u2019-]*", ET_AL.sub(" ", ASIDE.sub(" ", piece)))
    small = [word for word in said if word[0].islower() and not _joins_names(word)]
    if any(word[0].isdigit() for word in said):
        return False
    if first and _is_institution(said, small):
        return True
    initials = len(re.findall(r"\b[^\W\d_]\.", piece))
    listed = len(re.findall(r"[,;&]|\band\b", piece)) + 0.5 * initials
    if len(small) > (0.13 * len(said) if listed >= 3 else 0) or not first and not initials:
        return False
    return listed >= 1 and len(said) <= 4.5 * (listed + 1) or first and len(said) <= 3


def _joins_names(word: str) -> bool:
    """Whether a word in small letters may stand in a name, or between two: a particle, or an initial."""
    return re.split(r"[-'\u2019]", word)[0] in PARTICLES | {"and", "und", "others"} or len(word) == 1 and word != "a"


def _is_institution(said: list[str], small: list[str]) -> bool:
    """Whether the words are such as "Panel on Prevention of Falls in Older Persons, Society of Geriatrics", or "The
    boatpy development team"."""
    if not 1 < len(said) <= 20 or not any(word.lower() in SIGNS for word in said):
        return False
    return {*small} <= BETWEEN or len(said) <= 5 and said[-1].lower() in SIGNS


def people_end(entry: str, begin: int) -> int:
    """Where the people end whom a reference names at its beginning, each with initials; 0 where it begins otherwise."""
    at, end, ways = begin, 0, NAMED
    while not is_journal(entry, at):  # "J. Biol. Chem. 5" looks like the name of a person
        name = next(filter(None, (way.match(entry, at) for way in ways)), None)
        if not name or end and _runs_into_journal(entry, at, name):
            break
        stop = junior.end() if (junior := JUNIOR.match(entry, name.end())) else name.end()
        others, more = OTHERS.match(entry, stop), NEXT.match(entry, stop)
        if not others and not more and name.re is NAMED[1] and not STOPPED.match(entry, stop):
            break
        if not end and not others and not more and _goes_on(entry, name, stop):
            return 0
        end, ways = stop, NAMED[1:2] if name.re is NAMED[1] else NAMED[::2]  # "Smith JA", and so they are all
        if others or not more:
            return others.end() if others else end
        at = more.end()
    return end


def _runs_into_journal(entry: str, at: int, name: re.Match) -> bool:
    journal = JOURNAL_BEHIND.search(name.group())
    return bool(journal) and is_journal(entry, at + journal.end())


def _goes_on(entry: str, name: re.Match, stop: int) -> bool:
    """Whether "Ann B." is only the beginning of "Ann B. Smith"."""
    return name.re is NAMED[0] and "," not in name.group() and bool(MIDDLE.match(entry, stop))


def goes_on_with_names(entry: str, at: int) -> bool:
    """Whether people with their first names stand here, up to the next stop: "Bo Lee, J. Ann Roe, and Cy Fox. A title
    of"."""
    stop, count = STOP.search(entry, at), 0
    if not stop:
        return False
    while at < stop.start():
        more = NEXT.search(entry, at, stop.start())
        if is_journal(entry, at) or not FULL.fullmatch(entry[at : more.start() if more else stop.start()].strip()):
            return False
        at, count = more.end() if more else stop.start(), count + 1
    if "/" in stop.group():  # a title and its journal: "Boats // Ponds of the north"
        return False
    return count > 1 or count == 1 and _is_title(entry[stop.end() :])


def _is_title(behind: str) -> bool:
    """Whether what stands behind a single name is a title, for the name could be one as well."""
    said = STOP.split(behind)[0]
    return (
        not PLACE.match(behind) and not is_journal(behind, 0) and sum(word.islower() for word in WORD.findall(said)) > 2
    )


def whole_names_end(entry: str, begin: int) -> int:
    """Where the title begins behind people with their whole names and nothing but commas between them and it, as
    mathematicians write: "Ann B. Roe and Bo Lee, On the boats of paper, J. Ponds 5 (2010), 1-9"; `begin` where the
    entry does not look so."""
    at = begin
    while (found := WHOLE_NAME.match(entry, at)) and FULL.fullmatch(found[1].strip()):
        at = found.end()
    if at == begin:
        return begin
    behind = re.split(r",\s", entry[at:], maxsplit=1)[0]
    says = OPENS.match(behind) or behind[:1].isupper() and re.search(rf"\b(?!{_SMALL}\b)[a-z]{{3,}}\b", behind)
    if not says or PLACE.match(behind) or is_journal(entry, at) or not re.search(YEAR, entry[at + len(behind) :]):
        return begin
    return at
