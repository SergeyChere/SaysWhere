# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 SergeyChere
"""Whether a work is the one of a reference."""

from __future__ import annotations

import re

from ...references import (
    Differences,
    Person,
    Title,
    closest,
    compare,
    compare_numbered,
    is_misspelt,
    same_hands,
    same_signers,
    title_at,
    title_in,
    year_in,
)
from ...text import plainly, whole
from ..questions import WORD, words
from ..services import PART, Record
from .agreement import of_that_year, same_people, same_place

# what names a work and says nothing of it: an address, a number, and the day when somebody looked
NAMES_ONLY = re.compile(
    r"https?://\S+|\b(?:doi:?\s*)?10\.\d{4,9}/\S+|\barXiv:\s*\S+|\bPMID:?\s*\d+|\bPMC\s?\d+|\b(?:available"
    r"|accessed|retrieved|viewed|visited|online)\b[^.;()\[\]]*",
    re.I,
)
TRANSLATED = re.compile(r"\[[^\[\]]{15,}\]")  # a title in brackets: "[On the soils of Finland]"
GROUP = re.compile(r"\b(?:collaborat|consorti|investigators\b|group\b|team\b)", re.IGNORECASE)
ABOUT_IT = re.compile(
    r"\W*(?:(?:publisher|author|editorial)\W+)?(correction|corrigendum|corrigenda|erratum|errata|addendum"
    r"|retraction|expression of concern|faculty opinions|comments?(?= on\b)|commentary(?= on\b)|reply(?= to\b)"
    r"|response(?= to\b| for\b)|review(?= of\b| for\b))\b",
    re.I,
)


def nearness(work: Record, entry: str) -> float:
    """How near a work is that is not the one of a reference: the share of its title that the reference has, and more
    where the reference names its authors as well; 0 for one that says nothing. The least near is one of the same
    people, whatever its title: somebody may have written that in his own words."""
    if work.get("signed"):
        return work["signed"] / 100
    told, very, misspelt = work["differs"], whole(work["title"], entry), is_misspelt(work["title"], entry)
    share, known = 1.0 if very or misspelt else closest(work["title"], entry)[0], same_hands(told)
    if misspelt and not very and told.get("of") and not known and told.get("year"):
        return 0.0  # of another year, by others, and with another title: "t-SNE", and "GTSNE"
    signed = known or bool(told.get("of")) or misspelt and not work["people"]
    if not signed or share < _least_share(work, known) or not _has_enough_words(work, entry, share, misspelt, known):
        return 0.0
    return share + 0.3 * known


def _least_share(work: Record, known: bool) -> float:
    """If two of the authors at least are the same, a preprint may have been given another title."""
    if not known:
        return 0.85
    return 0.4 if work["differs"]["met"] > 1 and work.get("kind") == "preprint" else 0.6


def _has_enough_words(work: Record, entry: str, share: float, misspelt: bool, known: bool) -> bool:
    """A title of a few words is that of many works, unless two of the authors at least are the same, or the only
    one."""
    given, told = words(title_in(entry) or entry), work["differs"]
    common = sum(len(word) > 3 for word in words(work["title"]) if misspelt or word in given)
    if not known:
        return common >= 4
    met = told["met"]
    sure = share >= Title.SAME and (met > 1 or misspelt and met == len(work["people"])) or met == told["of"] > 2
    return common >= (2 if sure else 4)


def same_hand(work: Record, entry: str, title: str, named: list[Person]) -> float:
    """How likely one of the works of the same people is that of a reference which gives it another title: by who has
    signed it, by the name of its journal, by the words that both titles have, and by the very year; 0 where it may be
    any other work of theirs."""
    share = same_signers(work, named)
    if not share:
        return 0.0
    have, journals = words(entry), [words(name) for name in work.get("journal", "").split(" | ")]
    share += any(len(name & have) >= 0.8 * len(name) > 0 for name in journals)
    share += min(4, len(_beginnings(work["title"]) & _beginnings(title))) / 2
    return share + (work["year"] == year_in(entry)) / 2 if share >= 3 else 0.0


def _beginnings(title: str) -> set[str]:
    return {word[:5] for word in words(title) if len(word) > 3}


def is_titled(work: Record, entry: str) -> bool:
    """Whether a reference gives a title of a word or two as a title: by its form, or with a stop, a comma or a colon
    before it, and one of them or a dash behind it, "Matter, vol. 12: Thermal expansion\u2014metals"."""
    title = WORD.findall(plainly(work["title"]))
    said = r"\W+".join(map(re.escape, title))
    if len(said) < 4:
        return False
    if title == WORD.findall(plainly(title_in(entry))):
        return True
    return bool(re.search(rf"[.,:)\"\u201c]\s*{said}\s*[.,:?!\"\u201d\u2013\u2014]", plainly(entry)))


def in_latin(text: str) -> bool:
    letters = [c for c in text if c.isalpha()]
    return 2 * sum(c < "\u0250" for c in letters) >= len(letters)


