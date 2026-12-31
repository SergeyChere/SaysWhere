# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The papers that the manuscript in the pictures cites, all made up."""

from __future__ import annotations

from tests.support.stand_ins.records import notice, record


def _paper(title: str, **sections: list[str]) -> str:
    """In JATS, as Europe PMC gives it. "^1" is the number of a reference."""
    body = ""
    for name, paragraphs in sections.items():
        said = "".join(f"<p>{one}</p>" for one in paragraphs)
        body += f"<sec><title>{name.capitalize()}</title>{said}</sec>"
    for n in range(1, 4):
        body = body.replace(f"^{n}", f'<xref ref-type="bibr" rid="b{n}">{n}</xref>')
    head = f"<article-meta><title-group><article-title>{title}</article-title></title-group></article-meta>"
    return f"<article><front>{head}</front><body>{body}</body></article>"


WALKING = _paper(
    "Walking and the recovery of speech after a stroke",
    introduction=[
        "Speech comes back slowly after a stroke, and few of the ways to help it have been tried in a trial ^1. Walking "
        "is said to help the arm and the balance ^2.",
        "We asked whether it helps speech as well.",
    ],
    methods=[
        "Of 240 people who had had a stroke in the last month, half were asked to walk for thirty minutes every day, and "
        "half were not. The nurses counted the words that each person could name, before the trial and after a year.",
        "Those who could not walk alone were helped by their families, who kept a book of it.",
    ],
    results=[
        "People who walked for half an hour a day recovered more of their speech than those who did not: 41 of 100 lost "
        "words came back in a year, against 29.",
        "The gain was the same in men and in women. It was smaller in those older than eighty, and nothing was gained by "
        "walking for longer than an hour.",
        "Balance recovered as well, and falls were rare: three in each group.",
    ],
    discussion=[
        "That walking helps speech was seen before in a smaller study ^3. We cannot say why it does; the families "
        "thought that people who walk also talk more on the way.",
        "A trial in towns with cold winters would tell whether walking indoors does as much.",
    ],
)
SLEEP = _paper(
    "Sleep and the return of words in the first year",
    results=[
        "Those who slept for seven hours or more regained their words five weeks sooner than the others.",
        "Short naps in the afternoon made no difference.",
        "Family doctors in three towns had told their patients to sleep longer, and most did so.",
        "The nurses asked everybody twice a year how long they slept, and compared it with what the families said. "
        * 4,
    ],
)
HOMES = _paper(
    "Home training without a therapist",
    results=[
        "Training at home did as much as visits to a day hospital: 35 of 100 words were regained in one group and 34 in "
        "the other.",
        "It cost a fifth of what the visits cost.",
        "People were asked to name one hundred pictures before and after. " * 6,
    ],
)
FULL = {"10.1000/walking": WALKING, "10.1000/sleep": SLEEP, "10.1000/home": HOMES}


def _known(title: str, year: int, volume: str, page: str, *people: str, **more) -> dict:
    """`people`: "Bo Poe"."""
    names = [dict(zip(("given", "family"), one.split())) for one in people]
    return {**record(title, "", year, volume=volume, page=page, **more), "author": names}


KNOWN = {
    "10.1000/walking": _known(
        "Walking and the recovery of speech after a stroke", 2018, "7", "33-41", "Bo Poe", "Cy Hill"
    ),
    "10.1000/sleep": _known("Sleep and the return of words in the first year", 2017, "8", "1-9", "Ann Lee", "Dan Kim"),
    "10.1000/music": _known(
        "Music in the evening after a stroke",
        2015,
        "5",
        "10-19",
        "Ada Roe",
        **{"updated-by": [notice("retraction", 2019, 7, 26)]},
    ),
    "10.1000/home": _known("Home training without a therapist", 2015, "29", "601-611", "Nia Okafor", "Flo Ray"),
    "10.1000/aloud": _known(
        "Reading aloud and the recovery of speech in the first year",
        2019,
        "9",
        "55-63",
        "Mira Lindqvist",
        "Yuki Brandt",
        "Otto Fernsby",
    ),
}
