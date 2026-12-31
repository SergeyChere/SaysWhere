# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Where the people of a reference end, and its title begins."""

from __future__ import annotations

import re

from .people import ASIDE, ET_AL, PARTICLES

WORD = re.compile(r"\w+(?:['\u2019\u02bc]\w+)*")
# words of the name of a group that signs a work
SIGNS = frozenset(
    """
team group collaboration consortium institute institutes institution department ministry office agency commission
committee council organization organisation association society foundation centre center centres centers panel
investigators trialists network initiative authority bureau administration board federation
""".split()
)
BETWEEN = frozenset("of for the on in to and at de la du des et und für der".split())
YEAR = r"(?:1[5-9]|20)\d\d[a-z]?"
STOP = re.compile(
    r"(?<=[^\W\d_][^\W\d_])(?<!\b[Vv]s)(?<!\bNo)(?<!\bSt)(?<!\bDr)(?<!\b[Vv]ol)(?<!\bJr)\.+\s+(?=\W*\w)"
    r"|(?<=\bJr)\.\s+(?=[A-Z]\w*\s+[a-z])|[?!]\.?\s+|(?<=[\d)\]\u2019'])\.\s+|\s*//\s*|\s+/\s+"
)
# People with their initials, in all the ways of writing them; a capital is any letter that is no small one, Latin or
# Cyrillic
_BIG = r"[^\W\d_a-zß-öø-ÿа-џ]"
_FAMILY = rf"(?:(?:de|da|do|dos|das|di|del|della|der|den|van|von|vom|zu|zur|la|le|el|al|bin|ibn|ben|ter|ten|af|av)\s+)*(?:[dlDLO]['\u2019])?{_BIG}[\w'\u2019\u02bc-]+(?:\s+(?:(?:de|da|van|von|der|la|di)\s+)*{_BIG}[\w'\u2019-]+){{0,2}}"
_DOTTED = rf"{_BIG}[^\W\d_A-Z]?\.(?:\s?-\s?\w\.|\s?{_BIG}[^\W\d_A-Z]?\.){{0,4}}"
# "Smith, J. A.", "Smith J.", "Smith JA", "Smith J A 2001", "J. A. Smith"
NAMED = [
    re.compile(one)
    for one in (
        rf"{_FAMILY},?\s*{_DOTTED}",
        rf"{_FAMILY},?\s+(?:{_BIG}(?:\s{_BIG}){{1,3}}(?=\s*(?:[,;:(]|{YEAR}\b|(?:and|&|et)\s))|{_BIG}{{1,3}}(?:-{_BIG}{{1,2}})?(?![\w-]))",
        rf"{_DOTTED}\s*{_FAMILY}",
    )
]
# "Ann B. Smith", "J. Ann Roe", "A. Smith"
FULL = re.compile(rf"(?:{_DOTTED}\s*)?{_BIG}[\w'\u2019-]+(?:\s+{_DOTTED})?\s+{_FAMILY}|{_DOTTED}\s*{_FAMILY}")
MIDDLE = re.compile(rf"\s*{_FAMILY}(?:[,;.:]|\s+(?:and|et|und|y|e)\s+{_BIG}|\s*&)")  # "Ann B." may be "Ann B. Smith, "
# how a long word ends that is no abbreviation: "Clustering", not "Endocrinol"
UNCUT = re.compile(r"(?:[aeiouy]|ing|ion|ment|al|(?<!h)er|or|en|ct|(?<!phy)s)$")
STOPPED = re.compile(rf"\s*(?:[.:]|\(?{YEAR}\b|\((?:eds?|editors?|hrsg|dir|red)\b)", re.I)
JUNIOR = re.compile(r",?\s+(?:Jr|Sr|II|III)\b\.?")
NEXT = re.compile(
    r"(?:\.(?=\s+and\s))?\s*(?:[,;]\s*(?:(?:and|und|et|y|e|и)\s+(?!al\b)|&\s*)?|\s(?:and|und|et|y|e|и)\s+(?!al\b)|&\s*)"
)
OTHERS = re.compile(
    r"\s*[,;]?\s*(?:(?:and|&)\s+)?(?:et\.?\s+al(?:ii|ia)?\b\.?|others\b\.?|co-?workers\b|и\s+др\.|та\s+ін\.)", re.I
)
# "J. Appl. Phys. 5, 12", "Nature, vol. 5", "Blood 1997 90: 14": a journal, and its volume; not the year alone, which
# any title may have behind it, nor "Llama 2: Open", nor a book, "Real Boats, vol. 74 of Studies in Ponds"
# "npj 2D Materials", "eLife"
_SAID = (
    r"(?:[A-ZА-Я](?:[\w.&'\u2019/-]*|:(?=\s))|of|and|the|for|in|on|de|des|der|die|du|la|et|und|für|di|journal|letters"
    r"|&|npj|[1-4]D|[a-z][A-Z]\w+)"
)
JOURNAL = re.compile(
    rf"{_SAID}(?:\s+{_SAID}){{0,11}},?\s*(?:\(?(?:[Vv]ol(?:ume|s)?|[Bb]d|[Tt]|Т)\b\.?\s*(?!{YEAR}\b|\d+\s+of\s+[A-Z])\d|(?!{YEAR}\b)[A-Z]?\d+[A-Z]?\s*(?:\(\s*\w|\s\d+\s?[-\u2013]\s?\d|(?<=\s)[A-Z]?\d{{2,6}}\W*$|[,:;]\s*(?:[a-z]{{1,8}}\b\.?\s*){{0,3}}[A-Za-z]?\d)|{YEAR}\s*[;,:(]?\s*(?:[Vv]ol\.?\s*)?\d+\s*(?:[(,:;.]|$)|{YEAR}\s*;\s*(?:\(\d+\)\s*:\s*)?[A-Z]{{0,3}}\d|\(\s*{YEAR}\s*\)\s*,?\s*(?:pp?\.\s*)?\d)"
)
NO_TITLE = re.compile(
    r"\s*(?:[Ii]n:|in\s+(?=(?:the\s+)?[A-Z\d])|Ph\.?\s?D|(?:Doctoral |Master'?s? )?(?:[Tt]hesis"
    r"|[Dd]issertation)\b|[Aa]r[Xx]iv\b(?!:\s+[a-z]+\s+[a-z])|CoRR|bioRxiv|medRxiv|https?:|doi\b|URL\b"
    r"|Available\b|Accessed\b|Retrieved\b|Proc\.|J\.\s|IEEE Trans|ACM Trans)"
)
PLACE = re.compile(
    NO_TITLE.pattern
    + r"|\s*(?:In:?\s|(?:\w+ ){0,3}(?:Proceedings|Journal|Transactions|Annals|Bulletin|Letters|Archives|Quarterly"
    r"|Magazine|Review|Reviews|Conference|Acta)\b|IEEE\b|ACM\b|Advances in\b)"
)
# and what stands behind it, if nothing but a comma parts the people from the title
WHOLE_NAME = re.compile(r"([^,;:]{3,60}?)(?:,\s+(?:(?:and|&)\s+)?|\s+(?:and|&)\s+)")


