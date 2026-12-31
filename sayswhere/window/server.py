# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The server of the window, for this computer alone."""

from __future__ import annotations

import os
import secrets
import socketserver
import sys
import time
from http.server import ThreadingHTTPServer

from ..review import Home
from .handler import Handler

STEP, CLOSED, QUIET = 5.0, 130.0, 600.0  # seconds, see `Server.rest`


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = os.name != "nt"  # on Windows it would let two windows share a port
    # requests that wait while it is busy: Windows refuses what finds no room, and the page would take SaysWhere for
    # stopped
    request_queue_size = 128

    def __init__(self, address: tuple, handler: type):
        super().__init__(address, handler)
        self.key, self.tickets = secrets.token_urlsafe(32), set()
        self.start = secrets.token_urlsafe(6)  # by which a page is known that an earlier start has served
        # how many requests were let in, and whether the last one said that the page was closed
        self.asked, self.left = 0, False
        self.cookie = f"sayswhere-{self.server_address[1]}"  # a browser sends the cookies of 127.0.0.1 to all its ports

    def server_bind(self) -> None:
        """As the parent does it, but without the name of this computer, for which it would ask the network: a Mac may
        wait half a minute for the answer, and the window with it."""
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]

    def ticket(self) -> str:
        one = secrets.token_urlsafe(24)
        self.tickets.add(one)
        return one

    def opens(self, key: str) -> bool:
        """Whether a key opens the window: its own one always, a ticket once."""
        try:
            self.tickets.remove(key)
            return True
        except KeyError:
            return secrets.compare_digest(key.encode(), self.key.encode())

    def handle_error(self, request, client_address) -> None:
        """Tells a fault on the console, as the parent does; but it is none that a page was closed before its answer
        came."""
        if not isinstance(sys.exception(), ConnectionError):
            super().handle_error(request, client_address)

    def rest(self, step: float = 5.0, closed: float = 130.0, quiet: float = 600.0) -> None:
        """Stops when nobody needs it: two minutes after its page was closed, or when no page has asked for anything for
        ten. An open page asks every minute at least, also behind others. The time that the computer sleeps does not
        count."""
        still = 0.0
        while still < (closed if self.left else quiet):
            before = self.asked
            time.sleep(step)
            still = still + step if self.asked == before else 0.0
        self.shutdown()


def make_server(owner: Home, port: int = 0) -> Server:
    return Server(("127.0.0.1", port), type("Bound", (Handler,), {"owner": owner}))
