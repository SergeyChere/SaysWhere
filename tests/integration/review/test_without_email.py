# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Who gives no e-mail works without the network: nobody is asked for anything, and the sources are the person's own
files."""

import socket
import unittest
from unittest import mock

from sayswhere import home
from sayswhere.review.answers import CONFIRMS
from sayswhere.review.home import Home
from sayswhere.review.report import report
from tests.support.cases import TEXT, ReviewCase

OWN = b"A trial of aspirin\n\nIn older adults aspirin lowered the risk of stroke by a fifth. The nurses wrote it down."


class WithoutEmailTests(ReviewCase):
    def test_a_whole_review_without_one_connection(self):
        """With the real services behind it, and no stand-ins: whoever tried to reach one would be caught here."""
        (home.folder() / "settings.json").unlink()
        with (
            mock.patch.object(socket.socket, "connect", side_effect=AssertionError("a connection")) as connect,
            mock.patch.object(socket, "getaddrinfo", side_effect=AssertionError("an address")) as found,
        ):
            document = Home().add("boats.txt", TEXT.encode())
            i, one = self.check(document, "Aspirin lowers the risk")
            document.give(i, one["source"], one["cite"], "own.txt", OWN)
            view = document.view(i, one["source"])
            self.assertEqual(
                view["places"][0]["text"], "In older adults aspirin lowered the risk of stroke by a fifth."
            )
            document.again(one["source"])
            document.agree([*document.library.sources])
            document.choose(i, said="10.1000/another")
            document.answer(
                {"phrase": i, "source": one["source"], "place": 0, "answer": CONFIRMS, "sha256": view["sha256"]}
            )
            state, text = document.state(), report(document)
        self.assertEqual((connect.call_count, found.call_count), (0, 0))
        self.assertEqual((state["asks"], state["read"]), (False, 1))
        self.assertIn("whether the cited works exist was not looked up", text)

    def test_the_e_mail_taken_back(self):
        """Nothing more goes out, and what was read stays."""
        document = self.home.add("short.txt", TEXT.encode())
        self.read(document)
        i, one = self.check(document, "Aspirin lowers the risk")
        read = document.view(i, one["source"])["places"]
        self.home.set("", "")
        asked = len(self.services.hits)
        other = self.home.add("another.txt", TEXT.replace("Lyon", "Oslo").encode())
        for one_of_them, state in ((document, "done"), (other, "none")):
            view = one_of_them.view(i, one["source"])
            self.assertEqual((view["state"], bool(view.get("places"))), (state, state == "done"))
        self.assertEqual(document.view(i, one["source"])["places"], read)
        self.assertEqual((self.home.reader, len(self.services.hits)), (None, asked))
        self.home.set("tests@example.org", "")
        self.read(other)
        self.assertEqual(other.view(i, one["source"])["places"], read)


if __name__ == "__main__":
    unittest.main()
