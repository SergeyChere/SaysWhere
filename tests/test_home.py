# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The person's folder, and what was kept in it while the program was called waldoc."""

import json
import os
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock

from sayswhere import home


class FolderTests(unittest.TestCase):
    def setUp(self):
        own = tempfile.TemporaryDirectory(prefix="sayswhere-test-", ignore_cleanup_errors=True)
        self.addCleanup(own.cleanup)
        self.old, self.new = Path(own.name, ".waldoc"), Path(own.name, ".sayswhere")
        for change in (mock.patch.object(Path, "home", return_value=Path(own.name)), mock.patch.dict(os.environ)):
            change.start()
            self.addCleanup(change.stop)
        for name in ("SAYSWHERE_HOME", "SAYSWHERE_OPENALEX_KEY"):
            os.environ.pop(name, None)

    def kept(self, **note) -> None:
        """What an older version has left."""
        (self.old / "documents" / "1f0c").mkdir(parents=True)
        for name, said in (
            ("settings.json", {"email": "tests@example.org", "openalex_key": "a-key"}),
            ("documents/1f0c/meta.json", {"name": "my paper.pdf"}),
            ("answers.jsonl", {"answer": "confirms"}),
            ("window.json", note),
        ):
            (self.old / name).write_text(json.dumps(said), encoding="utf-8")

    def test_a_first_start(self):
        self.assertEqual((home.folder(), self.new.is_dir(), self.old.exists()), (self.new, True, False))
        self.assertEqual(self.new.stat().st_mode & 0o77 if os.name != "nt" else 0, 0)
        self.assertEqual(home.settings(), {"email": "", "openalex_key": ""})

    def test_what_was_kept_under_the_old_name(self):
        """The manuscripts, the answers, the e-mail and the key are there after the first start under the new name. The
        note of a window that nobody has closed, after a power cut, say, does not hinder it."""
        self.kept(port=1, key="of a window that is gone")
        self.assertEqual(home.settings(), {"email": "tests@example.org", "openalex_key": "a-key"})
        self.assertEqual(
            (
                json.loads((self.new / "documents/1f0c/meta.json").read_text())["name"],
                (self.new / "answers.jsonl").is_file(),
                self.old.exists(),
            ),
            ("my paper.pdf", True, False),
        )
        self.kept()  # and an older version that is started once more keeps to its own folder
        self.assertEqual((home.folder(), self.old.is_dir()), (self.new, True))

    def test_while_the_old_one_is_open(self):
        """It would go on writing under the old name. So nothing is moved, and nothing is begun beside it: the person
        would take their work for lost. They are told what to do."""

        class Old(BaseHTTPRequestHandler):
            def do_POST(self):  # noqa: N802
                self.rfile.read(int(self.headers["Content-Length"]))
                right = (self.path, self.headers["Cookie"]) == (
                    "/api/ticket",
                    f"waldoc-{self.server.server_address[1]}=its-key",
                )
                self.send_response(200 if right else 401)
                self.end_headers()
                self.wfile.write(b'{"ticket": "one"}' if right else b"{}")

            def log_message(self, *args):
                pass

        with ThreadingHTTPServer(("127.0.0.1", 0), Old) as server:
            threading.Thread(target=server.serve_forever, args=(0.02,), daemon=True).start()
            self.addCleanup(server.shutdown)
            self.kept(port=server.server_address[1], key="its-key")
            with self.assertRaisesRegex(SystemExit, "waldoc is still open"):
                home.folder()
            self.assertEqual((self.old.is_dir(), self.new.exists()), (True, False))
            # another program has the port now
            (self.old / "window.json").write_text(json.dumps({"port": server.server_address[1], "key": "another"}))
            self.assertEqual((home.folder(), self.old.exists()), (self.new, False))
            server.shutdown()

    def test_a_folder_that_cannot_be_moved(self):
        self.kept()
        with (
            mock.patch.object(Path, "rename", side_effect=PermissionError("[WinError 32] another program uses it")),
            self.assertRaisesRegex(SystemExit, "cannot be renamed.*another program uses it.*Close waldoc"),
        ):
            home.folder()
        self.assertEqual((self.old.is_dir(), self.new.exists()), (True, False))
        os.environ["SAYSWHERE_HOME"] = str(self.new.with_name("another"))  # who names a folder means that one
        self.assertEqual((home.folder(), self.old.is_dir()), (self.new.with_name("another"), True))


if __name__ == "__main__":
    unittest.main()
