# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 SergeyChere
"""One service, asked politely."""

from __future__ import annotations

import json
import threading
import time
import urllib.error
import urllib.request

from ...net import Gate, agent
from ...text import Worded
from .addresses import Manners

MAX_ANSWER = 20_000_000  # bytes of one answer of a service
TIMEOUT = 30.0  # seconds
PATIENCE, LONGEST_PATIENCE = 5.0, 30.0  # seconds before it is asked again, if it does not say how many
TOO_FAST = 429  # it has been asked too often: an answer that may be repeated to the same question for some seconds
SLOWER, SLOWEST = 1.5, 2.0  # so many times as long are the pauses then, but no longer than so many seconds
FAILURES = 3  # in a row, and it is left alone
LEFT_ALONE = 60.0  # seconds, and twice, four and eight times as long if it goes on so


class Service:
    """One service: a few requests at a time, a pause between them, the contact in the User-Agent. One that failed
    three times in a row is left alone for a while."""

    def __init__(self, name: str, manners: Manners, pauses: int = 1, at_once: int = 1, timeout: float = TIMEOUT):
        """`pauses`: how many of the shortest ones it wants between two requests."""
        self.name, self.agent, self.timeout = name, agent(manners.contact), timeout
        self.gate = Gate(pauses * manners.pause, at_once)
        self.state, self.failed, self.until = threading.local(), 0, 0.0
        proxies = [] if manners.proxies is None else [urllib.request.ProxyHandler(manners.proxies)]
        self.opener = urllib.request.build_opener(*proxies)

    @property
    def trouble(self) -> str:
        """Why this thread's last request got no answer. "There is no such thing" is an answer; an error is none."""
        return getattr(self.state, "trouble", "")

    @trouble.setter
    def trouble(self, said: str) -> None:
        self.state.trouble = said

    def get(self, url: str, accept: str = "application/json", none: tuple = (404,)) -> tuple[int, bytes]:
        """The status and the body of an answer; 0 when nothing came. `none`: what says that there is no such thing."""
        request = urllib.request.Request(url, headers={"User-Agent": self.agent, "Accept": accept})
        for left in (2, 1, 0):
            if self._is_left_alone():
                break
            with self.gate():
                if self._is_left_alone():  # it fell silent while this one waited for its turn
                    break
                answer = self._ask(request, none, left)
            if answer:
                return answer
        self.trouble = Worded("{0} did not answer", self.name)
        return 0, b""

    def json(self, url: str, key: str = "") -> tuple[int, dict]:
        """The status and an answer in JSON, {} for none; what does not hold `key` is no answer."""
        status, body = self.get(url)
        if status != 200:
            return status, {}
        try:
            data = json.loads(body)
        except ValueError:
            data = None
        if isinstance(data, dict) and (not key or key in data):
            return status, data
        self._ended(status, Worded("{0} gave an answer that cannot be read", self.name))
        return status, {}

    def _is_left_alone(self) -> bool:
        return self.failed >= FAILURES and time.monotonic() < self.until

    def _ask(self, request: urllib.request.Request, none: tuple, left: int) -> tuple[int, bytes] | None:
        """An answer; None if it asks for patience, or has stumbled, and is to be asked again."""
        try:
            with self.opener.open(request, timeout=self.timeout) as answer:
                return self._ended(answer.status, body=answer.read(MAX_ANSWER))
        except urllib.error.HTTPError as error:
            if error.code in none:
                return self._ended(error.code)
            if error.code == TOO_FAST:
                self.gate.pause = min(SLOWER * self.gate.pause, max(SLOWEST, self.gate.pause))
            if left and (error.code in (TOO_FAST, 503) or error.code >= 500 and left == 2):
                self._wait_for(error.headers.get("Retry-After") or "", (3 - left) * PATIENCE)
                return None
            return self._ended(error.code, Worded("{0} answered with an error ({1})", self.name, error.code))
        except (urllib.error.URLError, OSError, ValueError):
            return self._ended(0, Worded("{0} did not answer", self.name))

    def _wait_for(self, asked: str, seconds: float) -> None:
        """So many seconds, if the service has not asked for others."""
        seconds = min(LONGEST_PATIENCE, float(asked)) if asked.isdecimal() else seconds
        self.gate.hold(seconds if asked or self.gate.pause else 0.0)

    def _ended(self, status: int, trouble: str = "", body: bytes = b"") -> tuple[int, bytes]:
        self.trouble = trouble
        self.failed = self.failed + 1 if trouble else 0
        times = 2 ** min(3, max(0, self.failed // FAILURES - 1))
        self.until = time.monotonic() + (LEFT_ALONE * times if self.gate.pause else 0.0)
        return status, body


class Client:
    """What those who ask the services have in common. `services`: the one whose troubles are told comes first."""

    name: str
    services: tuple[Service, ...]

    @property
    def trouble(self) -> str:
        """Why the last question of this thread was not answered; "" if it was."""
        return self.services[0].trouble

    @property
    def is_silent(self) -> bool:
        return any(service.trouble for service in self.services)

    def forget_trouble(self) -> None:
        """Before a question that may not be asked after all."""
        for service in self.services:
            service.trouble = ""

    def wake(self) -> None:
        """If it has failed, it is asked again at once."""
        for service in self.services:
            service.failed = 0
