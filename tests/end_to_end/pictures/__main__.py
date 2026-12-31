# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The two pictures of the README, taken anew of a made-up manuscript, after the window or the report has changed:

    python -m tests.end_to_end.pictures

It needs pdflatex, playwright, pillow, Chrome and a screen (xvfb-run will do)."""

from __future__ import annotations

import os
import subprocess
import tempfile
import threading
import time
from pathlib import Path

from PIL import Image
from playwright.sync_api import BrowserContext, sync_playwright

from sayswhere.review.home import Home
from sayswhere.window.server import make_server
from tests.end_to_end.browser.person import Person
from tests.support import ROOT
from tests.support.sites import near_web
from tests.support.stand_ins import Services

from .papers import FULL, KNOWN

SCREEN, SHARP = {"width": 1400, "height": 780}, 1.5
REPORT = {"width": 990, "height": 815}
SHOWN = {"x": 0, "y": 0, "width": 975, "height": 815}  # of the report, without the bar at its side
COLOURS = 128


def typeset(folder: Path) -> Path:
    """The manuscript as LaTeX sets it."""
    source = Path(__file__).with_name("manuscript.tex")
    for _ in range(2):
        command = ["pdflatex", "-interaction=nonstopmode", "-halt-on-error", f"-output-directory={folder}", str(source)]
        subprocess.run(command, check=True, capture_output=True)
    return folder / "manuscript.pdf"


def reviews(person: Person, address: str, manuscript: Path) -> None:
    """Three answers, and back to the first phrase."""
    person.page.goto(address)
    person.page.fill("#email", "reviewer@example.org")
    person.click("text=Save")
    person.give(manuscript)
    person.wait("now && now.read === now.of && document.querySelector('.page img')")
    person.press("n")
    for n, answer in enumerate("121", 1):
        person.wait("view && view.places")
        person.press(answer)
        person.wait(f"Object.values(now.answers).length === {n}")
    person.goes_to(0)
    person.wait("at === checks[0] && view && view.places")
    person.ask("document.querySelector('#say').hidden = true, document.querySelector('#paper').scrollTop = 60")
    time.sleep(1)


def keep(picture: bytes, name: str) -> None:
    """In few colours, so that the page loads fast."""
    file = ROOT / "docs" / name
    file.write_bytes(picture)
    Image.open(file).convert("RGB").quantize(COLOURS).save(file, optimize=True)
    print("ok", name, file.stat().st_size // 1024, "KB")


def take(browser: BrowserContext, address: str, folder: Path) -> None:
    person = Person(browser, folder)
    reviews(person, address, typeset(folder))
    keep(person.page.screenshot(), "check.png")
    report = person.opens(lambda: person.click("text=Report"), 0)
    report.set_viewport_size(REPORT)
    time.sleep(0.5)
    keep(report.screenshot(clip=SHOWN), "report.png")


def main() -> None:
    folder = Path(tempfile.mkdtemp(prefix="sayswhere-pictures-"))
    os.environ["SAYSWHERE_HOME"] = str(folder)
    server = make_server(Home(Services(more=KNOWN, full=FULL).works(), near_web(interval=0.0)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    with sync_playwright() as play:
        chrome = play.chromium.launch(channel="chrome", headless=False, args=["--no-sandbox"])
        take(
            chrome.new_context(viewport=SCREEN, device_scale_factor=SHARP),
            f"http://127.0.0.1:{server.server_address[1]}/?key={server.ticket()}",
            folder,
        )
        chrome.close()


if __name__ == "__main__":
    main()
