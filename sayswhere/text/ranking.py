# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""How near the sentences of a source are to a phrase."""

from __future__ import annotations

import math

# so many times more the first sentence of a source counts, and after how many a third of that is left (corpus.py)
FIRST, FADES = 2, 12
KNOWN = 0.7  # so much less a word counts that all the other sources have


def scores(want: set[str], sentences: list[set[str]], common: dict[str, float] | None = None) -> list[float]:
    """How much each sentence shares with the words wanted, a shared word counting the more the fewer of the sentences
    have it: a word that every sentence of a text has tells them apart by nothing. `common`: the share of other texts
    that have a word, "result" or "particular", which counts the less for it, though it may stand only once here. The
    sum is the same in whatever order the words come, so that two sentences which share as much are equal."""
    total = len(sentences)
    seen = {k: sum(k in s for s in sentences) for k in want}
    weight = {k: math.log((total + 1) / n) * (1 - KNOWN * (common or {}).get(k, 0)) for k, n in seen.items() if n}
    return [math.fsum(weight[k] for k in want & s if k in weight) for s in sentences]


def nearness(want: set[str], sentences: list[set[str]], common: dict[str, float] | None = None) -> list[float]:
    """How near each sentence of a source is to a phrase: by the words that they share (`scores`), and the nearer the
    earlier it stands."""
    return [score * earlier(n) for n, score in enumerate(scores(want, sentences, common))]


def earlier(n: int) -> float:
    """How many times more a sentence counts by its place: what others cite of a paper is said in its title and its
    abstract most often."""
    return 1 + FIRST * math.exp(-n / FADES)


def shares(want: set[str], texts: list[set[str]]) -> dict[str, float]:
    """The share of some texts that have each of the words wanted; {} if there are none."""
    return {word: sum(word in text for text in texts) / len(texts) for word in want} if texts else {}
