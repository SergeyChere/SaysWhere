# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 SergeyChere
"""Many requests at once, a refusal, and a browser that goes away."""

import io
import json
import os
import socket
import struct
import threading
import unittest
from unittest import mock

from sayswhere.window import handler
from sayswhere.window.server import make_server
from tests.support.cases import WindowCase


class RequestTests(WindowCase):
    def test_many_requests_at_once(self):
        """They wait for their turn while the server is busy: what has no room in its queue is refused, on Windows at
        once."""
        server, waiting = make_server(self.home), []  # it does not take anybody in
        try:
            for _ in range(41):
                waiting.append(socket.create_connection(server.server_address, timeout=0.5))
        except OSError:
            pass
        for one in waiting:
            one.close()
        server.server_close()
        self.assertEqual(len(waiting), 41)

    def test_a_refusal_arrives(self):
        """Also when a large file is on its way, which nobody reads: the page says why, and not that SaysWhere does not
        run."""
        large = b"x" * 30_000_000
        self.assertEqual(self.ask("/api/documents", large, name="a.txt", Cookie="")[0], 401)
        with mock.patch.object(handler, "MOST", 1000):
            status, body, _ = self.ask("/api/documents", large, name="a.txt")
        why = {"worded": "a file of 1 to {0} bytes, please", "with": ["1,000"]}
        self.assertEqual((status, json.loads(body)["error"]), (413, why))

    def test_a_browser_that_does_not_wait(self):
        """A page that is closed says so, and its connection ends before the answer is there. That is no fault, and the
        console says nothing of it; of a fault of the program it does."""
        for fault in (None, RuntimeError("a fault of the program")):
            asked, gone, ended = threading.Event(), threading.Event(), threading.Event()

            def listed():
                asked.set()
                gone.wait(10)
                if fault:
                    raise fault
                return []

            def end(request):
                type(self.server).shutdown_request(self.server, request)
                ended.set()

            with (
                mock.patch.object(self.home, "listed", listed),
                mock.patch.object(self.server, "shutdown_request", end),
                mock.patch("sys.stderr", io.StringIO()) as said,
            ):
                with socket.create_connection(self.server.server_address) as line:
                    # nothing more is wanted of it
                    line.setsockopt(
                        socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("hh" if os.name == "nt" else "ii", 1, 0)
                    )
                    line.sendall(
                        f"GET /api/state HTTP/1.1\r\nHost: 127.0.0.1:{self.server.server_address[1]}\r\nCookie: {self.cookie}\r\n\r\n".encode()
                    )
                    self.assertTrue(asked.wait(10))
                gone.set()
                self.assertTrue(ended.wait(10))
            self.assertEqual(
                said.getvalue().splitlines()[-2:-1],
                ["RuntimeError: a fault of the program"] if fault else [],
                said.getvalue(),
            )


if __name__ == "__main__":
    unittest.main()
