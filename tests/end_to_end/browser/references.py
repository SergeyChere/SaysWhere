# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Other manuscripts: one whose sources are not looked up unasked, one with a slip, one with made-up references."""

from __future__ import annotations

import time

from sayswhere import home
from tests.support.manuscripts import IN_ARABIC, IN_RUSSIAN, on_ponds
from tests.support.stand_ins import Services

from .manuscripts import MADE_UP, NOTES, text
from .person import Person

SLIP = """Barley grows in acid soils [1].

References

1. Virtanen O. Soil acidity and the growth of barley in northern Finland. Agronomy 1989;7:30-1.
"""
FOUR = "Daily aspirin lowers the risk of stroke [1]. Boats of paper cross a lake [2]. Birds sleep [3]. Fish do not [4]."


def opens_another(person: Person, name: str, said: str, until: str) -> None:
    person.click("[title='All manuscripts']")
    person.give(text(person.folder, name, said))
    person.wait(f"now && now.read === now.of && {until}")
    person.press("n")


def asks_before_it_sends(person: Person, services: Services) -> None:
    """A manuscript without a list: what may be a source goes out only when the person says so."""
    before = len(services.hits)
    opens_another(person, "notes.txt", NOTES, "document.querySelector('.banner.alarm')")
    person.wait("view && view.outcome === 'unasked'")
    assert person.text(".query") == "A made-up title of a paper that nobody has seen"
    person.sees("not looked up unasked")
    person.click("text=all 3 such sources")
    assert person.page.locator(".query").count() == 3 and len(services.hits) == before, services.paths()[before:]
    person.sees("the words that would go out")
    person.click("text=Look up all 3")
    person.wait("!waiting().length")

    def asked() -> int:
        return sum(path.startswith("/crossref/works?") and "filter=" not in path for path in services.paths()[before:])

    for _ in range(200):  # one after another
        time.sleep(0.05 * (asked() < 3))
    assert asked() == 3, services.paths()[before:]


def takes_the_work(person: Person) -> None:
    """Of an entry with a slip in its year."""
    opens_another(person, "slip.txt", SLIP, "checks.length === 1")
    person.wait("view && (view.near || []).length")
    person.sees("a slip in the year")
    person.click("text=References")
    assert person.panel.count("Virtanen, 1999; the reference gives another year") == 1, person.panel
    person.click("text=Back to the phrase")
    person.click("text=Take it as the source")
    person.wait("view && view.title && !(view.near || []).length && !view.wrong.length && view.outcome !== 'not-found'")
    said = "The work: \u201cSoil acidity and the growth of barley in northern Finland\u201d"
    assert said in person.panel, person.panel
    person.sees("the work taken")


def is_told_of_made_up_ones(person: Person) -> None:
    opens_another(person, "made-up.txt", f"{FOUR}\n\nReferences\n\n{MADE_UP}", "checks.length === 4")
    person.wait("view && view.wrong && view.wrong.length === 1")
    assert "The reference names others: Zhou W, Berg H" in person.panel, person.panel
    person.sees("other authors")
    person.click("text=References")
    for words in (
        "The reference names others: Zhou W, Berg H",
        "No work with this title was found at Crossref, arXiv, Europe PMC or Open Library",
        "right references",
        "A little otherwise than the work itself: 1",
        "its title has \u201clake\u201d, not \u201criver\u201d",
    ):
        assert words in person.panel, person.panel
    person.sees("made up references")


def sees_how_far_it_can_be_checked(person: Person) -> None:
    """And walks through the phrases that rest on nothing sure."""
    person.click("header button:has-text('sources:')")
    for words in ("4 phrases cite something", "the whole text of a source: 1", "a reference with something wrong: 2"):
        assert words in person.panel, person.panel
    person.sees("how far it can be checked")
    person.click("p.bad button")
    for phrase in person.ask("now.reach.wrong"):
        person.wait(f"at && view && at.phrase === {phrase}")
        person.press("n")
    person.wait("walk === 'new'")


def is_told_what_is_not_cited(person: Person, services: Services) -> None:
    opens_another(person, "ponds.txt", on_ponds(services.known), "checks.length === 6")
    person.click("text=References")
    person.wait("document.querySelector('ol.missing')")
    said = person.text("ol.missing")
    assert "Glass boats on a frozen pond" in said and "cited by 4 of its sources: [1], [2], [3], [4]" in said, said
    person.page.locator("ol.missing").scroll_into_view_if_needed()
    person.sees("what is not cited")


def reads_a_source_in_another_language(person: Person) -> None:
    """The browser translates the phrase, and the places are looked for by that."""
    opens_another(person, "russian.txt", IN_RUSSIAN, "checks.length === 1")
    person.wait("view && view.turned && document.querySelector('ol.places li')")
    assert "The source is in English. The places are those closest to the phrase as your browser" in person.panel
    assert "Daily aspirin lowered the risk of stroke by a fifth" in person.text("li.on"), person.panel
    person.sees("a source in another language")


def reads_from_right_to_left(person: Person) -> None:
    """The first letter of a text in Arabic stands at the right edge, and its full stop at the left."""
    opens_another(person, "arabic.txt", IN_ARABIC, "checks.length === 1")
    gap = person.ask("""() => {
      const [line, words] = [document.querySelector(".text p"), document.createRange()];
      words.selectNodeContents(line);
      return line.getBoundingClientRect().right - words.getBoundingClientRect().right;
    }""")
    assert gap < 2, gap
    person.sees("a text from right to left")


def asks_nobody_without_an_e_mail(person: Person, services: Services) -> None:
    person.click("text=Requests are signed")
    person.page.fill("#email", "")
    person.click("form .main")
    person.wait(
        "[...document.querySelectorAll('summary')].some((one) => one.innerText.startsWith('Without an e-mail'))"
    )
    before = len(services.hits)
    person.give(text(person.folder, "quiet.txt", SLIP.replace("Barley", "Rye")))
    person.wait("now && !now.asks && document.querySelector('header').innerText.includes('not looked up 1')")
    person.press("n")
    person.wait("document.querySelector('#panel').innerText.includes('Without an e-mail nobody is asked')")
    person.sees("without an e-mail")
    assert len(services.hits) == before, services.paths()[before:]


def removes_a_manuscript(person: Person) -> None:
    """It is gone from the list, and so is all that was kept of it."""
    assert person.page.title() == "SaysWhere", person.page.title()  # what a browser keeps in its history
    person.click("[title='All manuscripts']")
    person.wait("document.querySelector('.papers')")
    names, kept = person.page.locator(".papers .link"), home.folder() / "documents"
    before, name = [*map(str, kept.iterdir())], names.first.inner_text()
    assert person.page.locator("text=Tell of it").get_attribute("href").endswith("/sayswhere/issues/new/choose")
    person.sees("the manuscripts")
    person.click("text=Remove")
    person.wait(f"document.querySelectorAll('.papers .link').length === {len(before) - 1}")
    assert name not in names.all_inner_texts() and len([*kept.iterdir()]) == len(before) - 1, name
    assert name not in (home.folder() / "answers.jsonl").read_text(encoding="utf-8")
    person.sees("a manuscript removed")