def is_names(piece: str, first: bool = True) -> bool:
    """Whether a piece of a reference names people, or whoever signs it, and says nothing: the `first` one, or what
    comes after it, where an initial has to show it."""
    said = re.findall(r"\w[\w'\u2019-]*", ET_AL.sub(" ", ASIDE.sub(" ", piece)))
    small = [
        word
        for word in said
        if word[0].islower() and re.split(r"[-'\u2019]", word)[0] not in PARTICLES | {"and", "und", "others"}
    ]
    initials = len(re.findall(r"\b[^\W\d_]\.", piece))
    listed = len(re.findall(r"[,;&]|\band\b", piece)) + 0.5 * initials
    if (
        first
        and 1 < len(said) <= 20
        and any(word.lower() in SIGNS for word in said)
        and not any(word[0].isdigit() for word in said)
        and {*small} <= BETWEEN
    ):
        return True  # "Panel on Prevention of Falls in Older Persons, Society of Geriatrics"
    if (
        any(word[0].isdigit() for word in said)
        or len(small) > (0.13 * len(said) if listed >= 3 else 0)
        or not first
        and not initials
    ):
        return False
    return listed >= 1 and len(said) <= 4.5 * (listed + 1) or first and len(said) <= 3


def is_journal(entry: str, at: int) -> bool:
    """Whether a journal and its volume stand here: "Phys. Rev. B 5, 12"; not a title in capitals and then the journal."""
    found = JOURNAL.match(entry, at)
    # "On Boats and Ponds of the North J. Ponds 5 12-9": no mark tells them apart
    if found and re.search(r"\s\d+\s\d+\s?[-\u2013]\s?\d$", found.group()) and len(WORD.findall(found.group())) > 10:
        return False
    pieces = (
        [piece for part in STOP.split(found.group()) if (piece := [word for word in part.split() if word[0].isalpha()])]
        if found
        else []
    )
    return bool(found) and not any(
        len(piece) > 2 or len(piece[-1].rstrip(".")) > 6 and UNCUT.search(piece[-1].rstrip("."))
        for piece in pieces[:-1]
    )


