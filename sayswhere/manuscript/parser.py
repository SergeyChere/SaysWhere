# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""What a manuscript cites, and where."""

from __future__ import annotations

from ..files import Reading
from .citing import Citations
from .links import Links
from .lists import read_lists
from .names import names_that_are_words
from .phrases import Phrases
from .second_look import SecondLook
from .sources import Sources
from .text import Manuscript


def parse(reading: Reading) -> dict:
    """ "phrases", the sentences of the text, "cites", its citations, "sources", what they cite, and whether it has a
    "list" of references."""
    manuscript, sources, cites = Manuscript(reading), Sources(), []
    ends = read_lists(manuscript, sources)
    known = {name for one in sources.entries for name in names_that_are_words(one.text)}
    citations = Citations(manuscript, sources, Links(manuscript, sources), ends, known, cites)
    phrases = Phrases(manuscript, cites)
    for start, line in manuscript.body:
        sources.turn_to(start)
        phrases.add(start, line, citations.between(start, start + len(line)))
    second = SecondLook(manuscript, sources, phrases, known)
    second.by_names()
    if citations.numbers.style == "raised":
        second.by_raised_numbers()
    return {"phrases": phrases.all, "cites": cites, "sources": sources.all, "list": sources.are_listed}
