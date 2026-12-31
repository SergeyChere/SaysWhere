# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""What is to be checked: each phrase beside each of the sources that it cites."""

from __future__ import annotations

from collections.abc import Iterator

from .. import manuscript
from .choices import Choices
from .paper import Paper


class Checks:
    def __init__(self, paper: Paper, choices: Choices):
        self.paper, self.choices = paper, choices

    def of(self, i: int) -> list[dict]:
        """The checks of a phrase, in the order of its citations: "source", the key of a source; or, where a citation
        is not resolved, "" and, in "choose", the entries that fit. "page" is the one that the author names, "mine"
        whether the person has said what is cited."""
        phrase, out = self.paper.ids[i], []
        added = (
            {"cite": None, "source": key, "page": "", "mine": True} for key in self.choices.phrases.get(phrase, [])
        )
        for one in (*map(self._of_cite, self.paper.phrases[i]["cites"]), *added):
            if not one["source"] or one["source"] not in (other["source"] for other in out):
                out.append({**one, "id": f"{phrase}-{one['source'] or one['cite']}"})
        return out

    def _of_cite(self, n: int) -> dict:
        cite = self.paper.cites[n]
        mine, page = self.choices.cites.get(self.paper.written(cite)), cite.get("page") or ""
        if mine or manuscript.state_of(cite) == "found":
            return {"cite": n, "source": mine or self.paper.entries[cite["found"][0]], "page": page, "mine": bool(mine)}
        fit = [self.paper.entries[k] for k in cite["found"]]
        return {"cite": n, "source": "", "page": page, "mine": False, "choose": fit, "written": cite["written"]}

    def all(self) -> Iterator[tuple[int, dict]]:
        """Each with the number of its phrase, in the order of the manuscript."""
        return ((i, one) for i in range(len(self.paper.phrases)) for one in self.of(i))

    def ids(self) -> set[str]:
        return {one["id"] for _, one in self.all()}
