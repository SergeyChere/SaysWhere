# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 SergeyChere
"""Who may ask the window."""

from __future__ import annotations

import os
import secrets
from http import HTTPStatus
from typing import NamedTuple

from ..text import Worded
from .callers import own, whose

HERE = ("127.0.0.1", "localhost")


class Refusal(NamedTuple):
    why: str
    status: HTTPStatus


class Guard:
    """One request: which page has made it, and whether it brings the key of the window."""

    def __init__(self, headers, port: int, server):
        """`port`: from which the caller asks."""
        self.headers, self.port, self.server = headers, port, server

    def is_from_page(self, at_the_door: bool = False) -> bool:
        """A request that this page made: its address is this computer's own, so that no web site's name was pointed
        here (DNS rebinding), and the browser names no other site as the one that asks. The page itself, which holds
        nothing, may be opened from anywhere (`at_the_door`)."""
        host = (self.headers.get("Host") or "").strip().lower()
        origin, site = self.headers.get("Origin"), self.headers.get("Sec-Fetch-Site")
        if host.rsplit(":", 1)[0] not in HERE or origin not in (None, f"http://{host}"):
            return False
        return at_the_door or site in (None, "same-origin", "none")

    def has_the_key(self) -> bool:
        given = dict(part.strip().partition("=")[::2] for part in (self.headers.get("Cookie") or "").split(";"))
        mine = given.get(self.server.cookie, "").encode("utf-8", "replace")
        return secrets.compare_digest(mine, self.server.key.encode())

    def lets_in(self, key: str) -> bool:
        """Whether whoever opens the page gets the key: he brings a ticket, or is a program of the same person."""
        if not self._is_of_another() and self.server.opens(key):
            return True
        return not self.has_the_key() and own(self.port, self.server.server_address[1])

    def refusal(self) -> Refusal | None:
        """Why a request is not answered; None for one of this page that brings the key."""
        if not self.is_from_page():
            why = Worded("only the window itself may ask this; open it as http://127.0.0.1:PORT")
            return Refusal(why, HTTPStatus.FORBIDDEN)
        if self._is_of_another() or not self.has_the_key():
            why = Worded("this window is locked: start SaysWhere once more, without stopping it")
            return Refusal(why, HTTPStatus.UNAUTHORIZED)
        # a newer SaysWhere may read a manuscript otherwise, and number its phrases so
        if self.headers.get("X-Start") not in (None, self.server.start):
            return Refusal("SaysWhere was started anew: load this page once more", HTTPStatus.CONFLICT)
        return None

    def _is_of_another(self) -> bool:
        """Whether the system says that another person's program is asking. An administrator's is not turned away: it
        can read the folder as well, and on Windows' Linux it is the way from the browser to here."""
        person = whose(self.port, self.server.server_address[1])
        return person not in (None, 0, os.getuid() if hasattr(os, "getuid") else None) and os.getuid() != 0
