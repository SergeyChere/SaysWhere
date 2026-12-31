# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""How much may differ between two things that are one: the numbers by which this is decided.

They were chosen on references whose right answer is known (tests/measurements/invented.py), and are to be measured
there again when they are changed."""

from __future__ import annotations


class Title:
    """Shares of the words of two titles that are common to both."""

    SAME = 0.92  # the same title
    NEAR = 0.6  # the same one with some words told otherwise
    CHANGED = 0.85  # of its words, so many at least are in the reference if it is not only misspelt
    LONGEST = 60  # words of a title that are compared


class Spelling:
    """How alike two spellings are."""

    WORD = 0.85  # two words, by difflib
    NAME = 0.8  # two names, by difflib
    # letters of a title that are otherwise where it is misspelt: three of 36, and "lake" is no misspelt "river"
    SLIPS = 1 / 12
    TOO_MANY = 0.4  # more than these, and no word of it is looked at
    SHORT = 15  # letters: a title so short is compared word by word


class People:
    """Numbers of authors."""

    MISSING_UP_TO = 30  # of a longer list nobody expects all the authors in a reference
    KNOWN_UP_TO = 100  # OpenAlex tells no more of them
    ONE_ALONE_BEFORE = 2010  # of some papers older than this the services know the first author alone


class Year:
    """How many years later a work may be printed than its record says."""

    PREPRINT = 5
    PAPER = 1
    ANY = 2100  # a book is printed anew at any time
