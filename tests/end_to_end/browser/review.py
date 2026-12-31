# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The review itself: phrase after phrase, the places of its sources, answers, and sources that the person gives."""

from __future__ import annotations

import time

from .manuscripts import book, saved_page
from .person import Person


def walks_through(person: Person) -> None:
    """ "Next" comes to each check once, also to a phrase that stands there twice."""
    walked: list[int] = []
    for _ in range(person.ask("checks.filter(able).length")):
        person.press("n")
        person.wait(f"at && view && checks.indexOf(at) !== {walked[-1] if walked else -1}")
        walked.append(person.ask("checks.indexOf(at)"))
        if len(walked) == 1:
            person.wait("view.where === 'PubMed Central'")
            assert "If PubMed Central opens at its top" in person.panel, person.panel
            person.sees("read at PubMed Central")
    assert walked == person.ask("checks.map((one, n) => able(one) ? n : -1).filter((n) => n >= 0)"), walked
    person.sees("walked through")


def looks_at_a_phrase(person: Person) -> None:
    person.goes_to(1)
    person.wait("view && view.places")
    assert "older adults too" in person.claim, person.claim
    place = person.text("li.on")
    assert "in older adults by a sixth" in place and "cites another work" in place  # it carries a reference
    assert person.page.locator("ol.places .hint").count() == 1
    person.sees("phrase")
    tab = person.opens(person.page.locator("li.on a").click)
    person.sees("jump web", tab)
    assert tab.evaluate("scrollY") > 1000  # far down the page, at the words
    tab.close()


def looks_for_words(person: Person) -> None:
    """More places, and then the whole text by words of one's own."""
    person.press("m")
    person.wait("view.places.length === 20")
    assert person.page.locator("li.on").get_attribute("data-place") == "10"  # the first of the further ones
    person.press("f")
    person.type("sixth stroke")
    person.wait("view.said === 'sixth stroke' && view.places.length === 1")
    assert person.page.locator("li.on mark").all_inner_texts() == ["stroke", "sixth"]
    person.sees("found in the whole text")
    person.click("text=Back to the closest places")
    person.wait("!view.said && view.places.length === 20")


def answers(person: Person) -> None:
    person.press("1")
    person.wait("Object.values(now.answers).length === 1")
    person.press("u")
    person.wait("Object.values(now.answers).length === 0")
    assert "older adults too" in person.claim, person.claim
    person.press("2")
    person.wait("Object.values(now.answers).join() === 'does not confirm'")
    person.press("l")
    person.wait("now.later.length === 1")
    person.sees("answered undone put off")


def gives_files(person: Person, shows_pdf: bool) -> None:
    """A source behind a paywall: first as a page that the person has saved, then as a PDF."""
    person.goes_to(2)
    person.wait("view && view.outcome === 'closed'")
    person.give(saved_page(person.folder), 'button:has-text("Give the file")')
    person.wait("view && view.given && view.places")
    tab = person.opens(lambda: person.press("Enter"), 1.5)
    assert (tab.title(), tab.evaluate("scrollY") > 500) == ("Saved", True), (tab.title(), tab.url)
    person.sees("a saved page", tab)
    tab.close()
    person.give(book(person.folder), 'button:has-text("Give the source as a file")')
    person.wait("view && view.places && view.places[0].opens.includes('.pdf') && view.given")
    assert "page=2&:~:text=" in person.page.locator("li.on a").get_attribute("href")
    person.sees("file given")
    if shows_pdf:
        tab = person.opens(lambda: person.press("Enter"))
        person.sees("jump pdf", tab)
        tab.close()


def names_a_source(person: Person, address: str) -> None:
    """Of a phrase that cites nothing."""
    place = person.ask(
        "async () => { for (let i = 0; ; i++) { const p = await ask(mine(`/phrase?phrase=${i}`)); "
        "if (p.text.startsWith('People who walk')) return p.at[0]; } }"
    )
    frame = person.page.locator(".page").first.bounding_box()
    across, down = (place[1] + place[3]) / 2, (place[2] + place[4]) / 2
    person.page.mouse.click(frame["x"] + frame["width"] * across, frame["y"] + frame["height"] * down)
    person.wait("at && at.bare && view")
    person.press("/")
    person.type(address)
    person.wait("view && view.places && view.entry.endsWith('/news')")
    assert "People who walk every day" in person.text("li.on")
    person.sees("named by hand")


def ties_a_citation(person: Person) -> None:
    """To an entry that SaysWhere has not found for it, a work that was withdrawn."""
    person.click("text=1 not resolved")
    person.wait("at && !at.source")
    person.page.fill("#other", "withdrawn")
    person.page.locator(".fits button").first.click()
    person.wait("view && (view.wrong || []).join().startsWith('Retraction')")
    assert person.ask("paper.citations.join()") == "24,0"
    person.sees("tied by hand")
    person.click("text=References")
    assert "Retraction, 2019-07-26" in person.panel
    person.sees("references")


def measures(person: Person) -> None:
    """Twenty checks, ten of them without SaysWhere, and nothing leads away from them."""
    person.click("text=Measure")
    person.wait("walk === 'measure' && view")
    count = person.ask("now.measure.checks.length")
    assert count == 20, count
    header = person.page.locator("header")
    assert "put off: 1" in header.inner_text() and not header.locator("button", has_text="put off").count()
    person.click("text=References")
    person.page.locator("#panel .list button").last.click()
    assert person.ask("at.id === now.measure.next && walk === 'measure'")
    person.ask("() => { side = 'check'; draw(); }")
    for n in range(count):
        _measured(person, n)
    person.wait("now.measure.times")
    said = person.ask("JSON.stringify(now.measure)")
    assert person.ask("now.measure.times") > 1.5, said
    assert max(person.ask("[now.measure.shown.seconds, now.measure.alone.seconds]")) < 2, said
    person.sees("measured")


def _measured(person: Person, n: int) -> None:
    person.wait(f"now.measure.done === {n} && view && view.id === now.measure.next")
    if n == 1:  # six minutes at the coffee machine, and it says so
        person.ask("() => { moved -= 400000; shownAt -= 400000; }")
    alone = person.ask("Boolean(view.alone)")
    assert (person.page.locator("ol.places").count() == 0) == alone
    time.sleep(0.6 if alone else 0.1)
    person.press("1")


def looks_once_more(person: Person) -> None:
    person.click("text=Look at some of them once more")
    for n in range(4):
        person.wait(f"now.measure.looked === {n} && view && view.id === now.measure.next && view.places")
        assert person.page.locator("button.said").count() == 0 and "A second look" in person.text(".banner")
        person.press("2" if n == 3 else "1")
    person.wait("!now.measure.next")
    assert person.ask("now.measure.shown.same + now.measure.alone.same") == 3
    person.sees("second look")


def reads_the_report(person: Person) -> None:
    tab = person.opens(lambda: person.click("text=Report"), 0)
    report = tab.locator("body").inner_text()
    confirmed, denied = person.ask(
        "[CONFIRMS, DENIES].map((said) => checks.filter((one) => now.answers[one.id] === said).length)"
    )
    assert confirmed > 15 and denied > 1, (confirmed, denied)
    assert f"{confirmed} confirmed, {denied} not confirmed" in report, report[:600]
    assert "Retraction, 2019-07-26" in report, report[:600]
    person.sees("report", tab)
    tab.close()
    assert person.ask("document.querySelector('header img').naturalWidth") > 100, "no logo"
