# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The manuscript in LaTeX, and the PDF that pdflatex makes of it."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

from .works import PHRASES, ROWS, WORKS

SECTIONS = {4: "Methods", 8: "Results"}  # the number of a phrase -> the section that begins with it
BEGINNING = (
    "\\title{A manuscript made up for this}\\author{Nobody}\\date{}\\begin{document}\\maketitle",
    "\\section{Introduction}",
)
LINE_NUMBERS = {"left": "\\usepackage{lineno}", "right": "\\usepackage[right]{lineno}"}
LINE_NUMBERS["switch"] = "\\usepackage[switch]{lineno}"
BY_ITS_NAME = {  # what a layout may say of itself -> the line that does it
    "links": "\\usepackage[colorlinks]{hyperref}",
    "flat": "\\setlength{\\bibhang}{0pt}",
    "double": "\\linespread{1.7}",
    "ragged": "\\AtBeginDocument{\\raggedright}",
}


def source(how: dict) -> str:
    """The labels of the citations are written out, as the styles of journals do, by natbib."""
    entries = [f"\\bibitem[{label(work, how)}]{{{work[0]}}} {entry_of(work, how)}" for work in WORKS]
    return "\n".join([*_preamble(how), *BEGINNING, *_phrases(how), *_list(entries)])


def _preamble(how: dict) -> list[str]:
    columns = ",twocolumn" if how.get("columns") == 2 else ""
    lines = [f"\\documentclass[11pt{columns}]{{article}}", f"\\usepackage[{_citations(how)}]{{natbib}}"]
    if how.get("font"):
        lines.append(f"\\usepackage[T1]{{fontenc}}\\usepackage{{{how['font']}}}")
    if how.get("lineno"):
        lines.append(LINE_NUMBERS[how["lineno"]] + "\\linenumbers")
    if how.get("links"):
        lines.append(BY_ITS_NAME["links"])
    if how.get("style", "numbers") == "numbers":
        lines.append(f"\\makeatletter\\renewcommand\\@biblabel[1]{{{how['label']}}}\\makeatother")
    return lines + [line for name, line in BY_ITS_NAME.items() if name != "links" and how.get(name)]


def _citations(how: dict) -> str:
    """The options of natbib."""
    style = how.get("style", "numbers")
    if style == "authors":
        return "authoryear,square" if how.get("square") else "authoryear,round"
    if style == "labels":
        return "numbers,square"
    if how.get("raised"):
        return "super,comma"
    return "numbers,round" if how.get("round") else "numbers,square,comma,sort&compress"


def _phrases(how: dict) -> list[str]:
    named = "\\citep" if how.get("style") == "labels" else "\\citet"

    def written(m: re.Match) -> str:
        return f"~\\citep{{{m[2]}}}" if m[1] == "p" else f"{named}{{{m[2]}}}"

    lines = []
    for i, (phrase, _) in enumerate(PHRASES):
        if i in SECTIONS:
            lines.append(f"\n\\section{{{SECTIONS[i]}}}")
        line = re.sub(r"\{([pt]):([\w,]+)\}", written, phrase)
        lines.append(line.replace(" ~", "" if how.get("raised") else "~"))
    return lines


def _list(entries: list[str]) -> list[str]:
    return ["\\begin{thebibliography}{99}", *entries, "\\end{thebibliography}\\end{document}"]


def entry_of(work: tuple, how: dict) -> str:
    _, people, title, journal, year, volume, pages = work
    names = [_name(person, bool(how.get("given"))) for person in people]
    who = " and ".join(names) if len(names) < 3 else ", ".join(names[:-1]) + ", and " + names[-1]
    if how.get("style") in ("authors", "labels") and not how.get("given"):
        return f"{who} ({year}). {title}. \\emph{{{journal}}}, {volume}:{pages}."
    return f"{who}. {title}. \\emph{{{journal}}}, {volume}:{pages}, {year}."


def _name(person: str, in_full: bool) -> str:
    family, _, given = person.partition(", ")
    if in_full:
        return f"{given} {family}".strip()
    return family + (f", {'. '.join(word[0] for word in given.split())}." if given else "")


def label(work: tuple, how: dict) -> str:
    """What stands for a work in the text: "Smith and Roe(2018)", or "Smi18"."""
    if how.get("style") == "labels":
        return re.sub(r"[^A-Za-z ]", "", work[1][0].partition(", ")[0]).split()[-1][:3] + work[4][2:]
    families = [person.partition(", ")[0] for person in work[1]]
    families = [name.strip("{}") if name.startswith("{") else name for name in families]
    named = " and ".join(families) if len(families) < 3 else f"{families[0]} et~al."
    return f"{named}({work[4]})"


def table(layout: tuple, style: str, columns: int) -> str:
    """A table with a citation in each row, and a sentence before it and behind it."""
    begin, head, row, end = layout
    kind, cites = (
        "10pt,twocolumn" if columns == 2 else "11pt",
        {"authors": "authoryear,round"}.get(style, "numbers,square"),
    )
    entries = [f"\\bibitem[{label(work, {})}]{{{work[0]}}} {entry_of(work, {'style': 'authors'})}" for work in WORKS]
    return "\n".join(
        [
            f"\\documentclass[{kind}]{{article}}\\usepackage[{cites}]{{natbib}}",
            "\\usepackage{booktabs,tabularx}\\begin{document}The text before the table speaks of old "
            "drivers \\citep{fox}.",
            "\\begin{table}[h]\\caption{What others have found}\\centering",
            begin,
            head,
            *(_row(row, cells) for cells in ROWS),
            end,
            "\\end{table}",
            "The text after the table speaks of the cold winters \\citep{virtanen}.",
            *_list(entries),
        ]
    )


def _row(row: str, cells: tuple) -> str:
    said = {"CITET": f"\\citet{{{cells[0]}}}", "CITEP": f"\\citep{{{cells[0]}}}"}
    said |= {f"{{{n}}}": cells[n] for n in (1, 2, 3)}
    for place, words in said.items():
        row = row.replace(place, words)
    return row


def typeset(text: str, folder: Path, name: str) -> bytes:
    file = folder / (re.sub(r"\W+", "-", name).strip("-") + ".tex")
    file.write_text(text, encoding="utf-8")
    command = ["pdflatex", "-interaction=nonstopmode", "-halt-on-error", file.name]
    for _ in range(3):
        run = subprocess.run(command, cwd=folder, capture_output=True, timeout=120)
        if run.returncode:
            raise SystemExit(f"{name}: pdflatex failed\n{run.stdout.decode('utf-8', 'replace')[-1500:]}")
    return file.with_suffix(".pdf").read_bytes()
