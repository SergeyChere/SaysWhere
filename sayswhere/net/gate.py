# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Requests one after another, as fast as a service or a site allows."""

from __future__ import annotations

import threading
import time
from contextlib import contextmanager

RANK = threading.local()  # .of: a function that says how soon this thread's answer is needed, the smallest first


def rank() -> float:
    return getattr(RANK, "of", lambda: 0.0)()


class Gate:
    """So many requests at a time, a pause between them, and whoever is needed soonest goes first. A site gets one at a
    time, and its pause begins when it has answered."""

    def __init__(self, pause: float, at_once: int = 1):
        self.pause, self.at_once, self.next, self.busy = pause, at_once, float("-inf"), 0
        self.waiting: list = []
        self.turn = threading.Condition()

    @contextmanager
    def __call__(self):
        ticket = [getattr(RANK, "of", None) or (lambda: 0.0)]
        with self.turn:
            self.waiting.append(ticket)
            try:
                while True:
                    left = self.next - time.monotonic()
                    if self.busy < self.at_once and left <= 0 and min(self.waiting, key=lambda t: t[0]()) is ticket:
                        break
                    self.turn.wait(timeout=min(left, 0.25) if left > 0 else 0.25)
            finally:
                self.waiting.remove(ticket)
            self.busy += 1
            self.next = time.monotonic() + self.pause
            self.turn.notify_all()
        try:
            yield
        finally:
            with self.turn:
                self.busy -= 1
                if self.at_once == 1:
                    self.next = max(self.next, time.monotonic() + self.pause)
                self.turn.notify_all()

    def hold(self, seconds: float) -> None:
        """No request for so long: the other side has asked for it."""
        with self.turn:
            self.next = max(self.next, time.monotonic() + seconds)
