# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The words of a reference as the services are asked for them."""

from __future__ import annotations

import re

from ..references import in_full, title_in
from ..text import spelt_out, whole

WORD = re.compile(r"\w+")
# papers of a journal and a year: so many at least say that a service has all of them, and so many at most come in one
# answer
MANY, MOST = 10, 1000
PRINTS = "type:journal-article,type:proceedings-article,type:book-chapter"  # what a journal prints, or a series
# what Crossref has beside a paper, often with the same title and the same people
NO_PAPER = {"peer-review", "component", "grant", "journal-issue"}
SELECT = "DOI,type,title,subtitle,author,issued,container-title,short-container-title,volume,page,article-number"


def sent(entry: str) -> str:
    """The words of a reference that go out when it is looked up: 400 characters; of one that begins with a long list of
    authors, the first of them and what stands behind the list. The letters of a journal of astronomy, "A&A", go out as
    its name."""
    said = " ".join(in_full(entry).split())
    if len(said) > 400 and (place := whole(title_in(said), said)) and place[0] > 100:
        said = said[:100].rsplit(" ", 1)[0] + " \u2026 " + said[place[0] :]
    return said[:400]


def phrases(title: str) -> list[str]:
    """A title as the phrases by which it is searched for: the whole, and its two halves, for a word of it may be wrong
    in the reference, and then the other half is still right. A word such as "Let's" parts it, for every service has it
    in its own way."""
    runs = [WORD.findall(part) for part in re.split(r"\w+['\u2019\u02bc]\w+", title)]
    said = max(runs, key=len)
    half = (len(said) + 1) // 2
    return [" ".join(said), *([" ".join(said[:half]), " ".join(said[half:])] if len(said) > 5 else [])]


def words(text: str) -> set[str]:
    return {w for w in WORD.findall(spelt_out(text)) if len(w) > 2}
