# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Whether a work is the one of a reference."""

from __future__ import annotations

import re

from ..references import Title, closest, is_misspelt, same_hands, same_signers, title_at, title_in, year_in
from ..text import plainly, whole
from .agreement import of_that_year, same_people, same_place
from .questions import WORD, words
from .records import PART

# what names a work and says nothing of it: an address, a number, and the day when somebody looked
NAMES_ONLY = re.compile(
    r"https?://\S+|\b(?:doi:?\s*)?10\.\d{4,9}/\S+|\barXiv:\s*\S+|\bPMID:?\s*\d+|\bPMC\s?\d+|\b(?:available"
    r"|accessed|retrieved|viewed|visited|online)\b[^.;()\[\]]*",
    re.I,
)
GROUP = re.compile(r"\b(?:collaborat|consorti|investigators\b|group\b|team\b)", re.IGNORECASE)
ABOUT_IT = re.compile(
    r"\W*(?:(?:publisher|author|editorial)\W+)?(correction|corrigendum|corrigenda|erratum|errata|addendum"
    r"|retraction|expression of concern|faculty opinions|comments?(?= on\b)|commentary(?= on\b)|reply(?= to\b)"
    r"|response(?= to\b| for\b)|review(?= of\b| for\b))\b",
    re.I,
)


def nearness(work: dict, entry: str) -> float:
    """How near a work is that is not the one of a reference: the share of its title that the reference has, and more
    where the reference names its authors as well; 0 for one that says nothing. A title of a few words is that of many
    works, unless two of the authors at least are the same, or the only one; and if they are, a preprint may have been
    given another title. The least near is one of the same people, whatever its title: somebody may have written that in
    his own words."""
    if work.get("signed"):
        return work["signed"] / 100
    told, misspelt = work["differs"], is_misspelt(work["title"], entry)
    share, known = (
        1.0 if (very := whole(work["title"], entry)) or misspelt else closest(work["title"], entry)[0],
        same_hands(told),
    )
    if misspelt and not very and told.get("of") and not known and told.get("year"):
        return 0.0  # of another year, by others, and with another title: "t-SNE", and "GTSNE"
    least = 0.85 if not known else 0.4 if told["met"] > 1 and work.get("kind") == "preprint" else 0.6
    common = sum(len(w) > 3 for w in words(work["title"]) if misspelt or w in words(title_in(entry) or entry))
    enough = common >= (
        2
        if known
        and (
            share >= Title.SAME
            and (told["met"] > 1 or misspelt and told["met"] == len(work["people"]))
            or told["met"] == told["of"] > 2
        )
        else 4
    )
    return (
        share + 0.3 * known
        if share >= least and enough and (known or told.get("of") or misspelt and not work["people"])
        else 0.0
    )


def same_hand(work: dict, entry: str, title: str, named: list) -> float:
    """How likely one of the works of the same people is that of a reference which gives it another title: by who has
    signed it, by the name of its journal, by the words that both titles have, and by the very year; 0 where it may be
    any other work of theirs."""
    share, have, begins = (
        same_signers(work, named),
        words(entry),
        lambda text: {word[:5] for word in words(text) if len(word) > 3},
    )
    if share:
        share += (
            any(len(name & have) >= 0.8 * len(name) > 0 for name in map(words, work.get("journal", "").split(" | ")))
            + min(4, len(begins(work["title"]) & begins(title))) / 2
        )
    return share + (work["year"] == year_in(entry)) / 2 if share >= 3 else 0.0


def is_titled(work: dict, entry: str) -> bool:
    """Whether a reference gives a title of a word or two as a title: by its form, or with a stop, a comma or a colon
    before it, and one of them or a dash behind it, "Matter, vol. 12: Thermal expansion\u2014metals"."""
    title = WORD.findall(plainly(work["title"]))
    said = r"\W+".join(map(re.escape, title))
    return len(said) > 3 and (
        title == WORD.findall(plainly(title_in(entry)))
        or bool(re.search(rf"[.,:)\"\u201c]\s*{said}\s*[.,:?!\"\u201d\u2013\u2014]", plainly(entry)))
    )


def in_latin(text: str) -> bool:
    letters = [c for c in text if c.isalpha()]
    return 2 * sum(c < "\u0250" for c in letters) >= len(letters)


def is_other(work: dict, entry: str) -> bool:
    """Whether a reference describes another work: neither the title nor the first author stands in it. A work whose
    title is kept in another alphabet than the reference cannot be told, nor one that a group signs without giving its
    title, "ATLAS Collaboration, Phys. Lett. B 716 (2012) 1": the record names a person. A number that stands alone
    describes none."""
    want, have, people = words(work["title"]), words(entry), same_people(work, entry)
    if (
        GROUP.search(entry)
        and sum(w.isalpha() and len(w) > 4 for w in have - want - words(work.get("journal", ""))) < 5
    ):
        return False
    return (
        len(have) >= 5
        and sum(w.isalpha() for w in words(NAMES_ONLY.sub(" ", entry))) >= 2
        and people is not True
        and len(want & have) < 0.5 * len(want)
        and (people is False or len(want) >= 3)
        and in_latin(entry) == in_latin(work["title"])
    )


def is_its_title(title: str, entry: str) -> bool:
    """Whether a title is the one that a reference gives, or the part of it before the colon: not a few words out of it,
    nor the name of the conference, whose proceedings are a work as well, nor that of the author."""
    at = title_at(entry)
    said = entry[slice(*at)] if at else ""
    return not said or any(
        len(one & words(title)) >= 0.7 * len(one)
        for one in (words(said), words(said.split(": ")[0]))
        if len(one) > 2 or one == words(said)
    )


def is_it(work: dict, entry: str, titled: bool) -> bool:
    """Whether a work that a service has found is the one of a reference: nearly all the words of its title stand there,
    and its first author, or half of those named, and its year, or else its volume and page; if the service names no
    author, or the reference none, the title stands there as the title, and is a long one in the second case. A
    correction of a paper is another work, and so is a comment on it. `titled`: the reference is a title and no more."""
    have, want = words(entry), words(PART.sub("", work["title"]))
    if len(want) < 3:
        return bool(not titled and same_people(work, entry) and is_titled(work, entry))
    if (about := ABOUT_IT.match(work["title"])) and plainly(about[1]) not in plainly(entry):
        return False
    signed = same_people(work, entry)
    if (
        (len(want & have) < 0.85 * len(want) or signed is None and not titled)
        and not whole(work["title"], entry)
        and closest(work["title"], entry)[0] < Title.SAME
    ):
        # a word may be torn in two there, or two be one; and where no author is known, the words have to stand in their
        # order
        return False
    if titled:
        return len(want & have) >= 0.9 * len(have)
    known = same_hands(told := work.get("differs") or {})
    return (
        bool(signed)
        or of_that_year(work, entry)
        and is_its_title(work["title"], entry)
        and (signed is None or known or told.get("unsigned", False) and len(want) > 4)
        or known
        and bool(work.get("volume") and work.get("page"))
        and same_place(work, entry)
    )
