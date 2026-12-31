# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The program that packaging/build.py has made, tried as a person uses it, on the system that it is for:

    python -m tests.end_to_end.built [PROGRAM]

It starts, the window opens with its key, a PDF is read and its page is drawn, a second start finds the first, and Quit
ends it."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from tests.support import ROOT
from tests.support.files import column, make_pdf

PNG = b"\x89PNG"
LINES = [
    "Daily aspirin lowers the risk of stroke [1].",
    "",
    "References",
    "",
    "1. Peto R. Aspirin and stroke: a trial. J Neurol 2018;5:1-9.",
]


class Window:
    """The window of a program that has started, by the note that it leaves in the person's folder."""

    def __init__(self, note: Path):
        said = json.loads(note.read_text(encoding="utf-8"))
        self.base = f"http://127.0.0.1:{said['port']}"
        self.cookie = {"Cookie": f"sayswhere-{said['port']}={said['key']}"}
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def ask(self, path: str, body: bytes | None = None, kind: str = "application/json") -> bytes:
        more = {} if body is None else {"Content-Type": kind, "X-Name": "made.pdf"}
        request = urllib.request.Request(self.base + path, body, {**self.cookie, **more})
        with self.opener.open(request, timeout=30) as answer:
            return answer.read()


def started(program: subprocess.Popen, note: Path) -> Window:
    began = time.monotonic()
    while not note.is_file():
        assert program.poll() is None and time.monotonic() < began + 90, f"it did not start: {program.poll()}"
        time.sleep(0.1)
    print(f"ok started in {time.monotonic() - began:.1f} s", flush=True)
    return Window(note)


def reads_a_pdf(window: Window) -> None:
    assert b"SaysWhere" in window.ask("/") and window.ask("/logo.png")[:4] == PNG, "no page, or no logo in it"
    assert b"Where's the quote?" in window.ask("/scripts/beginning.js"), "no scripts of the page"
    print("ok window, version", json.loads(window.ask("/api/state"))["version"], flush=True)
    pdf = make_pdf([column(LINES, 60, 700)])
    paper = json.loads(window.ask("/api/documents", pdf, "application/octet-stream"))["id"]
    shown = json.loads(window.ask(f"/api/documents/{paper}"))
    assert shown["citations"] == [1, 0] and len(shown["pages"]) == 1, shown
    assert window.ask(f"/api/documents/{paper}/pages/0?width=800")[:4] == PNG, "no picture of the page"
    print("ok a PDF is read and drawn", flush=True)


def main(program: str) -> None:
    with tempfile.TemporaryDirectory(prefix="sayswhere-built-", ignore_cleanup_errors=True) as folder:
        start = {"args": [program, "--no-browser"], "env": {**os.environ, "SAYSWHERE_HOME": folder}}
        note = Path(folder) / "window.json"
        with subprocess.Popen(**start) as first:
            try:
                window = started(first, note)
                reads_a_pdf(window)
                again = subprocess.run(**start, timeout=90, check=False)
                assert again.returncode == 0 and first.poll() is None, "a second start did not find the first"
                print("ok started twice", flush=True)
                window.ask("/api/quit", b"{}")
                assert first.wait(timeout=30) == 0 and not note.exists(), "it did not end"
                print("ok quit", flush=True)
            finally:
                if first.poll() is None:
                    first.kill()


def newest() -> str:
    """What packaging/build.py has made last."""
    sys.path.insert(0, str(ROOT / "packaging"))
    import build

    return str(build.program())


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else newest())
