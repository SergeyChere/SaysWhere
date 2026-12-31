# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The manuscripts of the walk and the pages that they cite, all made up."""

from __future__ import annotations

from pathlib import Path

from tests.support.files import column, make_pdf
from tests.support.sites import FILLER, HTML, Site, html

BODY = [
    "Aspirin after a stroke: a made-up manuscript",
    "",
    "Many adults take aspirin every day. Daily aspirin lowers the risk of stroke [1]. It lowers",
    "the risk in older adults too [2]. Walking helps many people to recover [3].",
    "",
    "It was withdrawn later [4]. Nothing is known of this one [9]. People who walk live longer.",
    "",
    *[
        line
        for n in range(8)
        for line in (
            f"The nurses called every family twice a year in town {n} [1]. The trial ran in Lyon",
            f"and Turin in year {n} [1].",
            "",
        )
    ],
    "It was a mild winter [1]. The river is wide there. It was a mild winter [1]. The bridge is old [2].",
]
LIST = [
    "References",
    "",
    "1. Peto R. Aspirin and stroke: a trial. J Neurol 2018;5:1-9. doi:10.1000/good",
    "2. Lee C. A study with a copy in a repository. J Neurol 2017;8:1-9. doi:10.1000/elsewhere",
    "3. Poe B. A study behind a paywall. J Neurol 2018;7:33. doi:10.1000/closed",
    "4. Roe A. A study that was withdrawn. J Neurol 2015;5:1-9. doi:10.1000/retracted",
]
POE = [
    ["A study behind a paywall", "", "We asked how people recover after a stroke."],
    [
        "In this group, walking for half an hour every day helped many",
        "people to recover their speech and their balance.",
    ],
    ["We thank everybody."],
]
NOTES = (
    "Supplement to the preprint \u201cA made-up title of a paper that nobody has seen\u201d\n\nThe patients were "
    "asked twice.\u00b9 The answer was known "
    "(interview with J. Smith, Kyiv, 12 May 2019).\n\nNotes\n1. Interview with A. Brown, 3 June 2023, Lviv.\n"
)
MADE_UP = (
    "\n".join(
        (
            "1. Peto R, Zhou W, Berg H. Aspirin and stroke: a trial. J Neurol 2018;5:1-9. doi:10.1000/good",
            "2. Lindqvist M, Brandt Y, Fernsby O, Quist P, Ostrom R. Paper boats that cross a river by "
            "themselves. arXiv:2201.00077, 2022.",
            "3. Berg A, Zhou W. Counting the sleeping birds of a city with a microphone. arXiv:1912.00055, 2019.",
            "4. Ghost D, Phantom E. The dreams of fish in the second half of a night. J Ponds 2021;3:4-9.",
        )
    )
    + "\n"
)
TOWNS = "".join(
    f"<p>In town number {n} the nurses of the trial wrote down what every family ate and how far it walked.</p>"
    for n in range(120)
)


def first_manuscript(folder: Path) -> Path:
    file = folder / "manuscript.pdf"
    file.write_bytes(make_pdf([column(BODY, 60, 740, 11, 15), column(LIST, 60, 740, 10, 14)]))
    return file


def book(folder: Path) -> Path:
    """A source as a PDF, whose pages have the numbers 33 to 35."""
    file = folder / "poe.pdf"
    pages = [[*column(lines, 72, 700, 11, 14), (300, 30, 10, str(33 + n))] for n, lines in enumerate(POE)]
    file.write_bytes(make_pdf(pages))
    return file


def saved_page(folder: Path) -> Path:
    file = folder / "saved.html"
    file.write_text(
        "<!DOCTYPE html><title>Saved</title><script>document.title = 'It ran'</script>"
        f"{FILLER * 30}<p>Walking every day helped them to recover.</p>{FILLER * 9}",
        encoding="utf-8",
    )
    return file


def text(folder: Path, name: str, said: str) -> Path:
    file = folder / name
    file.write_text(said, encoding="utf-8")
    return file


def pages() -> Site:
    """A long copy of a cited paper, and a page of news."""
    frost = "".join(f"<p>The risk of frost in town number {n} is low.</p>" for n in range(30))
    said = "In the copy, aspirin lowered the risk of stroke in older adults by a sixth."
    copy = f"<p>{said}<sup><a href='#r'>4</a></sup></p>"
    news = "<p>People who walk every day live longer, a town says.</p>"
    return Site(
        {
            "/robots.txt": (200, {}, b"User-agent: *\nAllow: /\n"),
            "/open": (200, HTML, html("A copy", body=TOWNS + copy + frost + TOWNS)),
            "/news": (200, HTML, html("News", body=news + FILLER)),
        }
    )
