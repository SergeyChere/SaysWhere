# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The window through its own server, and the command that opens it."""

import contextlib
import json
import os
import socket
import subprocess
import sys
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

from sayswhere import home
from sayswhere.review.answers import CONFIRMS
from sayswhere.window import callers, guard
from sayswhere.window.server import make_server
from tests.support import ROOT
from tests.support.cases import TEXT, WindowCase, manuscript


class WindowTests(WindowCase):
    def test_the_whole_way_through_the_server(self):
        status, body, headers = self.ask("/")
        self.assertEqual(
            (status, headers["Cache-Control"], "default-src 'none'" in headers["Content-Security-Policy"]),
            (200, "no-store", True),
        )
        self.assertIn(b"SaysWhere", body)
        state = json.loads(self.ask("/api/state")[1])
        self.assertEqual((state["email"], state["key"], state["documents"]), ("tests@example.org", "", []))
        key = json.loads(self.ask("/api/documents", manuscript(), name="my%20paper.pdf")[1])["id"]
        document, at = self.home.document(key), f"/api/documents/{key}"
        self.read(document)
        self.assertEqual(json.loads(self.ask(at)[1])["name"], "my paper.pdf")
        self.assertEqual(self.ask(at + "/pages/0?width=400")[1][:8], b"\x89PNG\r\n\x1a\n")
        i, one = self.check(document, "Aspirin lowers the risk")
        _, left, top, right, bottom = json.loads(self.ask(at)[1])["phrases"][str(i)]["at"][0]
        self.assertEqual(
            json.loads(self.ask(f"{at}/phrase?page=0&x={(left + right) / 2}&y={(top + bottom) / 2}")[1])["phrase"], i
        )
        self.assertEqual(json.loads(self.ask(f"{at}/phrase?page=0&x=0.99&y=0.99")[1]), {})
        view = json.loads(self.ask(f"{at}/view?phrase={i}&source={one['source']}")[1])
        self.assertEqual(view["outcome"], "read")
        said = {"phrase": i, "source": one["source"], "answer": CONFIRMS, "place": 1}
        self.assertIn(
            "read anew", json.loads(self.ask(at + "/answer", {**said, "sha256": "of another text"})[1])["error"]
        )
        said = json.loads(self.ask(at + "/answer", {**said, "sha256": view["sha256"]})[1])
        self.assertEqual(said["answers"], {one["id"]: CONFIRMS})
        self.assertEqual(json.loads(self.ask(at + "/undo", {})[1])["back"], {"phrase": i, "source": one["source"]})
        self.assertIsNone(json.loads(self.ask(at + "/undo", {})[1])["back"])
        self.ask(
            f"{at}/file?phrase={i}&source={one['source']}&cite={one['cite']}",
            b"A text of plain words, long enough.",
            name="a.txt",
        )
        status, body, headers = self.ask(f"{at}/files/{one['source']}/a.txt")
        self.assertEqual(
            (status, body, headers["Content-Type"]),
            (200, b"A text of plain words, long enough.", "text/plain; charset=utf-8"),
        )
        saved = (
            b"<!DOCTYPE html><html><body><script>alert(1)</script><p>Aspirin lowers the risk of stroke, says this "
            b"page.</p></body></html>"
        )
        self.ask(f"{at}/file?phrase={i}&source={one['source']}&cite={one['cite']}", saved, name="saved.html")
        place = json.loads(self.ask(f"{at}/view?phrase={i}&source={one['source']}")[1])["places"][0]
        self.assertEqual(
            (place["text"], place["opens"].split("#")[0]),
            ("Aspirin lowers the risk of stroke, says this page.", f"{at}/files/{one['source']}/saved.html"),
        )
        with urllib.request.urlopen(
            urllib.request.Request(self.base + place["opens"].split("#")[0], headers={"Cookie": self.cookie}),
            timeout=20,
        ) as answer:
            self.assertEqual((answer.read(), answer.headers["Content-Type"]), (saved, "text/html"))
            # no program in it runs
            self.assertTrue(
                any(
                    rule.startswith("sandbox; default-src 'none'")
                    for rule in answer.headers.get_all("Content-Security-Policy")
                )
            )
        self.assertIn(b"Citations of my paper.pdf", self.ask(at + "/report")[1])
        for path, body, status in (
            ("/api/documents/0123456789abcdef", None, 404),
            (at + "/nothing", None, 404),
            (at + "/view?phrase=999&source=x", None, 400),
            (at + "/pages/99", None, 400),
            (at + "/answer", {"phrase": i, "source": one["source"], "answer": "maybe"}, 400),
            (at + "/choose", {"phrase": i, "said": ""}, 400),
            ("/api/settings", {"email": "nobody"}, 400),
            ("/api/settings", {"email": "и@b.cd"}, 400),
        ):
            self.assertEqual(self.ask(path, body)[0], status, path)
        self.assertEqual(self.ask("/api/documents", b"\x00\x01\x02 no text", name="a.bin")[0], 400)
        self.assertEqual(self.ask(at + "/remove", {"sure": True})[0], 200)
        self.assertEqual(self.ask(at)[0], 404)

    def test_no_browser_translates_the_page_by_itself(self):
        """One that translates every English page would send the words of the manuscript to its maker, unasked."""
        paper = self.home.add("short.txt", TEXT.encode())
        self.read(paper)
        for path in ("/", f"/api/documents/{paper.id}/report"):
            page = self.ask(path)[1].decode().replace('"', "").lower()
            self.assertIn("<html lang=en translate=no>", page, path)
            self.assertIn("<meta name=google content=notranslate>", page, path)

    def test_the_command(self):
        """It says where the window is; started again, it finds the one that is open."""
        with socket.socket() as free:
            free.bind(("127.0.0.1", 0))
            port = str(free.getsockname()[1])
        start = [sys.executable, "-B", "-m", "sayswhere", "--no-browser", "--port", port]
        with subprocess.Popen(start, stdout=subprocess.PIPE, text=True, cwd=ROOT) as first:
            try:
                address = first.stdout.readline().strip().removesuffix(" (Quit in the window stops it, or Ctrl+C here)")
                self.assertRegex(address, rf"^SaysWhere is at http://127\.0\.0\.1:{port}/\?key=[\w-]{{43}}$")
                again = subprocess.run(start, stdout=subprocess.PIPE, text=True, timeout=30, cwd=ROOT)
                self.assertEqual((again.returncode, again.stdout.strip()), (0, address + " (open already)"))
                measuring = subprocess.run(
                    [*start, "--measure"], stdout=subprocess.PIPE, text=True, timeout=30, cwd=ROOT
                )
                self.assertEqual(measuring.stdout.strip(), address + "#measure (open already)")
                self.assertEqual((home.folder() / "window.json").stat().st_mode & 0o77 if os.name != "nt" else 0, 0)
                key = address.split("?key=")[1]
                quit_ = urllib.request.Request(
                    f"http://127.0.0.1:{port}/api/quit",
                    b"{}",
                    {"Content-Type": "application/json", "Cookie": f"sayswhere-{port}={key}"},
                )
                with urllib.request.urlopen(quit_, timeout=10) as answer:
                    self.assertEqual(answer.read(), b"{}")
                self.assertEqual((first.wait(timeout=20), (home.folder() / "window.json").exists()), (0, False))
            finally:
                first.terminate()

    def test_nobody_needs_it(self):
        """A SaysWhere without a terminal stops soon after its page was closed, or when no page asks for long; not while
        one does. One that is locked asks as well, and does not count."""

        def post(server, said, key=""):
            with contextlib.suppress(OSError):  # it is refused, or nobody is there any more
                urllib.request.urlopen(
                    urllib.request.Request(
                        f"http://127.0.0.1:{server.server_address[1]}/api/here",
                        said,
                        {"Content-Type": "application/json", "Cookie": f"{server.cookie}={key or server.key}"},
                    ),
                    timeout=2,
                ).close()

        for said, stops in ((b'{"closed": true}', True), (b"{}", False)):
            server = make_server(self.home)
            running = threading.Thread(target=server.serve_forever, args=(0.02,), daemon=True)
            running.start()
            resting = threading.Thread(target=server.rest, args=(0.05, 0.2, 60.0), daemon=True)
            resting.start()
            post(server, said)
            for _ in range(30):
                running.join(0.05)
                if stops and running.is_alive():
                    post(server, b"{}", "of an earlier start")
            self.assertEqual(running.is_alive(), not stops)
            if not stops:
                post(server, b'{"closed": true}')
                post(server, b"{}")  # another page is open
                running.join(1.0)
                self.assertTrue(running.is_alive())
                server.shutdown()
            server.server_close()

    def test_the_start_does_not_wait_for_the_network(self):
        """Python's own server asks it for the name of this computer; a Mac took 35 seconds to say that there is
        none."""
        with (
            mock.patch("socket.getfqdn", side_effect=AssertionError("the network was asked")),
            make_server(self.home) as server,
        ):
            self.assertEqual(server.server_address[0], "127.0.0.1")

    def test_the_persons_own_browser(self):
        """It needs no key, whichever browser it is and however SaysWhere was started: the system says whose program is
        asking, and the door has the key for it. Nothing else of the window is answered without the key."""
        with socket.create_connection(self.server.server_address) as line:
            ports = line.getsockname()[1], self.server.server_address[1]
            self.assertEqual(callers.own(*ports), sys.platform == "win32" or os.getuid() != 0)
            self.assertFalse(callers.own(1, ports[1]))
            self.assertFalse(callers.own(ports[0], 1))
        for own in (True, False):
            with mock.patch.object(guard, "own", return_value=own) as asked:
                self.assertEqual(self.door(), (200, self.cookie if own else ""))
                self.assertEqual(self.door("/?key=of-an-earlier-start"), (303, self.cookie) if own else (200, ""))
                self.assertEqual(self.ask("/api/state", Cookie="")[0], 401)
                asked.reset_mock()
                self.assertEqual(self.door("/", self.cookie), (200, ""))
                self.assertFalse(asked.called)  # who brings the key is not looked up

    def test_the_key_of_openalex(self):
        """It is kept as the e-mail is, and the window shows that it is there and which one, but not the whole: windows
        get photographed. What is shown can be saved again and changes nothing; an empty field does without a key."""

        def shown():
            return json.loads(self.ask("/api/state")[1])["key"]

        def kept():
            return home.settings()["openalex_key"]

        self.assertEqual(shown(), "")
        self.assertEqual(self.ask("/api/settings", {"email": "a@b.cd", "key": "qX7-made.up_key9Zk4"})[0], 200)
        self.assertEqual((shown(), kept()), ("\u2022" * 8 + "9Zk4", "qX7-made.up_key9Zk4"))
        self.assertEqual(self.ask("/api/settings", {"email": "other@b.cd", "key": shown()})[0], 200)
        self.assertEqual((home.settings()["email"], kept()), ("other@b.cd", "qX7-made.up_key9Zk4"))
        self.assertEqual(self.ask("/api/settings", {"email": "a@b.cd", "key": shown() + "x"})[0], 400)
        self.assertEqual(kept(), "qX7-made.up_key9Zk4")
        self.ask("/api/settings", {"email": "a@b.cd", "key": "short"})
        self.assertEqual((shown(), kept()), ("\u2022" * 8, "short"))
        self.ask("/api/settings", {"email": "a@b.cd", "key": ""})
        self.assertEqual((shown(), kept()), ("", ""))

    def test_nothing_is_asked_for_before_an_e_mail_is_given(self):
        (home.folder() / "settings.json").unlink()
        fresh = self.begun()
        document = fresh.add("manuscript.txt", TEXT.encode())
        i, one = self.check(document, "Aspirin lowers the risk")
        self.assertEqual(
            (fresh.reader, document.view(i, one["source"])["state"], self.services.hits), (None, "none", [])
        )
        fresh.set("someone@example.org", "key-1")
        self.read(document)
        self.assertEqual(document.view(i, one["source"])["outcome"], "read")
        self.assertEqual(Path(home.folder() / "settings.json").stat().st_mode & 0o77 if os.name != "nt" else 0, 0)


if __name__ == "__main__":
    unittest.main()