def is_other(work: Record, entry: str) -> bool:
    """Whether a reference describes another work: neither the title nor the first author stands in it. A work whose
    title is kept in another alphabet than the reference cannot be told, nor one that a group signs without giving its
    title, "ATLAS Collaboration, Phys. Lett. B 716 (2012) 1": the record names a person. A number that stands alone
    describes none."""
    want, have, people = words(work["title"]), words(entry), same_people(work, entry)
    if people is True or len(want & have) >= 0.5 * len(want) or people is None and len(want) < 3:
        return False
    if in_latin(entry) != in_latin(work["title"]) or not _describes(entry, have):
        return False
    rest = have - want - words(work.get("journal", ""))
    return not GROUP.search(entry) or sum(word.isalpha() and len(word) > 4 for word in rest) >= 5


def beside_number(work: Record, entry: str) -> tuple[bool | str, Differences]:
    """Whether a reference describes another work than the one that has its number, for it gives another title and other
    people, "title" if the people are the same; and if not, what it says otherwise."""
    if not work["title"] or TRANSLATED.search(entry) or in_latin(entry) != in_latin(work["title"]):
        return False, compare(work, entry)
    return compare_numbered(work, entry)


def is_stray(found: Record, work: dict, entry: str) -> bool:
    """Whether what the second number of a reference leads to is neither its work nor, with another title, a preprint of
    it."""
    if closest(found["title"], work["title"])[0] >= Title.NEAR:
        return False
    return is_other(found, entry) or beside_number(found, entry)[0] is True


def has_nothing_of(work: Record, entry: str) -> bool:
    """Whether neither a long word of the title of a work nor the name of one who has signed it stands in a reference:
    data and programs are cited in many ways."""
    both = words(" ".join([work["title"], *work["people"]])) & words(entry)
    return not any(len(word) > 3 and word.isalpha() for word in both)


def _describes(entry: str, have: set[str]) -> bool:
    return len(have) >= 5 and sum(word.isalpha() for word in words(NAMES_ONLY.sub(" ", entry))) > 1


def is_its_title(title: str, entry: str, all_of_it: bool = False) -> bool:
    """Whether a title is the one that a reference gives, or the part of it before the colon, if not `all_of_it` is
    asked for: not a few words out of it, nor the name of the conference, whose proceedings are a work as well, nor that
    of the author."""
    at = title_at(entry)
    if not at:
        return True
    said = entry[slice(*at)]
    given, its = words(said), words(title)
    begins = given if all_of_it else words(said.split(": ")[0])
    return any(len(one & its) >= 0.7 * len(one) for one in (given, begins) if len(one) > 2 or one == given)


def is_it(work: Record, entry: str, titled: bool) -> bool:
    """Whether a work that a service has found is the one of a reference: nearly all the words of its title stand there,
    and its first author, or half of those named, and its year, or else its volume and page; if the service names no
    author, or the reference none, the title stands there as the title, and is a long one in the second case. A
    correction of a paper is another work, and so is a comment on it. `titled`: the reference is a title and no more."""
    have, want, signed = words(entry), words(PART.sub("", work["title"])), same_people(work, entry)
    if len(want) < 3:
        return bool(not titled and signed and is_titled(work, entry))
    if (about := ABOUT_IT.match(work["title"])) and plainly(about[1]) not in plainly(entry):
        return False
    # where no author is known, or none is named, the words have to stand in their order: "Is glass all you need?"
    in_any_order = len(want & have) >= 0.85 * len(want) and signed is not None and not titled
    if not _stands_in_order(work["title"], entry) and not (in_any_order and _is_near(work["title"], entry)):
        return False
    if titled:
        return len(want & have) >= 0.9 * len(have)
    return bool(signed) or _is_signed_otherwise(work, entry, signed, len(want))


def _is_near(title: str, entry: str) -> bool:
    """Whether a title whose words stand in a reference is more than words out of its title and its journal."""
    return closest(title, entry)[0] >= Title.NEAR or is_its_title(title, entry)


def _stands_in_order(title: str, entry: str) -> bool:
    """Whether a title stands in a reference, though a word may be torn in two there, or two be one."""
    return bool(whole(title, entry)) or closest(title, entry)[0] >= Title.SAME


def _is_signed_otherwise(work: Record, entry: str, signed: bool | None, size: int) -> bool:
    """Whether a work with the title of a reference is its work, though its first author does not stand there. If the
    service names none, half a title is not enough: many works may have it."""
    told, nobody = work.get("differs") or {}, signed is None
    known = same_hands(told)
    may_be = nobody or known or told.get("unsigned", False) and size > 4
    if may_be and of_that_year(work, entry) and is_its_title(work["title"], entry, all_of_it=nobody):
        return True
    return (nobody or known) and bool(work.get("volume") and work.get("page")) and same_place(work, entry)
