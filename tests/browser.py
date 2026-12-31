# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The reviewer's way through a made-up manuscript in a real Chrome, the works it cites being stand-ins:

    python3 tests/browser.py [FOLDER FOR PICTURES]

Open a PDF, click a phrase, jump to a place of a web page and of a PDF and see that the words are there, answer, undo, put
off, name a source by hand, give one as a file, measure, read the report, quit. It needs playwright and Chrome, and a screen
(xvfb-run will do); it is no part of the unit tests."""

from __future__ import annotations

import os
import sys
import tempfile
import threading
import time
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ["SAYSWHERE_HOME"] = tempfile.mkdtemp(prefix="sayswhere-browser-")

from playwright.sync_api import sync_playwright  # noqa: E402

from tests.made import column, make_pdf  # noqa: E402
from tests.sites import FILLER, HTML, Services, Site, html, near_web  # noqa: E402
from sayswhere import home, window  # noqa: E402
from sayswhere.review import Home  # noqa: E402
from sayswhere.window import make_server  # noqa: E402

BODY = ["Aspirin after a stroke: a made-up manuscript", "", "Many adults take aspirin every day. Daily aspirin lowers the risk of stroke [1]. It lowers", "the risk in older adults too [2]. Walking helps many people to recover [3].",
        "", "It was withdrawn later [4]. Nothing is known of this one [9]. People who walk live longer.", "", *[line for n in range(8) for line in (f"The nurses called every family twice a year in town {n} [1]. The trial ran in Lyon", f"and Turin in year {n} [1].", "")],
        "It was a mild winter [1]. The river is wide there. It was a mild winter [1]. The bridge is old [2]."]
LIST = ["References", "", "1. Peto R. Aspirin and stroke: a trial. J Neurol 2018;5:1-9. doi:10.1000/good", "2. Lee C. A study with a copy in a repository. J Neurol 2017;8:1-9. doi:10.1000/elsewhere",
        "3. Poe B. A study behind a paywall. J Neurol 2018;7:33. doi:10.1000/closed", "4. Roe A. A study that was withdrawn. J Neurol 2015;5:1-9. doi:10.1000/retracted"]
POE = [["A study behind a paywall", "", "We asked how people recover after a stroke."], ["In this group, walking for half an hour every day helped many", "people to recover their speech and their balance."], ["We thank everybody."]]
NOTES = ("Supplement to the preprint \u201cA made-up title of a paper that nobody has seen\u201d\n\nThe patients were asked twice.\u00b9 The answer was known "
         "(interview with J. Smith, Kyiv, 12 May 2019).\n\nNotes\n1. Interview with A. Brown, 3 June 2023, Lviv.\n")
MADE_UP = "\n".join(("1. Peto R, Zhou W, Berg H. Aspirin and stroke: a trial. J Neurol 2018;5:1-9. doi:10.1000/good", "2. Lindqvist M, Brandt Y, Fernsby O, Quist P, Ostrom R. Paper boats that cross a river by themselves. arXiv:2201.00077, 2022.",
                     "3. Berg A, Zhou W. Counting the sleeping birds of a city with a microphone. arXiv:1912.00055, 2019.", "4. Ghost D, Phantom E. The dreams of fish in the second half of a night. J Ponds 2021;3:4-9.")) + "\n"
TRANSLATOR = """self.made = []; self.Translator = {
  availability: async (one) => one.targetLanguage === "nl" ? "unavailable" : "downloadable",
  create: async (one) => { const pair = `${one.sourceLanguage}-${one.targetLanguage}`; self.made.push(pair); return {translate: async (text) => `[${pair}] ${text}`}; }}"""  # that of Chrome, made up
TOWNS = "".join(f"<p>In town number {n} the nurses of the trial wrote down what every family ate and how far it walked.</p>" for n in range(120))


def main(pictures: str) -> None:
    folder = Path(os.environ["SAYSWHERE_HOME"])
    (folder / "manuscript.pdf").write_bytes(make_pdf([column(BODY, 60, 740, 11, 15), column(LIST, 60, 740, 10, 14)]))
    (folder / "poe.pdf").write_bytes(make_pdf([[*column(lines, 72, 700, 11, 14), (300, 30, 10, str(33 + n))] for n, lines in enumerate(POE)]))
    site = Site({"/robots.txt": (200, {}, b"User-agent: *\nAllow: /\n"),
                 "/open": (200, HTML, html("A copy", body=TOWNS + "<p>In the copy, aspirin lowered the risk of stroke in older adults by a sixth.<sup><a href='#r'>4</a></sup></p>" + "".join(f"<p>The risk of frost in town number {n} is low.</p>" for n in range(30)) + TOWNS)),
                 "/news": (200, HTML, html("News", body="<p>People who walk every day live longer, a town says.</p>" + FILLER))})
    services = Services(site.base + "/open")
    server = make_server(Home(services.works(), near_web(interval=0.2)))
    running = threading.Thread(target=server.serve_forever, daemon=True)
    running.start()
    with sync_playwright() as play:
        chrome = play.chromium.launch_persistent_context(str(folder / "profile"), channel="chrome", headless=False, args=["--no-sandbox"], viewport={"width": 1366, "height": 768})
        chrome.grant_permissions(["clipboard-read", "clipboard-write"])
        chrome.add_init_script(TRANSLATOR)
        page, faults = chrome.new_page(), []
        page.on("console", lambda m: m.type == "error" and faults.append(m.text))
        page.on("pageerror", lambda e: faults.append(str(e)))
        page.on("dialog", lambda d: d.dismiss() if "Nothing moved" in d.message else d.accept())

        def seen(what: str, on=page) -> None:
            print("ok", what, flush=True)
            if pictures:
                Path(pictures).mkdir(exist_ok=True)
                on.screenshot(path=str(Path(pictures) / f"{what.replace(' ', '-')}.png"))

        def until(says: str) -> None:
            for _ in range(300):
                if page.evaluate(f"() => Boolean({says})"):
                    return
                time.sleep(0.05)
            raise AssertionError(f"never came true: {says}; the panel: {page.locator('body').inner_text()[:1500]}")

        def opened(press) -> str:
            """The page that a place opens, once it has moved to the words: where it stands."""
            with chrome.expect_page() as other:
                press()
            time.sleep(2.5)
            tab = other.value
            seen("jump " + ("pdf" if ".pdf" in tab.url else "web"), tab)
            at = tab.evaluate("scrollY") if ".pdf" not in tab.url else -1
            tab.close()
            return at

        claim = lambda: page.locator(".claim").inner_text()  # noqa: E731
        base = f"http://127.0.0.1:{server.server_address[1]}/"
        with mock.patch.object(window, "own", return_value=False):  # the system does not say whose browser it is
            page.goto(base)
            until("document.body.innerText.includes('This window is locked')")
            seen("locked")
            other = chrome.new_page()
            with page.expect_event("load", timeout=15000):  # the key comes to this browser, and the locked page opens as well
                other.goto(f"{base}?key={server.ticket()}")
            assert other.url == base, other.url
            other.close()
            until("document.querySelector('#email')")
            seen("unlocked by another tab")
            server.key = "of a later start"
            page.reload()
            until("document.body.innerText.includes('This window is locked')")
        with mock.patch.object(window, "own", return_value=True):
            page.reload()
            until("document.querySelector('#email')")
            seen("open to its own person")
            server.key = "of a still later one"
            page.evaluate("ask('here', {})")  # the page goes on, and its next request brings the new key
            assert page.locator("#email").count() == 1
            refused = []
            page.route("**/api/state", lambda route: route.continue_() if refused else (refused.append(route.request.url), route.abort()))
            assert page.evaluate("ask('state').then(() => 'answered', (wrong) => wrong.message)") == "answered" and refused  # one refusal does not mean that it has stopped
            page.unroute("**/api/state")
        faults.clear()  # the browser reports the refusals
        page.fill("#email", "tests@example.org")
        page.fill("#key", "a-made-up-key-9Zk4")
        page.click("text=Save")
        until("document.querySelector('#key').value === '\u2022'.repeat(8) + '9Zk4'")  # it is seen that a key is kept, and which
        page.click("summary")
        page.click("#key")
        seen("the key is kept")
        page.keyboard.type("another-key-1234")  # in the place of what was shown
        page.keyboard.press("Enter")
        until("document.querySelector('#key').value.endsWith('\u20221234')")
        assert home.settings() == {"email": "tests@example.org", "openalex_key": "another-key-1234"}, home.settings()
        with page.expect_file_chooser() as chooser:
            page.click("text=Choose a file")
        chooser.value.set_files(str(folder / "manuscript.pdf"))
        until("now && now.read === now.of && now.of === 4 && document.querySelector('.page img')")
        time.sleep(0.5)
        seen("manuscript")
        assert "sources: full text 2, no text 2" in page.locator("header").inner_text(), page.locator("header").inner_text()
        assert page.evaluate("paper.citations.join()") == "23,1", page.evaluate("paper.citations.join()")
        with page.expect_event("load", timeout=15000):
            server.start = "a later one"  # SaysWhere was started anew beside the open page, which asks every four seconds
        until("now && now.read === now.of && document.querySelector('.page img')")  # the manuscript is open again
        faults.clear()
        seen("loaded anew")
        walked = []
        for _ in range(page.evaluate("checks.filter(able).length")):  # "Next" comes to each of them once, also to a phrase that stands there twice
            page.keyboard.press("n")
            until(f"at && view && checks.indexOf(at) !== {walked[-1] if walked else -1}")
            walked.append(page.evaluate("checks.indexOf(at)"))
            if len(walked) == 1:
                until("view.where === 'PubMed Central'")
                assert "If PubMed Central opens at its top" in page.locator("#panel").inner_text(), page.locator("#panel").inner_text()
                seen("read at PubMed Central")
        assert walked == page.evaluate("checks.map((one, n) => able(one) ? n : -1).filter((n) => n >= 0)"), walked
        seen("walked through")

        phrase = page.evaluate("checks[1].phrase")
        page.locator(f'i[data-phrase="{phrase}"]').first.click()
        until("view && view.places")
        assert "older adults too" in claim(), claim()
        assert "in older adults by a sixth" in page.locator("li.on").inner_text()
        assert "cites another work" in page.locator("li.on").inner_text()  # it carries a reference
        assert page.locator("ol.places .hint").count() == 1
        seen("phrase")
        pages = len(chrome.pages)
        words = page.locator("li.on mark").first.bounding_box()  # words of a place are drawn over with the mouse: they are selected, and nothing opens
        page.mouse.move(words["x"] + 1, words["y"] + words["height"] / 2)
        page.mouse.down()
        page.mouse.move(words["x"] + words["width"] + 60, words["y"] + words["height"] / 2, steps=8)
        page.mouse.up()
        said = page.evaluate("getSelection().toString()")
        assert len(said) > 5 and said in page.locator("li.on").inner_text() and len(chrome.pages) == pages, said
        page.evaluate("draw(true)")  # a source was read meanwhile: the words stay selected
        assert page.evaluate("getSelection().toString()") == said
        page.keyboard.press("Control+c")
        assert page.evaluate("navigator.clipboard.readText()") == said
        page.evaluate("getSelection().removeAllRanges()")
        page.keyboard.press("Control+c")  # with nothing selected: the phrase, the place, the source
        page.wait_for_function("document.querySelector('#say').textContent.includes('are copied')")
        whole = page.evaluate("navigator.clipboard.readText()").split("\n\n")
        assert whole[0] == claim() and "in older adults by a sixth" in whole[1] and "A study with a copy" in whole[2], whole
        page.locator(".tools button", has_text="copy").click()
        until("document.querySelector('#say').textContent === 'The phrase is copied'")
        assert page.evaluate("navigator.clipboard.readText()") == claim()
        page.locator("li.on small button", has_text="copy").click()
        until("document.querySelector('#say').textContent === 'The place is copied'")
        assert "in older adults by a sixth" in page.evaluate("navigator.clipboard.readText()")
        seen("copied")
        turned, buttons = page.locator(".turned"), page.locator("#panel button", has_text="translat")
        assert (turned.count(), buttons.count(), page.locator("#panel button", has_text="copy").count()) == (0, 11, 11)  # beside every "copy"
        buttons.nth(2).click()  # Chrome translates by itself, on this computer; here a stand-in does, for its dictionaries come from the network
        page.select_option(".tools select", "ru")
        until("document.querySelectorAll('.turned').length === 1 && document.querySelector('.turned').innerText !== '\u2026'")
        assert page.locator('li[data-place="1"] .turned').inner_text() == "[en-ru] The risk of frost in town number 0 is low.", turned.inner_text()
        buttons.nth(2).click()
        until("!document.querySelector('.turned') && !document.querySelector('.tools select')")
        page.keyboard.press("ArrowUp")
        page.keyboard.press("t")  # the phrase and the place that is picked
        until("document.querySelectorAll('.turned').length === 2 && ![...document.querySelectorAll('.turned')].some((one) => one.innerText === '\u2026')")
        assert turned.first.inner_text() == f"[en-ru] {claim()}", turned.first.inner_text()
        assert page.locator("li.on .turned").inner_text().startswith("[en-ru] In the copy, aspirin lowered")
        seen("translated")
        page.keyboard.press("c")  # the sentences around it as well
        until("document.querySelectorAll('li.on .turned').length === 3")
        page.keyboard.press("c")
        assert page.evaluate("made") == ["en-ru"]  # one translator for all of them
        page.select_option(".tools select", "nl")
        until("document.querySelector('.tools + .note').innerText === 'This browser does not translate from English into Nederlands.'")
        page.select_option(".tools select", "ru")
        page.keyboard.press("t")
        until("!document.querySelector('.turned') && !document.querySelector('.tools select')")
        assert "google" not in page.locator("#panel").inner_html().lower()
        assert opened(lambda: page.locator("li.on a").click()) > 1000  # far down the page, at the words
        page.keyboard.press("m")
        until("view.places.length === 20")
        assert page.locator("li.on").get_attribute("data-place") == "10"  # the first of the further ones
        page.keyboard.press("f")
        page.keyboard.type("sixth stroke")
        page.keyboard.press("Enter")
        until("view.said === 'sixth stroke' && view.places.length === 1")
        assert page.locator("li.on mark").all_inner_texts() == ["stroke", "sixth"]
        seen("found in the whole text")
        page.click("text=Back to the closest places")
        until("!view.said && view.places.length === 20")
        page.keyboard.press("1")
        until("Object.values(now.answers).length === 1")
        page.keyboard.press("u")
        until("Object.values(now.answers).length === 0")
        assert "older adults too" in claim(), claim()
        page.keyboard.press("2")
        until("Object.values(now.answers).join() === 'does not confirm'")
        page.keyboard.press("l")
        until("now.later.length === 1")
        seen("answered undone put off")

        page.locator(f'i[data-phrase="{page.evaluate("checks[2].phrase")}"]').first.click()
        until("view && view.outcome === 'closed'")
        (folder / "saved.html").write_text("<!DOCTYPE html><title>Saved</title><script>document.title = 'It ran'</script>" + FILLER * 30 + "<p>Walking every day helped them to recover.</p>" + FILLER * 9, encoding="utf-8")
        with page.expect_file_chooser() as chooser:
            page.locator("button", has_text="Give the file").first.click()
        chooser.value.set_files(str(folder / "saved.html"))
        until("view && view.given && view.places")
        with chrome.expect_page() as other:
            page.keyboard.press("Enter")
        time.sleep(1.5)
        assert (other.value.title(), other.value.evaluate("scrollY") > 500) == ("Saved", True), (other.value.title(), other.value.url)
        seen("a saved page", other.value)
        other.value.close()
        with page.expect_file_chooser() as chooser:
            page.locator("button", has_text="Give the source as a file").first.click()
        chooser.value.set_files(str(folder / "poe.pdf"))
        until("view && view.places && view.places[0].opens.includes('.pdf')")
        until("view && view.given && view.places")
        assert "page=2&:~:text=" in page.locator("li.on a").get_attribute("href")
        seen("file given")
        opened(lambda: page.keyboard.press("Enter"))

        bare = page.evaluate("async () => { for (let i = 0; ; i++) { const p = await ask(mine(`/phrase?phrase=${i}`)); if (p.text.startsWith('People who walk')) return p.at[0]; } }")
        frame = page.locator(".page").first.bounding_box()
        page.mouse.click(frame["x"] + frame["width"] * (bare[1] + bare[3]) / 2, frame["y"] + frame["height"] * (bare[2] + bare[4]) / 2)
        until("at && at.bare && view")
        page.keyboard.press("/")
        page.keyboard.type(site.base + "/news")
        page.keyboard.press("Enter")
        until("view && view.places && view.entry.endsWith('/news')")
        assert "People who walk every day" in page.locator("li.on").inner_text()
        seen("named by hand")
        page.click("text=1 not resolved")
        until("at && !at.source")
        page.fill("#other", "withdrawn")
        page.locator(".fits button").first.click()
        until("view && (view.wrong || []).join().startsWith('Retraction')")
        assert page.evaluate("paper.citations.join()") == "24,0"
        seen("tied by hand")
        page.click("text=References")
        assert "Retraction, 2019-07-26" in page.locator("#panel").inner_text()
        seen("references")

        page.click("text=Measure")
        until("walk === 'measure' && view")
        count = page.evaluate("now.measure.checks.length")
        assert count == 20, count
        assert page.locator("header", has_text="put off: 1").count() == 1 and page.locator("header button", has_text="put off").count() == 0
        page.click("text=References")
        page.locator("#panel .list button").last.click()  # nothing leads away from it
        assert page.evaluate("at.id === now.measure.next && walk === 'measure'")
        page.evaluate("() => { side = 'check'; draw(); }")
        for n in range(count):
            until(f"now.measure.done === {n} && view && view.id === now.measure.next")
            if n == 1:
                page.evaluate("() => { moved -= 400000; shownAt -= 400000; }")  # six minutes at the coffee machine, and it says so
            assert (page.locator("ol.places").count() == 0) == page.evaluate("Boolean(view.alone)")
            said = "For comparison, this one without the places" if page.evaluate("Boolean(view.alone)") else "This one with the places"
            assert said in page.locator(".banner").inner_text(), page.locator(".banner").inner_text()
            time.sleep(0.6 if page.evaluate("Boolean(view.alone)") else 0.1)
            page.keyboard.press("1")
        until("now.measure.times")
        assert page.evaluate("now.measure.times") > 1.5, page.evaluate("JSON.stringify(now.measure)")
        assert max(page.evaluate("[now.measure.shown.seconds, now.measure.alone.seconds]")) < 2, page.evaluate("JSON.stringify(now.measure)")
        seen("measured")
        page.click("text=Look at some of them once more")
        for n in range(4):
            until(f"now.measure.looked === {n} && view && view.id === now.measure.next && view.places")
            assert page.locator("button.said").count() == 0 and "A second look" in page.locator(".banner").inner_text()
            page.keyboard.press("2" if n == 3 else "1")
        until("!now.measure.next")
        assert page.evaluate("now.measure.shown.same + now.measure.alone.same") == 3
        seen("second look")
        with chrome.expect_page() as other:
            page.click("text=Report")
        report = other.value.locator("body").inner_text()
        confirmed, denied = page.evaluate("[CONFIRMS, DENIES].map((said) => checks.filter((one) => now.answers[one.id] === said).length)")
        assert confirmed > 15 and denied > 1 and f"{confirmed} confirmed, {denied} not confirmed" in report and "Retraction, 2019-07-26" in report, report[:600]
        seen("report", other.value)
        other.value.close()

        assert page.evaluate("document.querySelector('header img').naturalWidth") > 100, "no logo"
        page.click("[title='All manuscripts']")
        (folder / "notes.txt").write_text(NOTES, encoding="utf-8")
        before = len(services.hits)
        with page.expect_file_chooser() as chooser:
            page.click("text=Choose a file")
        chooser.value.set_files(str(folder / "notes.txt"))
        until("now && now.read === now.of && document.querySelector('.banner.alarm')")  # there is no list at all
        page.keyboard.press("n")
        until("view && view.outcome === 'unasked'")
        assert page.locator(".query").inner_text() == "A made-up title of a paper that nobody has seen"
        seen("not looked up unasked")
        page.click("text=all 3 such sources")
        assert page.locator(".query").count() == 3 and len(services.hits) == before, services.paths()[before:]
        seen("the words that would go out")
        page.click("text=Look up all 3")
        until("!waiting().length")
        asked = lambda: sum(path.startswith("/crossref/works?") and "filter=" not in path for path in services.paths()[before:])  # noqa: E731
        for _ in range(200):  # one after another
            time.sleep(0.05 * (asked() < 3))
        assert asked() == 3, services.paths()[before:]
        page.click("[title='All manuscripts']")
        (folder / "slip.txt").write_text("Barley grows in acid soils [1].\n\nReferences\n\n1. Virtanen O. Soil acidity and the growth of barley in northern Finland. Agronomy 1989;7:30-1.\n", encoding="utf-8")
        with page.expect_file_chooser() as chooser:
            page.click("text=Choose a file")
        chooser.value.set_files(str(folder / "slip.txt"))
        until("now && now.read === now.of && checks.length === 1")
        page.keyboard.press("n")
        until("view && (view.near || []).length")
        seen("a slip in the year")
        page.click("text=References")
        assert page.locator("#panel").inner_text().count("Virtanen, 1999; the reference gives another year") == 1, page.locator("#panel").inner_text()
        page.click("text=Back to the phrase")
        page.click("text=Take it as the source")
        until("view && view.title && !(view.near || []).length && !view.wrong.length && view.outcome !== 'not-found'")
        assert "The work: \u201cSoil acidity and the growth of barley in northern Finland\u201d" in page.locator("#panel").inner_text(), page.locator("#panel").inner_text()
        seen("the work taken")
        page.click("[title='All manuscripts']")
        (folder / "made-up.txt").write_text(f"Daily aspirin lowers the risk of stroke [1]. Boats of paper cross a lake [2]. Birds sleep [3]. Fish do not [4].\n\nReferences\n\n{MADE_UP}", encoding="utf-8")
        with page.expect_file_chooser() as chooser:
            page.click("text=Choose a file")
        chooser.value.set_files(str(folder / "made-up.txt"))
        until("now && now.read === now.of && checks.length === 4")
        page.keyboard.press("n")
        until("view && view.wrong && view.wrong.length === 1")
        assert "The reference names others: Zhou W, Berg H" in page.locator("#panel").inner_text(), page.locator("#panel").inner_text()
        seen("other authors")
        page.click("text=References")
        said = page.locator("#panel").inner_text()
        for words in ("The reference names others: Zhou W, Berg H", "No work with this title was found at Crossref, arXiv, Europe PMC or Open Library", "right references", "A little otherwise than the work itself: 1", "its title has \u201clake\u201d, not \u201criver\u201d"):
            assert words in said, said
        seen("made up references")
        page.click("text=Quit")
        until("document.body.innerText.includes('SaysWhere is closed')")
        running.join(5)
        assert not running.is_alive(), "Quit did not stop it"
        seen("closed")
        assert not faults, faults
        chrome.close()


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "")
