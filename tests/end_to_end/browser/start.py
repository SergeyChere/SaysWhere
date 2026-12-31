# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The window opens: to nobody but its own person, who gives an e-mail and a key, and then a manuscript."""

from __future__ import annotations

import time
from unittest import mock

from sayswhere import home
from sayswhere.window import guard
from sayswhere.window.server import Server

from .manuscripts import first_manuscript
from .person import Person

LOCKED = "document.body.innerText.includes('This window is locked')"
WAITS = 15000  # milliseconds


def locked(person: Person, server: Server, base: str) -> None:
    """The system does not say whose browser it is; the key comes to it by the address that SaysWhere opens, and then
    the locked page opens as well."""
    with mock.patch.object(guard, "own", return_value=False):
        person.page.goto(base)
        person.wait(LOCKED)
        person.sees("locked")
        other = person.browser.new_page()
        with person.page.expect_event("load", timeout=WAITS):
            other.goto(f"{base}?key={server.ticket()}")
        assert other.url == base, other.url
        other.close()
        person.wait("document.querySelector('#email')")
        person.sees("unlocked by another tab")
        server.key = "of a later start"
        person.page.reload()
        person.wait(LOCKED)


def open_to_its_own_person(person: Person, server: Server) -> None:
    with mock.patch.object(guard, "own", return_value=True):
        person.page.reload()
        person.wait("document.querySelector('#email')")
        person.sees("open to its own person")
        server.key = "of a still later one"
        person.ask("ask('here', {})")  # the page goes on, and its next request brings the new key
        assert person.page.locator("#email").count() == 1
        _one_refusal(person)
    person.faults.clear()  # the browser reports the refusals


def _one_refusal(person: Person) -> None:
    """It does not mean that SaysWhere has stopped."""
    refused: list[str] = []

    def answer(route) -> None:
        if refused:
            route.continue_()
        else:
            refused.append(route.request.url)
            route.abort()

    person.page.route("**/api/state", answer)
    assert person.ask("ask('state').then(() => 'answered', (wrong) => wrong.message)") == "answered" and refused
    person.page.unroute("**/api/state")


def keeps_the_key(person: Person) -> None:
    """It is seen that a key is kept, and which; another is typed in the place of what is shown."""
    person.page.fill("#email", "tests@example.org")
    person.page.fill("#key", "a-made-up-key-9Zk4")
    person.click("text=Save")
    person.wait("document.querySelector('#key').value === '\u2022'.repeat(8) + '9Zk4'")
    person.click("summary")
    person.click("#key")
    person.sees("the key is kept")
    person.type("another-key-1234")
    person.wait("document.querySelector('#key').value.endsWith('\u20221234')")
    assert home.settings() == {"email": "tests@example.org", "openalex_key": "another-key-1234"}, home.settings()


def reads_a_manuscript(person: Person, server: Server) -> None:
    person.give(first_manuscript(person.folder))
    person.wait("now && now.read === now.of && now.of === 4 && document.querySelector('.page img')")
    time.sleep(0.5)
    person.sees("manuscript")
    header = person.text("header")
    assert "sources: full text 2, no text 2" in header, header
    assert person.ask("paper.citations.join()") == "23,1", person.ask("paper.citations.join()")
    with person.page.expect_event("load", timeout=WAITS):
        server.start = "a later one"  # started anew beside the open page, which asks every four seconds
    person.wait("now && now.read === now.of && document.querySelector('.page img')")
    person.faults.clear()
    person.sees("loaded anew")
