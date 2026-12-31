# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 SergeyChere
"""A measurement: how many times faster it goes with the places."""

from __future__ import annotations

import random
import statistics
from collections.abc import Callable

from ..text import Worded
from .answers import NOWHERE, Answers, fingerprint, now
from .choices import Choices

CHECKS, FEWEST = 20, 4  # in a measurement, half of them with the places shown
AGAIN = 2  # checks of each half that are asked for once more
SHORTEST = 0.1  # seconds
HALVES = (("shown", True), ("alone", False))


class Measurement:
    """In one half of its checks the places are shown, in the other the person searches alone. `run`: the one under
    way, kept with what the person has said: "id"; "checks", each with whether its places are shown; "second", those of
    the second look. `name_of`: the check to which an answer belongs."""

    def __init__(self, document: str, choices: Choices, answers: Answers, name_of: Callable[[dict], str]):
        self.document, self.choices, self.answers, self.name_of = document, choices, answers, name_of

    @property
    def run(self) -> dict | None:
        return self.choices.measure

    def begin(self, able: list[str]) -> None:
        """Checks whose source was opened, not answered yet, picked at random and split at random. The two kinds take
        turns."""
        count = min(CHECKS, len(able)) // 2 * 2
        if count < FEWEST:
            raise ValueError(
                Worded(
                    "a measurement takes at least {0} checks that you have not answered and whose source was opened; "
                    "there are {1}",
                    FEWEST,
                    len(able),
                )
            )
        first, picked = random.random() < 0.5, random.sample(able, count)
        checks = {check: (n % 2 == 0) == first for n, check in enumerate(picked)}
        self.choices.measure = {"id": fingerprint(now(), picked), "checks": checks}

    def look_again(self) -> None:
        """Seconds say nothing of whether the answers are right. When all are given, some are asked for once more, now
        with the places and the whole text at hand in both halves: every "not found", and two others of each half,
        picked at random."""
        lines = self.lines()
        if not lines or len(lines) < len(self.run["checks"]) or self.run.get("second"):
            raise ValueError("a second look comes once, after the last answer of a measurement")
        second = [check for check, line in lines.items() if line["answer"] == NOWHERE]
        for _, shown in HALVES:
            found = [one for one, line in lines.items() if line["answer"] != NOWHERE and line["places"] is shown]
            second += random.sample(found, min(AGAIN, len(found)))
        self.run["second"] = random.sample(second, len(second))

    def stop(self) -> None:
        self.choices.measure = None

    def lines(self, again: bool = False) -> dict[str, dict]:
        """The answers given, the first ones or those of the second look: a check -> its answer."""
        if not self.run:
            return {}
        lines = self.answers.run(self.document, self.run["id"])
        return {self.name_of(line): line for line in lines if bool(line.get("again")) == again}

    def is_alone(self, check: str) -> bool:
        """Whether the person is to answer this check without the places."""
        return bool(self.run) and self.run["checks"].get(check) is False and check not in self.lines()

    def told_of(self, check: str, seconds: float) -> dict:
        """What is written down with an answer that belongs to the measurement."""
        run = self.run
        if run and check in run["checks"] and check not in self.lines():
            return {"run": run["id"], "places": run["checks"][check], "seconds": round(max(0.0, seconds), 1)}
        if run and check in run.get("second", ()) and check not in self.lines(again=True):
            return {"run": run["id"], "again": True}
        return {}

    def result(self) -> dict | None:
        """Its checks in their order, those of the second look, how many of each are done, and the next one, whose first
        answer is "hidden"; what is told of each half; and "times", how many times faster it goes with the places."""
        if not self.run:
            return None
        checks, second = [*self.run["checks"]], self.run.get("second", [])
        lines, again = self.lines(), self.lines(again=True)
        hidden = [check for check in second if check not in again]
        out: dict = {
            "checks": checks,
            "done": len(lines),
            "second": second,
            "looked": len(again),
            "hidden": hidden,
            "next": next((check for check in checks if check not in lines), "") or (hidden or [""])[0],
        }
        for name, shown in HALVES:
            out[name] = _half({one: line for one, line in lines.items() if line["places"] is shown}, again)
        if out["shown"]["seconds"] and out["alone"]["seconds"]:
            out["times"] = round(out["alone"]["seconds"] / out["shown"]["seconds"], 1)
        return out


def _half(lines: dict[str, dict], again: dict[str, dict]) -> dict:
    """The usual seconds of an answer, their geometric mean, which of so few answers errs least, and how many answers
    stayed the "same" of those looked at "again"."""
    seconds = [max(SHORTEST, line["seconds"]) for line in lines.values()]
    both = [line["answer"] == again[check]["answer"] for check, line in lines.items() if check in again]
    return {
        "answers": len(lines),
        "seconds": round(statistics.geometric_mean(seconds), 1) if seconds else None,
        "not_found": sum(line["answer"] == NOWHERE for line in lines.values()),
        "again": len(both),
        "same": sum(both),
    }
