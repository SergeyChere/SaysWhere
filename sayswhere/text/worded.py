# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 SergeyChere
"""Sentences for the person, with what was put into them kept apart, so that the window can say them in its language."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any


class Worded(str):
    """A sentence in English, and a text like any other: `words`, with `parts` in the place of {0}, {1}."""

    words: str
    parts: tuple[str, ...]

    def __new__(cls, words: str, *parts: object) -> Worded:
        said = [one if isinstance(one, str) else str(one) for one in parts]
        made = super().__new__(cls, words.format(*said))
        made.words, made.parts = words, tuple(said)
        return made

    def __getnewargs__(self) -> tuple[str, ...]:
        return self.words, *self.parts


def joined(parts: Sequence[str], between: str = ", ") -> Worded:
    return Worded(between.join(f"{{{n}}}" for n in range(len(parts))), *parts)


def in_pieces(value: Any) -> Any:
    """How it is sent to the window and written down: every such sentence as its words and its parts."""
    if isinstance(value, Worded):
        return {"worded": value.words, "with": [in_pieces(one) for one in value.parts]}
    if isinstance(value, dict):
        return {name: in_pieces(one) for name, one in value.items()}
    if isinstance(value, (list, tuple)):
        return [in_pieces(one) for one in value]
    return value


def put_together(one: dict) -> Any:
    """An object out of what was written down: such a sentence again, if it is one."""
    return Worded(one["worded"], *one["with"]) if one.keys() == {"worded", "with"} else one
