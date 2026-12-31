# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""One site: its rules, and how much was asked of it."""

from __future__ import annotations

import threading
import time

from .gate import Gate
from .policy import Rules, robots_from, tdm_from
from .request import Client


class Site:
    def __init__(self, client: Client, scheme: str, host: str):
        self.client, self.address, self.host = client, f"{scheme}://{host}", host
        self.gate, self.learning = Gate(client.limits.interval), threading.Lock()
        self.known: Rules | None = None
        self.pages = 0  # that were asked for
        self.stopped = False  # it asked for no more requests

    def rules(self) -> Rules:
        """Learnt once in a session; where the site did not answer for them nothing may be fetched, and the next one who
        comes asks again."""
        with self.learning:
            rules = self.known or self._learn()
            self.known = rules if rules.robots is not None else None
            return rules

    def _learn(self) -> Rules:
        robots = self.client.get_following(f"{self.address}/robots.txt", accept="text/plain,*/*;q=0.1")
        parser, delay, note = robots_from(None if robots.error else robots.status, robots.body)
        if 0 < delay <= self.client.limits.patience:  # it gets the pause that it asks for from its first answer on
            time.sleep(delay)
            self.gate.pause = max(self.client.limits.interval, delay)
            self.gate.hold(delay)
        reserved = f"{self.address}/.well-known/tdmrep.json"
        tdm = self.client.get_following(reserved, accept="application/json,*/*;q=0.1")
        return Rules(parser, delay, tdm_from(tdm.status, tdm.body), note)
