# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""What the person answered."""

from __future__ import annotations

import hashlib
import json
import threading
from datetime import datetime
from pathlib import Path

from .. import home

CONFIRMS, DENIES, NOWHERE = ANSWERS = ("confirms", "does not confirm", "place not found")
PACE = 600  # seconds of work that the counter looks back


def fingerprint(*parts) -> str:
    return hashlib.sha256(json.dumps(parts, ensure_ascii=False).encode("utf-8")).hexdigest()[:12]


def _written(line: dict) -> str:
    return json.dumps(line, ensure_ascii=False) + "\n"


def now() -> str:
    return datetime.now().astimezone().isoformat(timespec="milliseconds")


class Answers:
    """Every answer, a line of JSON each. An answer that was undone is followed by a line that says so."""

    def __init__(self, path: Path):
        self.path, self.lock, self.lines = path, threading.RLock(), []
        if path.is_file():
            for line in path.read_text(encoding="utf-8").splitlines():
                try:
                    self.lines.append(json.loads(line))
                except ValueError:  # a line cut off when the computer was switched off
                    self.lines.append({})

    def add(self, line: dict) -> dict:
        with self.lock:
            self.lines.append(line)
            with open(self.path, "a", encoding="utf-8") as out:
                out.write(_written(line))
            return line

    def forget(self, document: str) -> None:
        """Nothing stays of the answers in a manuscript: they hold its name and its phrases. A line that was cut off may
        be one of them."""
        with self.lock:
            self.lines = [line for line in self.lines if line and line.get("document") != document]
            home.write(self.path, "".join(map(_written, self.lines)))

    def _standing(self) -> list[dict]:
        undone = {line.get("undoes") for line in self.lines}
        return [line for line in self.lines if line.get("answer") and line.get("id") not in undone]

    def of(self, document: str) -> dict[tuple, dict]:
        """The answers that stand for a manuscript: (phrase, source) -> the last one."""
        with self.lock:
            return {
                (line["phrase_id"], line["source_id"]): line
                for line in self._standing()
                if line["document"] == document
            }

    def undo(self, document: str, worked: float) -> dict | None:
        """The last answer given in a manuscript, undone; None if there is none."""
        with self.lock:
            last = next((line for line in reversed(self._standing()) if line["document"] == document), None)
            if last:
                self.add({"undoes": last["id"], "document": document, "answered": now(), "worked": worked})
            return last

    def run(self, document: str, run: str) -> list[dict]:
        """The answers that stand of a measurement."""
        with self.lock:
            return [line for line in self._standing() if line["document"] == document and line.get("run") == run]

    def hinted(self) -> list[int]:
        """Of the sources that SaysWhere said may be about something else, how many the person confirmed, and of how
        many."""
        with self.lock:
            last = {(line["document"], line["phrase_id"], line["source_id"]): line for line in self._standing()}
            said = [line["answer"] for line in last.values() if line.get("apart") and line["answer"] != NOWHERE]
            return [said.count(CONFIRMS), len(said)]

    def pace(self) -> dict:
        """How many checks were answered in the last ten minutes of work, pauses of more than three minutes left out
        (the page counts the time worked), and how many seconds that was, if fewer than ten minutes were worked yet."""
        with self.lock:
            stand = {
                line["id"]
                for line in {(x["document"], x["phrase_id"], x["source_id"]): x for x in self._standing()}.values()
            }
            count, seconds = 0, 0.0
            for line in reversed(self.lines):
                if seconds >= PACE:
                    break
                count += line.get("id") in stand  # a check answered twice is one check
                seconds += line.get("worked") or 0.0
            return {"answers": count, "seconds": round(min(seconds, PACE))}
