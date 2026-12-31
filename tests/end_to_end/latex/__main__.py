# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""One manuscript with known citations, typeset by LaTeX in every layout and read back: how many citations find their
own entry of the list, and whether the highlight stands exactly on its phrase; then tables set in several ways: whether
each row is a phrase of its own, with its own source. It needs pdflatex and takes a minute or two:

    python -m tests.end_to_end.latex [WORD ...]        only the layouts whose name holds the words
    python -m tests.end_to_end.latex --keep FOLDER     the PDFs stay in this folder"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

from .layouts import layouts
from .reading import Layout, Table
from .works import ROWS, TABLES

COLUMNS = (("authors", 1), ("authors", 2), ("numbers", 1), ("numbers", 2))


def of_layouts(chosen: dict[str, dict], folder: Path) -> tuple[int, int]:
    """How many citations found their entry, of how many."""
    total = [0, 0]
    for name, how in chosen.items():
        one = Layout(name, how, folder)
        total = [total[0] + one.found, total[1] + one.whole]
        print(f"{one.found:>3} of {one.whole}  {name}", *one.faults, sep="\n        ", flush=True)
    return total[0], total[1]


def of_tables(folder: Path) -> tuple[int, int]:
    """How many rows are as they should be, and how many of the texts around them, of how many."""
    found = whole = 0
    for name in TABLES:
        for style, columns in COLUMNS:
            one = Table(name, style, columns, folder)
            found, whole = found + one.good + one.around, whole + len(ROWS) + 1
            said = f"{one.good:>3} of {len(ROWS)}  a table, {name}, {style}, {columns} column{'s' * (columns > 1)}"
            print(said + ("" if one.around else "\n        the text around it is not whole"), flush=True)
    return found, whole


def main(words: list[str]) -> int:
    keep = words[words.index("--keep") + 1] if "--keep" in words else ""
    words = [word for word in words if word not in ("--keep", keep)]
    chosen = {name: how for name, how in layouts().items() if all(word in name for word in words)}
    with tempfile.TemporaryDirectory(prefix="sayswhere-latex-") as folder:
        place = Path(keep or folder)
        place.mkdir(parents=True, exist_ok=True)
        cited, rows = of_layouts(chosen, place), (0, 0) if words else of_tables(place)
    print(f"\n{cited[0]} of {cited[1]} citations found their entry, in {len(chosen)} layouts", end="")
    if rows[1]:
        print(f"; {rows[0]} of {rows[1]} rows of tables, and the texts around them, are as they should be", end="")
    print()
    return int(cited[0] < cited[1] or rows[0] < rows[1])


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
