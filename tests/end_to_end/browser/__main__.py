# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 SergeyChere
"""The reviewer's way through a made-up manuscript in a real browser, the works it cites being stand-ins:

    python -m tests.end_to_end.browser [--firefox] [FOLDER FOR PICTURES]

It needs playwright, and Chrome or the Firefox that `python -m playwright install firefox` gives, and a screen (xvfb-run
will do)."""

from __future__ import annotations

import os
import sys
import tempfile
import threading
from pathlib import Path

from playwright.sync_api import BrowserContext, Playwright, sync_playwright

from sayswhere.review.home import Home
from sayswhere.window.server import Server, make_server
from tests.support.sites import near_web
from tests.support.stand_ins import Services

from . import languages, references, review, start
from .manuscripts import pages
from .person import Person

SCREEN = {"width": 1366, "height": 768}
# that of Chrome, made up: it has no Dutch, and knows one sentence of Russian
TRANSLATOR = """self.made = []; self.Translator = {
  availability: async (one) => one.targetLanguage === "nl" ? "unavailable" : "downloadable",
  create: async (one) => {
    const pair = `${one.sourceLanguage}-${one.targetLanguage}`;
    self.made.push(pair);
    const known = (text) => text.startsWith("Аспирин снижает") && pair === "ru-en";
    const said = (text) => known(text) ? "Aspirin lowers the risk of stroke by a sixth" : `[${pair}] ${text}`;
    return {translate: async (text) => said(text)};
  }}"""


def launched(play: Playwright, folder: Path, firefox: bool) -> BrowserContext:
    if firefox:
        return play.firefox.launch_persistent_context(str(folder / "firefox"), headless=False, viewport=SCREEN)
    chrome = play.chromium.launch_persistent_context(
        str(folder / "chrome"), channel="chrome", headless=False, args=["--no-sandbox"], viewport=SCREEN
    )
    chrome.grant_permissions(["clipboard-read", "clipboard-write"])
    return chrome


def walk(person: Person, server: Server, services: Services, news: str, firefox: bool) -> None:
    base = f"http://127.0.0.1:{server.server_address[1]}/"
    start.locked(person, server, base)
    start.open_to_its_own_person(person, server)
    start.keeps_the_key(person)
    start.reads_a_manuscript(person, server)
    review.walks_through(person)
    review.looks_at_a_phrase(person)
    review.copies(person)
    review.translates(person)
    review.translates_by_a_key(person)
    review.opens_the_place(person)
    review.looks_for_words(person)
    review.answers(person)
    review.gives_files(person, shows_pdf=not firefox)
    review.names_a_source(person, news)
    review.ties_a_citation(person)
    review.is_asked_to_measure(person, base)
    review.measures(person)
    review.looks_once_more(person)
    review.reads_the_report(person)
    references.asks_before_it_sends(person, services)
    references.takes_the_work(person)
    references.is_told_of_made_up_ones(person)
    references.sees_how_far_it_can_be_checked(person)
    references.is_told_what_is_not_cited(person, services)
    references.reads_a_source_in_another_language(person)
    references.reads_from_right_to_left(person)
    languages.speaks_another(person)
    references.removes_a_manuscript(person)
    references.asks_nobody_without_an_e_mail(person, services)


def main(pictures: str = "", firefox: bool = False) -> None:
    folder = Path(tempfile.mkdtemp(prefix="sayswhere-browser-"))
    os.environ["SAYSWHERE_HOME"] = str(folder)
    site = pages()
    services = Services(site.base + "/open")
    server = make_server(Home(services.works(), near_web(interval=0.2)))
    running = threading.Thread(target=server.serve_forever, daemon=True)
    running.start()
    with sync_playwright() as play:
        browser = launched(play, folder, firefox)
        browser.add_init_script(TRANSLATOR)
        person = Person(browser, folder, pictures)
        walk(person, server, services, site.base + "/news", firefox)
        person.click("text=Quit")
        person.wait("document.body.innerText.includes('SaysWhere is closed')")
        running.join(5)
        assert not running.is_alive(), "Quit did not stop it"
        person.sees("closed")
        assert not person.faults, person.faults
        browser.close()


if __name__ == "__main__":
    said = [one for one in sys.argv[1:] if one != "--firefox"]
    main(said[0] if said else "", firefox="--firefox" in sys.argv)
