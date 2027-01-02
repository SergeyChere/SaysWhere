# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 SergeyChere
"""Whether a source may be about something else."""

from __future__ import annotations

from ..text import scores

# A source may be about something else when two thirds of the others share more words with the phrase, by the beginnings
# of the texts and by the whole; for an abstract, nine tenths by the beginnings. On 2,441 checked citations it was said
# of 1 right source in 1,000, and of 131 wrong ones.
APART = 2 / 3, 0.9
FEW = 10  # fewer sources tell nothing
BEGINNING = 2000  # characters


def far(want: set[str], read: dict, key) -> list[int]:
    """Whether the words of a phrase are further from one source than from most of the others: how many share more with
    it, and of how many; [] if that says nothing. `read`: the words of each source, of its beginning and of the whole.
    """
    out: list[list[int]] = []
    for part in (0, 1):
        some = {one: words[part] for one, words in read.items() if words[part]}
        if key in some and len(some) >= FEW:
            near = dict(zip(some, scores(want, list(some.values()))))
            out.append([sum(score > near[key] for score in near.values()), len(some) - 1])
    return out[-1] if out and all(above >= APART[len(out) == 1] * of for above, of in out) else []
