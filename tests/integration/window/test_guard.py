# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Nobody but the person gets into the window."""

import json
import os
import re
import socket
import sys
import unittest
from pathlib import Path
from unittest import mock

from sayswhere import home
from sayswhere.review.answers import CONFIRMS
from sayswhere.window import callers, guard
from sayswhere.window.server import make_server
from tests.support.cases import TEXT, WindowCase


class GuardTests(WindowCase):
    def test_nobody_else_may_ask(self):
        """Another site in the same browser, or a name that was pointed at this computer, gets nothing."""
        port = self.base.rsplit(":", 1)[1]
        for headers in (
            {"Host": f"evil.example:{port}"},
            {"Origin": "https://evil.example"},
            {"Sec-Fetch-Site": "cross-site"},
            {"Sec-Fetch-Site": "same-site"},
        ):
            for path, body in (("/api/state", None), ("/api/settings", {"email": "a@b.cd"})):
                self.assertEqual(self.ask(path, body, **headers)[0], 403, headers)
            for part in ("/logo.png", "/style.css", "/scripts/main.js"):
                self.assertEqual(self.ask(part, **headers)[0], 403, (part, headers))
        self.assertEqual(self.ask("/", **{"Sec-Fetch-Site": "cross-site"})[0], 200)  # a link to the window opens it
        self.assertEqual(self.ask("/api/settings", {"email": "a@b.cd"}, **{"Content-Type": "text/plain"})[0], 415)
        self.assertEqual(self.server.server_address[0], "127.0.0.1")

    def test_a_page_of_an_earlier_start(self):
        """SaysWhere was started anew, a newer one maybe, which reads the manuscript otherwise: the phrase that a page
        from before calls its twelfth may be another now. The page is told so, and nothing that it says is written down.
        """
        document = self.home.add("a.txt", TEXT.encode())
        self.read(document)
        i, one = self.check(document, "Aspirin lowers the risk")
        start = re.search(r'name="start" content="([^"]*)"', self.ask("/")[1].decode())[1]
        said = {
            "phrase": i,
            "source": one["source"],
            "answer": CONFIRMS,
            "sha256": document.view(i, one["source"])["sha256"],
            "place": 0,
        }
        for path, body in (
            ("/api/state", None),
            ("/api/here", {}),
            (f"/api/documents/{document.id}/state", None),
            (f"/api/documents/{document.id}/answer", said),
        ):
            status, answer, _ = self.ask(path, body, **{"X-Start": "an earlier one"})
            self.assertEqual(
                (status, json.loads(answer)),
                (409, {"error": "SaysWhere was started anew: load this page once more"}),
                path,
            )
            self.assertEqual(document.answers_that_stand(), {}, path)
            self.assertEqual(self.ask(path, body, **{"X-Start": start})[0], 200, path)
        self.assertEqual(len(document.answers_that_stand()), 1)
        with make_server(self.home) as other:
            self.assertNotEqual(other.start, self.server.start)

    def test_the_key(self):
        """Nobody on this computer gets an answer without the key of this start, not even its settings. The key opens
        the window and goes into a cookie; the ticket that the browser's address holds does so once."""
        key = self.home.add("a.txt", TEXT.encode()).id
        for cookie in (
            "",
            "sayswhere=x",
            f"{self.server.cookie}=",
            f"{self.server.cookie}={self.server.key[:-1]}",
            f"sayswhere-1={self.server.key}",
            f"{self.server.cookie}=é",
        ):
            for path, body, name in (
                ("/api/state", None, ""),
                (f"/api/documents/{key}", None, ""),
                (f"/api/documents/{key}/report", None, ""),
                ("/api/settings", {"email": "a@b.cd"}, ""),
                ("/api/ticket", {}, ""),
                ("/api/documents", b"A text of plain words.", "a.txt"),
            ):
                self.assertEqual(self.ask(path, body, name=name, Cookie=cookie)[0], 401, (cookie, path))
        # the page itself holds nothing
        self.assertEqual(
            (self.ask("/", Cookie="")[0], len(self.home.listed()), home.settings()["email"]),
            (200, 1, "tests@example.org"),
        )
        self.assertEqual(self.ask("/logo.png", Cookie="")[1][:4], b"\x89PNG")
        self.assertEqual(self.ask("/scripts/../../handler.py", Cookie="")[0], 401)
        ticket = json.loads(self.ask("/api/ticket", {})[1])["ticket"]
        with mock.patch.object(guard, "own", return_value=False):  # the system does not say whose program it is
            for given, status in (
                (self.server.key, 303),
                (ticket, 303),
                (ticket, 200),
                ("wrong", 200),
                ("", 200),
                (self.server.key, 303),
            ):
                self.assertEqual(self.door(f"/?key={given}"), (status, self.cookie if status == 303 else ""), given)
        with make_server(self.home) as other:
            self.assertNotEqual(other.key, self.server.key)

    def test_a_connection_with_the_same_ports(self):
        """The person's browser may have the two numbers in a connection to a server elsewhere, and somebody else, who
        sees that, may call at the window from the same port: it is the connection within this computer that counts."""
        here, elsewhere = (
            f"{int.from_bytes(socket.inet_aton(address), sys.byteorder):08X}" for address in ("127.0.0.1", "10.1.2.3")
        )
        line = (
            "   {}: {}:D431 {}:20E9 01 00000000:00000000 00:00000000 00000000  {}        0 12345 1 0000000000000000 "
            "20 4 30 10 -1"
        ).format
        for table, person in (
            ([line(0, elsewhere, elsewhere, 1000), line(1, here, here, 1001)], 1001),
            ([line(0, here, elsewhere, 1000)], None),
            ([line(0, "0" * 16 + "FFFF0000" + here, "0" * 16 + "FFFF0000" + here, 1002)], 1002),
        ):
            with mock.patch.object(
                Path, "read_text", return_value="\n".join(["  sl  local_address rem_address   st", *table]) + "\n"
            ):
                self.assertEqual(callers.whose(0xD431, 0x20E9), person)

    @unittest.skipUnless(sys.platform == "linux", "only Linux tells whose the others are")
    def test_another_person_of_this_computer(self):
        """With the right key as well: the system says that the program is not this person's."""
        self.assertEqual(self.ask("/api/state")[0], 200)
        with socket.create_connection(self.server.server_address) as line:
            self.assertEqual(callers.whose(line.getsockname()[1], self.server.server_address[1]), os.getuid())
            self.assertIsNone(callers.whose(1, self.server.server_address[1]))
        for person, me, status in (
            (4321, 1234, 401),
            (1234, 1234, 200),
            (0, 1234, 200),
            (4321, 0, 200),
            (0, 0, 200),
            (None, 1234, 200),
        ):
            with (
                mock.patch.object(guard, "whose", return_value=person),
                mock.patch.object(callers, "whose", return_value=person),
                mock.patch.object(os, "getuid", return_value=me),
            ):
                self.assertEqual(self.ask("/api/state")[0], status, (person, me))
                self.assertEqual(self.door(), (200, self.cookie if (person, me) == (1234, 1234) else ""), (person, me))
                with mock.patch.object(self.server, "opens", return_value=True) as asked:
                    self.ask("/?key=" + self.server.key)
                    self.assertEqual(asked.called, status == 200)


if __name__ == "__main__":
    unittest.main()
