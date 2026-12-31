# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""What the person has said of a manuscript, kept in its folder."""

from __future__ import annotations

from collections.abc import Callable
from copy import deepcopy
from pathlib import Path

from .. import home

NOTHING = {
    "cites": {},
    "phrases": {},
    "sources": {},
    "works": {},
    "agreed": [],
    "later": [],
    "measure": None,
    "texts": {},
}


class Choices:
    """`cites`: a citation as it is written -> the entry that it means; `phrases`: a phrase -> the entries that the
    person added; `sources`: those that stand in no list; `works`: an entry -> what it is; `agreed`: the sources that
    may be looked up; `later`: the checks put off; `measure`: the measurement under way; `texts`: the words of all that
    is named here, by which it is found again when a newer SaysWhere reads the manuscript otherwise."""

    def __init__(self, folder: Path):
        self.file = folder / "mine.json"
        said = {**deepcopy(NOTHING), **home.load(self.file, {})}
        self.rest = {name: one for name, one in said.items() if name not in NOTHING}
        self.cites: dict[str, str] = said["cites"]
        self.phrases: dict[str, list[str]] = said["phrases"]
        self.sources: dict[str, dict] = said["sources"]
        self.works: dict[str, dict] = said["works"]
        self.agreed: list[str] = said["agreed"]
        self.later: list[str] = said["later"]
        self.measure: dict | None = said["measure"]
        self.texts: dict[str, str] = said["texts"]

    def used(self) -> set[str]:
        """The phrases and the entries that something is said of."""
        checks = [*self.later, *(self.measure or {"checks": {}})["checks"]]
        return {
            *self.cites.values(),
            *self.works,
            *self.agreed,
            *self.phrases,
            *(key for chosen in self.phrases.values() for key in chosen),
            *(key for check in checks for key in check.split("-")),
        }

    def save(self, texts: dict[str, str], given: set[str]) -> None:
        """`texts`: the words of the phrases and the entries as they are read now; `given`: the entries that the person
        gave a file for."""
        used = self.used() | given
        self.texts = {
            **{key: text for key, text in self.texts.items() if key in used},
            **{key: texts[key] for key in used if key in texts},
        }
        home.save(self.file, {**{name: getattr(self, name) for name in NOTHING}, **self.rest})

    def rename(self, at: Callable[[str], str]) -> None:
        """The phrases and entries have other fingerprints now: `at` tells them."""

        def check(one: str) -> str:
            return "-".join(map(at, one.split("-")))

        self.cites = {said: at(key) for said, key in self.cites.items()}
        self.works = {at(key): one for key, one in self.works.items()}
        self.phrases = {at(key): [at(one) for one in chosen] for key, chosen in self.phrases.items()}
        self.agreed = [at(key) for key in self.agreed]
        self.later = [check(one) for one in self.later]
        if self.measure:
            checks = {check(one): shown for one, shown in self.measure["checks"].items()}
            self.measure = {**self.measure, "checks": checks}

    def keep_only(self, checks: set[str]) -> None:
        """A check that is no more is not put off, and a measurement with such a one is over."""
        self.later = [one for one in self.later if one in checks]
        if self.measure and not checks.issuperset(self.measure["checks"]):
            self.measure = None

    def put_off(self, check: str, on: bool) -> None:
        rest = [one for one in self.later if one != check]
        self.later = [*rest, check] if on else rest

    def set_work(self, key: str, source: dict | None) -> None:
        """What an entry is; None: what the manuscript says that it is."""
        self.works = {one: work for one, work in {**self.works, key: source}.items() if work}
