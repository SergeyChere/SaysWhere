# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 SergeyChere
"""The window speaks another language: every text of its own, and no word of a manuscript, a source or a reference."""

from __future__ import annotations

import json
import re

from sayswhere.window.handler import PAGE

from .person import Person

SLOT = re.compile(r"\{\d+\}")
LONG = 9  # letters of a piece that is looked for inside of other texts as well
OWN = """() => {
  const said = [], texts = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  const isOfOthers = (e) => e.closest("[translate=no]:not(html)");
  while (texts.nextNode()) if (!isOfOthers(texts.currentNode.parentElement)) said.push(texts.currentNode.data);
  for (const e of document.querySelectorAll("[title], [placeholder]")) if (!isOfOthers(e)) said.push(e.title, e.placeholder);
  return said.filter(Boolean);
}"""


def _english_left(person: Person, language: str) -> set[str]:
    known = json.loads((PAGE / "languages" / f"{language}.json").read_text(encoding="utf-8"))
    whole = {english.strip() for english, other in known.items() if english != other}
    pieces = {piece.strip() for english in whole for piece in SLOT.split(english)}
    long = [piece for piece in pieces if len(piece) > LONG and " " in piece]
    said = person.page.evaluate(OWN)
    return {text for text in said if text.strip() in whole or any(piece in text for piece in long)}


def _speaks(person: Person, language: str, shelf: str) -> None:
    """`shelf`: the heading above the manuscripts."""
    person.page.select_option(".rest select", language)
    person.wait(f"document.querySelector('.papers h3').textContent === '{shelf}'")


def speaks_another(person: Person) -> None:
    """In every manuscript that is there: the list of references, what can be checked, and the first few phrases."""
    person.click("[title='All manuscripts']")
    person.wait("document.querySelector('.papers')")
    _speaks(person, "ru", "Рукописи на этом компьютере")
    assert not (left := _english_left(person, "ru")), left
    person.sees("in Russian")
    for n in range(person.page.locator(".papers .link").count()):
        person.page.locator(".papers .link").nth(n).click()
        person.wait("state.now && document.querySelector('#panel')")
        _looks_around(person, n)
        person.click("header b button")
        person.wait("document.querySelector('.papers')")
    _speaks(person, "en", "Manuscripts on this computer")
    person.page.locator(".papers .link").first.click()
    person.wait("document.querySelector('#panel')")


def _looks_around(person: Person, n: int) -> None:
    for side in ("sources", "reach", "words", "check"):
        person.ask(f"(Object.assign(state, {{side: '{side}'}}), draw())")
        assert not (left := _english_left(person, "ru")), (side, left)
        if side == "sources":
            person.sees(f"in Russian the references {n}")
    for step in range(6):
        person.press("n")
        person.page.wait_for_timeout(150)
        assert not (left := _english_left(person, "ru")), left
        if step == 0:
            person.sees(f"in Russian a phrase {n}")
