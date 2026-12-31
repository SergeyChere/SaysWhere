# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""How often a reference that is taken out of a paper comes back among the works that several of its sources cite. The
papers are PDFs, a hundred of arXiv, say:

    python -m tests.measurements.missing FOLDER

Their references are looked up at the services, which takes the network and an hour or two."""

import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from sayswhere import files, manuscript
from sayswhere.catalogues import Works
from sayswhere.catalogues.missing import SHOWN, often_cited
from sayswhere.references import identifiers
from sayswhere.sources.reader import HOMEPAGE

ENOUGH = 10  # sources of a paper with their own lists
AT_ONCE = 8


def cited(works: Works, file: Path) -> dict[str, list[str]]:
    """The DOI of each work that a paper cites -> the DOIs of those that this work cites."""
    listed = [
        one["text"] for one in manuscript.parse(files.read(file.name, file.read_bytes()))["sources"] if one["listed"]
    ]
    with ThreadPoolExecutor(AT_ONCE) as pool:
        found = [*pool.map(lambda entry: works.known(identifiers(entry), entry), listed)]
    return {one["ids"]["doi"]: one.get("cites") or [] for one in found if one["title"] and one["ids"].get("doi")}


def trial(of_paper: dict[str, list[str]], taken: str) -> str:
    """What becomes of a reference that the paper does not have any more."""
    lists = {doi: one for doi, one in of_paper.items() if doi != taken}
    often = [doi for doi, _ in often_cited(lists, {*lists})]
    return "shown" if taken in often[:SHOWN] else "cited" if taken in often else "alone"


def main(folder: str) -> None:
    works, count, papers = Works(HOMEPAGE), Counter(), 0
    for file in sorted(Path(folder).glob("*.pdf")):
        of_paper = cited(works, file)
        if sum(map(bool, of_paper.values())) >= ENOUGH:
            papers += 1
            count.update(trial(of_paper, taken) for taken in of_paper)
    trials, often = count.total(), count["shown"] + count["cited"]
    print(f"{papers} papers, {trials} references that are at Crossref, each taken out in its turn")
    print(f"among the first {SHOWN}: {100 * count['shown'] / trials:.1f} of 100")
    print(f"cited by three of the others: {100 * often / trials:.1f}; of these: {100 * count['shown'] / often:.1f}")


if __name__ == "__main__":
    main(sys.argv[1])