def people_end(entry: str, begin: int) -> int:
    """Where the people end whom a reference names at its beginning, each with initials; 0 where it begins otherwise."""
    at, end, forms_ = begin, 0, NAMED
    while not is_journal(entry, at):  # "J. Biol. Chem. 5" looks like the name of a person
        name = next(filter(None, (one.match(entry, at) for one in forms_)), None)
        # "Open Ponds, J. Boats 5, 1"
        if (
            not name
            or end
            and (journal := re.search(r",\s+(?=J\.)", name.group()))
            and is_journal(entry, at + journal.end())
        ):
            break
        stop = junior.end() if (junior := JUNIOR.match(entry, name.end())) else name.end()
        others, more, short = OTHERS.match(entry, stop), NEXT.match(entry, stop), name.re is NAMED[1]
        if short and not others and not more and not STOPPED.match(entry, stop):
            break
        if (
            not end
            and name.re is NAMED[0]
            and "," not in name.group()
            and not others
            and not more
            and MIDDLE.match(entry, stop)
        ):
            return 0
        end, forms_ = stop, NAMED[1:2] if short else NAMED[::2]  # "Smith JA", and so they are all
        if others:
            return others.end()
        if not more:
            break
        at = more.end()
    return end


def goes_on_with_names(entry: str, at: int) -> bool:
    """Whether people with their first names stand here, up to the next stop: "Bo Lee, J. Ann Roe, and Cy Fox. A title
    of"."""
    stop, count = STOP.search(entry, at), 0
    while stop and at < stop.start():
        more = NEXT.search(entry, at, stop.start())
        if is_journal(entry, at) or not FULL.fullmatch(entry[at : more.start() if more else stop.start()].strip()):
            return False
        at, count = more.end() if more else stop.start(), count + 1
    if not stop or "/" in stop.group():  # a title and its journal: "Boats // Ponds of the north"
        return False
    behind = entry[stop.end() :]
    return (
        count > 1
        or count == 1
        and not PLACE.match(behind)
        and not is_journal(behind, 0)
        and sum(word.islower() for word in WORD.findall(STOP.split(behind)[0])) > 2
    )


def whole_names_end(entry: str, begin: int) -> int:
    """Where the title begins behind people with their whole names and nothing but commas between them and it, as
    mathematicians write: "Ann B. Roe and Bo Lee, On the boats of paper, J. Ponds 5 (2010), 1-9"; `begin` where the
    entry does not look so."""
    at = begin
    while (found := WHOLE_NAME.match(entry, at)) and FULL.fullmatch(found[1].strip()):
        at = found.end()
    behind = re.split(r",\s", entry[at:], maxsplit=1)[0]
    says = sum(word.islower() and len(word) > 2 for word in WORD.findall(behind)) > 0 and behind[:1].isupper()
    return (
        at
        if at > begin
        and says
        and not PLACE.match(behind)
        and not is_journal(entry, at)
        and re.search(YEAR, entry[at + len(behind) :])
        else begin
    )
