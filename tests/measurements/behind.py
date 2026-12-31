# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""How often the text behind a list of references is taken for a part of it, and would go out to the services with it.
The lists and the paragraphs are those of real papers, paragraphs of one behind the list of another, as plain text: only
the words tell where the list ends. The papers are those of the Journal of Open Source Software:

    git clone --depth 1 --filter=blob:none --no-checkout https://github.com/openjournals/joss-papers FOLDER
    python -m tests.measurements.behind FOLDER [HOW MANY]      so many papers, 200 if not said

It fails when that is more often than twice what it was."""

import os
import random
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path

from sayswhere import files, manuscript
from tests.measurements.joss import drawn

WAS = 0.1  # percent of the trials, on 31 December 2026
TIMES, PARAGRAPHS, SHOWN = 40, 6, 5  # trials with each list; paragraphs behind it; mistakes that are shown
OWN = re.compile(r"\b10\.21105/|Journal of Open")
CITED = re.compile(r"[^()]{3,150}\(20\d\d\)\. ")
FORMS = ("{}. {}", "[{}] {}", "{} {}", "{1}")  # how the entries are numbered; the last is a list without numbers


def entries(reading: files.Reading) -> list[dict]:
    return [one for one in manuscript.parse(reading)["sources"] if one["listed"]]


def one_paper(folder: Path, name: str) -> tuple[list[str], list[str]]:
    """Its entries, and the paragraphs before them. At the foot of its pages stands how to cite the paper itself, in the
    form of an entry; this is left out."""
    reading = files.read("paper.pdf", (folder / name / f"10.21105.{name}.pdf").read_bytes())
    listed = entries(reading)
    text = reading.text[: listed[0]["at"][0]] if listed else reading.text
    lines = [line for line in text.split("\n")[2:-1] if line.strip()]
    own = {k for k, line in enumerate(lines) if OWN.search(line)}
    own |= {k - 1 for k in own if CITED.match(lines[k - 1])}
    return [one["text"] for one in listed], [line for k, line in enumerate(lines) if k not in own]


def as_read(lines: list[str]) -> list[str]:
    return [one["text"] for one in entries(files.read("m.txt", "\n".join(["References", *lines]).encode()))]


def trial(papers: list[tuple[list[str], list[str]]], n: int) -> tuple[bool, str]:
    """Whether a list is read as it is without a text behind it; if not, what is read of the text."""
    listed, form, chance = papers[n % len(papers)][0], FORMS[n % len(FORMS)], random.Random(n)
    behind = chance.choice(papers)[1]
    first = chance.randrange(max(1, len(behind) - PARAGRAPHS))
    lines = [form.format(k, one) for k, one in enumerate(listed, 1)]
    alone, both = as_read(lines), as_read(lines + behind[first : first + PARAGRAPHS])
    wrong = [one for one in both if one not in alone] or ["an entry is lost"]
    return both == alone, wrong[0][-150:]


def main() -> int:
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    folder = Path(sys.argv[1])
    names = drawn(folder, sys.argv[2:])
    with ProcessPoolExecutor(os.cpu_count()) as pool:
        papers = [one for one in pool.map(partial(one_paper, folder), names, chunksize=4) if all(one)]
        trials = [*pool.map(partial(trial, papers), range(TIMES * len(papers)), chunksize=100)]
    wrong = [said for is_right, said in trials if not is_right]
    share = 100 * len(wrong) / len(trials)
    print(f"{len(papers)} papers, {len(trials)} trials: {len(wrong)} took the text for the list, {share:.2f} %")
    print(*(f"  ... {said}" for said in wrong[:SHOWN]), sep="\n")
    return int(share > 2 * WAS)


if __name__ == "__main__":
    sys.exit(main())
