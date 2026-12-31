# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""A person in front of the window: what they press, what they wait for, and what they see."""

from __future__ import annotations

import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from playwright.sync_api import BrowserContext, Page

FILE = "text=Choose a file"
MOVES = 2.5  # seconds that a page may take to move to the words
# a script finds the state of the page and its functions by their names: `self.known` in page/scripts/main.js
WITH_NAMES = """() => { with (self.known ?? {}) with (known.state) with (known.clock) {
  const it = (SCRIPT);
  return typeof it === "function" ? it() : it;
} }"""


class Person:
    def __init__(self, browser: BrowserContext, folder: Path, pictures: str = ""):
        self.browser, self.folder, self.pictures = browser, folder, pictures
        self.page: Page = browser.new_page()
        self.faults: list[str] = []  # what the browser has complained of
        self.page.on("console", lambda said: said.type == "error" and self.faults.append(said.text))
        self.page.on("pageerror", lambda error: self.faults.append(str(error)))
        self.page.on("dialog", lambda one: one.dismiss() if "Nothing moved" in one.message else one.accept())

    def sees(self, what: str, on: Page | None = None) -> None:
        """One more thing is as it should be; with a picture of it, if they are wanted."""
        print("ok", what, flush=True)
        if self.pictures:
            Path(self.pictures).mkdir(exist_ok=True)
            (on or self.page).screenshot(path=str(Path(self.pictures) / f"{what.replace(' ', '-')}.png"))

    def ask(self, script: str) -> Any:
        """What the page itself knows."""
        return self.page.evaluate(WITH_NAMES.replace("SCRIPT", script))

    def wait(self, says: str) -> None:
        for _ in range(300):
            if self.ask(f"() => Boolean({says})"):
                return
            time.sleep(0.05)
        raise AssertionError(f"never came true: {says}; the page: {self.page.locator('body').inner_text()[:1500]}")

    def press(self, *keys: str) -> None:
        for key in keys:
            self.page.keyboard.press(key)

    def type(self, words: str) -> None:
        self.page.keyboard.type(words)
        self.press("Enter")

    def click(self, what: str) -> None:
        self.page.click(what)

    def give(self, file: Path, button: str = FILE) -> None:
        with self.page.expect_file_chooser() as chooser:
            self.page.locator(button).first.click()
        chooser.value.set_files(str(file))

    def draws_over(self, what: str, further: int) -> str:
        """Selects words with the mouse, from the beginning of `what` to so many points behind it; gives them."""
        box = self.page.locator(what).first.bounding_box()
        height = box["y"] + box["height"] / 2
        self.page.mouse.move(box["x"] + 1, height)
        self.page.mouse.down()
        self.page.mouse.move(box["x"] + box["width"] + further, height, steps=8)
        self.page.mouse.up()
        return self.selected

    @property
    def selected(self) -> str:
        return self.ask("getSelection().toString()")

    @property
    def copied(self) -> str:
        return self.ask("navigator.clipboard.readText()")

    def goes_to(self, n: int) -> None:
        """Clicks the phrase of the n-th check."""
        phrase = self.ask(f"checks[{n}].phrase")
        self.page.locator(f'i[data-phrase="{phrase}"]').first.click()

    def opens(self, press: Callable[[], None], seconds: float = MOVES) -> Page:
        """The tab that opens when they press, once it has moved to the words."""
        with self.browser.expect_page() as tab:
            press()
        time.sleep(seconds)
        return tab.value

    def text(self, where: str) -> str:
        return self.page.locator(where).first.inner_text()

    @property
    def panel(self) -> str:
        return self.text("#panel")

    @property
    def claim(self) -> str:
        return self.text(".claim")
