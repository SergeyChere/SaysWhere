# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The sources of a manuscript, read ahead."""

from __future__ import annotations

import contextlib
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass

from ..catalogues import Works
from ..net import RANK, Web
from .finder import Finder

AT_ONCE = 64  # sources in work at once; most of them wait for their turn at a service or a site
AGAIN = {"error", "site-busy"}  # what may go better at another try
TOMORROW = "allowance"  # and what may go better on another day
TRIES = 3  # of a source that somebody did not answer for
# it signs the requests to the sites of papers: one may be the author's, who need not know who reads
HOMEPAGE = "https://github.com/SergeyChere/sayswhere"


@dataclass
class _Turn:
    """A source that is read now; `item`: what is known of it so far, the very object that stands in `Reader.items`,
    unless the source was removed or given by hand meanwhile."""

    key: str
    source: dict
    item: dict


class Reader:
    """Reads sources ahead. `keep(key, item)` is called with each one that was read, from its thread. What a service or
    a site did not answer is asked again after `patience` seconds, three times at most."""

    def __init__(
        self,
        contact: str,
        openalex_key: str = "",
        works: Works | None = None,
        web: Web | None = None,
        keep: Callable[[str, dict], None] | None = None,
        patience: float = 120.0,
    ):
        self.finder = Finder(works or Works(contact, openalex_key), web or Web(HOMEPAGE))
        self.keep = keep or (lambda key, item: None)
        self.items: dict[str, dict] = {}
        self.order: dict[str, float] = {}
        self.waiting: dict[str, dict] = {}  # the sources whose turn has not come
        self.late: dict[str, tuple[dict, dict]] = {}  # those to be asked again, and what is known of them so far
        self.tries: dict[str, int] = {}
        self.patience, self.stopped = patience, False
        self.lock = threading.RLock()
        self.asked = self.workers = 0

    # ---- what is wanted -------------------------------------------------------------------------------------------

    def want(self, key: str, source: dict, order: float) -> None:
        """A source is to be read; one that is known, or on its way, is left as it is."""
        with self.lock:
            self.order[key] = min(order, self.order.get(key, order))
            if key in self.items:
                return
            self.items[key], self.waiting[key] = {"state": "waiting"}, source
            self._one_more()

    def take(self, key: str, item: dict) -> None:
        """A source that was read before, or given by the person."""
        with self.lock:
            self.items[key] = item
            self.waiting.pop(key, None)

    def first(self, key: str) -> None:
        """The person has just asked for it: it goes before all the others."""
        with self.lock:
            self.asked += 1
            self.order[key] = -float(self.asked)
            if key in self.waiting:  # everybody is busy: one more for it
                self._one_more(AT_ONCE + self.asked)

    def stop(self) -> None:
        """Nothing more is begun."""
        with self.lock:
            self.stopped = True
            self.waiting.clear()

    def forget(self, key: str) -> None:
        with self.lock:
            for known in (self.items, self.waiting, self.tries):
                known.pop(key, None)

    def known(self, key: str) -> dict:
        with self.lock:
            return self.items.get(key, {"state": "none"})

    def wake(self, spent: bool = True) -> None:
        """Whoever has failed is asked again at once; with `spent` also one whose free allowance was used up."""
        self.finder.works.wake(spent)

    def look(self, source: dict, tell: Callable[[dict], None] = lambda so_far: None) -> dict:
        """What a source is, and its text."""
        return self.finder.look(source, tell)

    # ---- the threads that read --------------------------------------------------------------------------------------

    def _one_more(self, most: int = 0) -> None:
        if self.workers < (most or AT_ONCE):
            self.workers += 1
            threading.Thread(target=self._work, daemon=True, name="source").start()

    def _work(self) -> None:
        while turn := self._next():
            RANK.of = lambda key=turn.key: self.order.get(key, 0.0)
            item = self._finish(turn, self._read(turn))
            # the disk is full, say: what was read is known until SaysWhere stops, and the others go on
            with contextlib.suppress(Exception):
                if item:
                    self.keep(turn.key, item)

    def _next(self) -> _Turn | None:
        """The source that is wanted first; None, and this thread ends, if there is none."""
        with self.lock:
            if not self.waiting:
                self.workers -= 1
                return None
            key = min(self.waiting, key=lambda one: self.order[one])
            turn = _Turn(key, self.waiting.pop(key), self.items[key])
            if turn.item["state"] != "done":  # what is asked again stays as it is until then
                turn.item = self.items[key] = {"state": "reading"}
            return turn

    def _read(self, turn: _Turn) -> dict:
        started = time.monotonic()
        try:
            item = self.look(turn.source, lambda so_far: self._tell(turn, so_far))
        except Exception as error:  # one source that breaks the reading of it is that source's trouble alone
            item = {"outcome": "error", "note": f"{type(error).__name__}: {error}"[:200]}
        return {**item, "state": "done", "seconds": round(time.monotonic() - started, 1)}

    def _tell(self, turn: _Turn, so_far: dict) -> None:
        """What is known of a source before its text is found."""
        with self.lock:
            if self.items.get(turn.key) is turn.item and turn.item["state"] != "done":
                turn.item = self.items[turn.key] = {**so_far, "state": "reading"}

    def _finish(self, turn: _Turn, item: dict) -> dict | None:
        """What is known of a source from now on; None if it was removed, or given by hand meanwhile."""
        with self.lock:
            if self.items.get(turn.key) is not turn.item:
                return None
            if turn.item.get("sentences") and not item.get("sentences"):
                item = turn.item
            self.items[turn.key] = item
            if {item["outcome"], item.get("without")} & AGAIN or item.get("unreached") or item.get("missed"):
                self._later(turn.key, turn.source, item)
            return item

    def _later(self, key: str, source: dict, item: dict) -> None:
        self.tries[key] = self.tries.get(key, 0) + 1
        if self.tries[key] <= TRIES and not self.stopped:
            self.late[key] = source, item
            if len(self.late) == 1:
                threading.Thread(target=self._once_more, daemon=True).start()

    def _once_more(self) -> None:
        time.sleep(self.patience)
        with self.lock:
            late, self.late = self.late, {}
            self.wake(spent=False)  # or a try that comes while a silent service is left alone would ask nobody
            for key, (source, item) in late.items():
                if self.items.get(key) is item and not self.stopped:  # neither removed nor given by hand meanwhile
                    self.waiting[key] = source
                    self._one_more()
