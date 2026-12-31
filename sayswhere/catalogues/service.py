# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""One service, asked politely."""

from __future__ import annotations

import json
import threading
import time
import urllib.request

from ..net import Gate, agent

MAX_ANSWER = 20_000_000  # bytes of one answer of a service


class Service:
    """One service, asked politely: a few requests at a time, a pause between them, the contact in the User-Agent. One
    that failed three times in a row is left alone for a minute, and for two, four and eight if it goes on so."""

    def __init__(
        self,
        name: str,
        contact: str,
        pause: float,
        at_once: int = 1,
        proxies: dict | None = None,
        timeout: float = 30.0,
    ):
        self.name, self.agent, self.gate, self.timeout = name, agent(contact), Gate(pause, at_once), timeout
        self.state, self.failed, self.until = threading.local(), 0, 0.0
        self.opener = urllib.request.build_opener(
            *([urllib.request.ProxyHandler(proxies)] if proxies is not None else [])
        )

    @property
    def trouble(self) -> str:
        """Why this thread's last request got no answer. "There is no such thing" is an answer; an error is none."""
        return getattr(self.state, "trouble", "")

    def _ended(self, status: int, trouble: str = "", body: bytes = b"") -> tuple[int, bytes]:
        self.state.trouble = f"{self.name} {trouble}" if trouble else ""
        self.failed = self.failed + 1 if trouble else 0
        self.until = time.monotonic() + (60.0 * 2 ** min(3, max(0, self.failed // 3 - 1)) if self.gate.pause else 0.0)
        return status, body

    def get(self, url: str, accept: str = "application/json", none: tuple = (404,)) -> tuple[int, bytes]:
        """The status and the body of an answer; 0 when nothing came. `none`: what says that there is no such thing."""

        def alone():
            return self.failed >= 3 and time.monotonic() < self.until

        request = urllib.request.Request(url, headers={"User-Agent": self.agent, "Accept": accept})
        for left in (2, 1, 0) if not alone() else ():
            with self.gate():
                if alone():  # it fell silent while this one waited for its turn
                    break
                try:
                    with self.opener.open(request, timeout=self.timeout) as answer:
                        return self._ended(answer.status, body=answer.read(MAX_ANSWER))
                except urllib.error.HTTPError as error:
                    # it asks for patience, or has stumbled
                    if (
                        left
                        and error.code not in none
                        and (error.code in (429, 503) or error.code >= 500 and left == 2)
                    ):
                        asked = error.headers.get("Retry-After") or ""
                        self.gate.hold(
                            min(30.0, float(asked)) if asked.isdecimal() else 5.0 if self.gate.pause else 0.0
                        )
                        continue
                    return self._ended(
                        error.code, "" if error.code in none else f"answered with an error ({error.code})"
                    )
                except (urllib.error.URLError, OSError, ValueError):
                    return self._ended(0, "did not answer")
        self.state.trouble = f"{self.name} did not answer"
        return 0, b""

    def json(self, url: str, key: str) -> tuple[int, dict]:
        """The status and an answer in JSON, {} for none; what does not hold `key` is no answer."""
        status, body = self.get(url)
        try:
            data = json.loads(body) if status == 200 else {}
        except ValueError:
            data = {}
        if status == 200 and not (isinstance(data, dict) and key in data):
            self._ended(status, "gave an answer that cannot be read")
            data = {}
        return status, data
