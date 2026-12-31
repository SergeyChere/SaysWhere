# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The program that packaging/build.py has made, tried as a person uses it, on the system that it is for:

    python tests/built.py [PROGRAM]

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

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "packaging")]

from tests.made import column, make_pdf  # noqa: E402


def main(program: str) -> None:
    with tempfile.TemporaryDirectory(prefix="sayswhere-built-", ignore_cleanup_errors=True) as folder:
        kept = {**os.environ, "SAYSWHERE_HOME": folder}
        began, note = time.monotonic(), Path(folder) / "window.json"
        with subprocess.Popen([program, "--no-browser"], env=kept) as first:
            try:
                while not note.is_file():
                    assert first.poll() is None and time.monotonic() < began + 90, f"it did not start: {first.poll()}"
                    time.sleep(0.1)
                print(f"ok started in {time.monotonic() - began:.1f} s", flush=True)
                window = json.loads(note.read_text(encoding="utf-8"))
                base, cookie = (
                    f"http://127.0.0.1:{window['port']}",
                    {"Cookie": f"sayswhere-{window['port']}={window['key']}"},
                )

                def ask(path: str, body: bytes | None = None, kind: str = "application/json") -> bytes:
                    request = urllib.request.Request(
                        base + path,
                        body,
                        {**cookie, **({"Content-Type": kind, "X-Name": "made.pdf"} if body is not None else {})},
                    )
                    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(
                        request, timeout=30
                    ) as answer:
                        return answer.read()

                assert b"Where's the quote?" in ask("/") and ask("/logo.png")[:4] == b"\x89PNG", (
                    "no page, or no logo in it"
                )
                print("ok window, version", json.loads(ask("/api/state"))["version"], flush=True)
                pdf = make_pdf(
                    [
                        column(
                            [
                                "Daily aspirin lowers the risk of stroke [1].",
                                "",
                                "References",
                                "",
                                "1. Peto R. Aspirin and stroke: a trial. J Neurol 2018;5:1-9.",
                            ],
                            60,
                            700,
                        )
                    ]
                )
                paper = json.loads(ask("/api/documents", pdf, "application/octet-stream"))["id"]
                shown = json.loads(ask(f"/api/documents/{paper}"))
                assert shown["citations"] == [1, 0] and len(shown["pages"]) == 1, shown
                assert ask(f"/api/documents/{paper}/pages/0?width=800")[:4] == b"\x89PNG", "no picture of the page"
                print("ok a PDF is read and drawn", flush=True)
                again = subprocess.run([program, "--no-browser"], env=kept, timeout=90, check=False)
                assert again.returncode == 0 and first.poll() is None, "a second start did not find the first"
                print("ok started twice", flush=True)
                ask("/api/quit", b"{}")
                assert first.wait(timeout=30) == 0 and not note.exists(), "it did not end"
                print("ok quit", flush=True)
            finally:
                if first.poll() is None:
                    first.kill()


if __name__ == "__main__":
    if len(sys.argv) > 1:
        main(sys.argv[1])
    else:
        import build

        main(str(build.program()))
