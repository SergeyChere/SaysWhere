# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""One manuscript with known citations, typeset by LaTeX in every layout below and read back: how many citations find
their own entry of the list, and whether the highlight stands exactly on its phrase; then tables set in several ways: whether
each row is a phrase of its own, with its own source. It needs pdflatex and takes a minute or two, so it is not one of the
unit tests:

    python tests/latex.py [WORD ...]        only the layouts whose name holds the words
    python tests/latex.py --keep FOLDER     the PDFs stay in this folder"""

import re
import subprocess
import sys
import tempfile
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sayswhere import files, manuscript  # noqa: E402
from sayswhere.files.pdf.document import PDFIUM, opened  # noqa: E402

# the key, the authors as "Family, Given", the title, the journal, the year with its letter, the volume, the pages
WORKS = [
    (
        "peto",
        ["Peto, Richard", "Lee, Ann", "Kim, Bo"],
        "Aspirin and the risk of a second stroke in adults who have had a first one: a trial in twelve towns",
        "J Neurol",
        "2018",
        5,
        "1--9",
    ),
    ("doe", ["Doe, John P."], "Low doses in older patients", "Lancet", "2020", 395, "497--506"),
    (
        "smitha",
        ["Smith, Jane"],
        "Bleeding during a long treatment, and what the family doctor can do about it before the next visit",
        "BMJ",
        "2020a",
        368,
        "123--131",
    ),
    ("smithb", ["Smith, Jane"], "Costs of a preventive programme", "Health Policy", "2020b", 124, "77--85"),
    (
        "berg",
        ["van der Berg, Pieter", "Roe, Eve"],
        "Sleep and the recovery of speech in the first year after an ischaemic stroke of the left hemisphere",
        "Brain",
        "2017",
        140,
        "33--41",
    ),
    ("muller", ['M{\\"u}ller, Karl'], "Walking after a stroke at home", "Stroke", "2019", 50, "210--219"),
    ("who", ["{World Health Organization}"], "Guidelines on physical activity", "Geneva", "2021", 1, "1--60"),
    (
        "okafor",
        ["Okafor, Ngozi", "Ray, Fay"],
        "Home training for the arm without a therapist, compared with visits to a day hospital in a small town",
        "Clin Rehabil",
        "2015",
        29,
        "601--611",
    ),
    ("virtanen", ["Virtanen, Mika"], "Cold winters and blood pressure", "Hypertension", "2016", 68, "12--20"),
    ("roe", ["Roe, Eve", "van der Berg, Pieter"], "Reading aloud as therapy", "Aphasiology", "2014", 28, "5--19"),
    (
        "fox",
        ["Fox, Emil", "Lind, Per", "Moe, Ida", "Aas, Ola", "Dahl, Siri"],
        "Older drivers after a stroke, their relatives, and the decision to return to the wheel or to give up "
        "the car for good",
        "Accid Anal Prev",
        "2013",
        59,
        "88--97",
    ),
    ("kim", ["Kim, Dae"], "Diet and the size of vessels", "Nutrients", "2012", 4, "300--312"),
]
# a phrase with a word that no other has, and the keys it cites: {p:keys} in brackets, {t:keys} in the sentence
PHRASES = [
    ("Daily aspirin lowers the hazard of a second event {p:peto}.", ["peto"]),
    ("The effect is smaller in frail people {p:doe,smitha}, and it fades with time.", ["doe", "smitha"]),
    ("A programme for a whole county costs little per person {p:smithb}.", ["smithb"]),
    (
        "According to {t:berg}, patients who sleep well regain their vocabulary sooner than those who do not, "
        "and the difference is still seen a year later.",
        ["berg"],
    ),
    ("Walking outdoors was studied by {t:muller} in a small town.", ["muller"]),
    ("Adults should be active for at least 150 minutes a week {p:who}.", ["who"]),
    (
        "Several trials looked at training without a therapist {p:okafor,virtanen,roe}, though none of them was "
        "large enough to show a change in the number of deaths.",
        ["okafor", "virtanen", "roe"],
    ),
    ("Drivers return to the wheel after six months on average {p:fox}.", ["fox"]),
    ("The diameter of the carotid artery shrinks by 10 percent {p:kim,peto}.", ["kim", "peto"]),
    ("We followed every volunteer until the summer.", []),
    ("Pressure rises in January {p:virtanen} and falls in spring.", ["virtanen"]),
    ("{t:doe} found the same in rural clinics.", ["doe"]),
]
# the rows of a table: the key of a work, a few words, a cell of several lines, a number
ROWS = [
    (
        "peto",
        "Twelve towns",
        "Daily aspirin lowered the risk of a second stroke by a fifth in all of the towns",
        "12.40",
    ),
    ("doe", "Older patients", "Low doses did as much", "3.75"),
    (
        "berg",
        "Sleep and speech",
        "Those who slept well regained their words sooner, and kept them for a year",
        "108.00",
    ),
    ("okafor", "Home training", "No difference was seen between the two groups in the first year of it", "2.90"),
]
# how a table is set: its beginning, its head, a row of the four, its end
TABLES = {
    "words and numbers": (
        "\\begin{tabular}{lcr}",
        "Work & Field & Change \\\\ \\hline",
        "CITET & {1} & {3} \\\\",
        "\\end{tabular}",
    ),
    "the source last": (
        "\\begin{tabular}{lll}",
        "Field & Change & Work \\\\ \\hline",
        "{1} & {3} & CITEP \\\\",
        "\\end{tabular}",
    ),
    "cells of several lines": (
        "\\begin{tabular}{p{.2\\linewidth}p{.2\\linewidth}p{.4\\linewidth}}\\toprule",
        "Work & Field & What was found \\\\ \\midrule",
        "CITET & {1} & {2} \\\\",
        "\\bottomrule\\end{tabular}",
    ),
    "small and justified": (
        "\\small\\begin{tabularx}{\\linewidth}{lXr}\\toprule",
        "Work & What was found & Change \\\\ \\midrule",
        "CITET & {2} & {3} \\\\",
        "\\bottomrule\\end{tabularx}",
    ),
    "a head of two lines": (
        "\\begin{tabular}{lcc}\\toprule",
        "& \\multicolumn{2}{c}{Patients} \\\\ Work & Field & Change \\\\ \\midrule",
        "CITET & {1} & {3} \\\\",
        "\\bottomrule\\end{tabular}",
    ),
}
LISTS = {"[1]": "[#1]", "1.": "#1.", "(1)": "(#1)", "1": "#1"}


def layouts() -> dict[str, dict]:
    """Every layout by its name."""
    out = {}
    for name, label in LISTS.items():
        out[f"numbers, list {name}"] = {"label": label}
        out[f"numbers, list {name}, lines left"] = {"label": label, "lineno": "left"}
    out |= {
        "numbers, double spaced, lines left": {"label": "[#1]", "double": True, "lineno": "left"},
        "numbers, list 1., ragged": {"label": "#1.", "ragged": True},
        "numbers, list 1, double spaced, ragged, lines left": {
            "label": "#1",
            "ragged": True,
            "double": True,
            "lineno": "left",
        },
        "authors, double spaced, lines left": {"style": "authors", "double": True, "lineno": "left"},
        "authors, ragged": {"style": "authors", "ragged": True},
        "authors, given names first, ragged, double spaced": {
            "style": "authors",
            "given": True,
            "ragged": True,
            "double": True,
        },
        "authors, no hanging lines": {"style": "authors", "flat": True},
        "authors, no hanging lines, ragged": {"style": "authors", "flat": True, "ragged": True},
        "numbers, lines right": {"label": "[#1]", "lineno": "right"},
        "numbers, two columns": {"label": "[#1]", "columns": 2},
        "numbers, two columns, lines": {"label": "[#1]", "columns": 2, "lineno": "switch"},
        "numbers, lines right, list 1": {"label": "#1", "lineno": "right"},
        "raised numbers, list 1.": {"label": "#1.", "raised": True},
        "raised numbers, list 1, lines left": {"label": "#1", "raised": True, "lineno": "left"},
        "raised numbers, two columns": {"label": "#1.", "raised": True, "columns": 2},
        "round numbers": {"label": "#1.", "round": True},
        "round numbers, lines left": {"label": "(#1)", "round": True, "lineno": "left"},
        "labels": {"style": "labels"},
        "labels, lines left": {"style": "labels", "lineno": "left"},
        "authors": {"style": "authors"},
        "authors, lines left": {"style": "authors", "lineno": "left"},
        "authors, lines right": {"style": "authors", "lineno": "right"},
        "authors, two columns, lines": {"style": "authors", "columns": 2, "lineno": "switch"},
        "authors, given names first": {"style": "authors", "given": True},
        "authors, given names first, lines left": {"style": "authors", "given": True, "lineno": "left"},
        "authors, square": {"style": "authors", "square": True},
        "authors, Times": {"style": "authors", "font": "times"},
    }
    return out | {
        f"{name}, links": {**how, "links": True}
        for name, how in out.items()
        if name
        in (
            "numbers, list [1]",
            "numbers, list 1, lines left",
            "raised numbers, list 1.",
            "labels",
            "authors",
            "authors, two columns, lines",
            "authors, given names first, lines left",
            "numbers, two columns, lines",
            "authors, double spaced, lines left",
        )
    }


def entry_of(work: tuple, how: dict) -> str:
    _, people, title, journal, year, volume, pages = work
    names = []
    for person in people:
        family, _, given = person.partition(", ")
        names.append(
            f"{given} {family}".strip()
            if how.get("given")
            else f"{family}" + (f", {'. '.join(w[0] for w in given.split())}." if given else "")
        )
    who = " and ".join(names) if len(names) < 3 else ", ".join(names[:-1]) + ", and " + names[-1]
    if how.get("style") in ("authors", "labels") and not how.get("given"):
        return f"{who} ({year}). {title}. \\emph{{{journal}}}, {volume}:{pages}."
    return f"{who}. {title}. \\emph{{{journal}}}, {volume}:{pages}, {year}."


def named(work: tuple) -> str:
    families = [p.partition(", ")[0].strip("{}") if p.startswith("{") else p.partition(", ")[0] for p in work[1]]
    return (
        families[0]
        if len(families) == 1
        else f"{families[0]} and {families[1]}"
        if len(families) == 2
        else f"{families[0]} et~al."
    )


def source(how: dict) -> str:
    """The manuscript in LaTeX. The labels of the citations are written out, as the styles of journals do, by natbib."""
    style = how.get("style", "numbers")
    options = {
        "authors": "authoryear" + (",square" if how.get("square") else ",round"),
        "labels": "numbers,square",
    }.get(
        style,
        "super,comma"
        if how.get("raised")
        else "numbers,round"
        if how.get("round")
        else "numbers,square,comma,sort&compress",
    )
    lines = [
        f"\\documentclass[11pt{',twocolumn' if how.get('columns') == 2 else ''}]{{article}}",
        f"\\usepackage[{options}]{{natbib}}",
    ]
    if how.get("font"):
        lines.append(f"\\usepackage[T1]{{fontenc}}\\usepackage{{{how['font']}}}")
    if how.get("lineno"):
        lines.append(
            {
                "left": "\\usepackage{lineno}\\linenumbers",
                "right": "\\usepackage[right]{lineno}\\linenumbers",
                "switch": "\\usepackage[switch]{lineno}\\linenumbers",
            }[how["lineno"]]
        )
    if how.get("links"):
        lines.append("\\usepackage[colorlinks]{hyperref}")
    if style == "numbers":
        lines.append(f"\\makeatletter\\renewcommand\\@biblabel[1]{{{how['label']}}}\\makeatother")
    if how.get("flat"):
        lines.append("\\setlength{\\bibhang}{0pt}")
    if how.get("double"):
        lines.append("\\linespread{1.7}")
    if how.get("ragged"):
        lines.append("\\AtBeginDocument{\\raggedright}")
    lines += [
        "\\title{A manuscript made up for this}\\author{Nobody}\\date{}\\begin{document}\\maketitle",
        "\\section{Introduction}",
    ]
    ways = {"p": "\\citep", "t": "\\citet"}
    if style == "labels":
        ways = {"p": "\\citep", "t": "\\citep"}
    for i, (phrase, _) in enumerate(PHRASES):
        if i in (4, 8):
            lines.append(f"\n\\section{{{'Methods' if i == 4 else 'Results'}}}")
        lines.append(
            re.sub(
                r"\{([pt]):([\w,]+)\}",
                lambda m: f"~{ways[m[1]]}{{{m[2]}}}" if m[1] == "p" else f"{ways[m[1]]}{{{m[2]}}}",
                phrase,
            )
        )
        lines[-1] = lines[-1].replace(" ~", "~") if not how.get("raised") else lines[-1].replace(" ~", "")
    lines.append("\\begin{thebibliography}{99}")
    for work in WORKS:
        key, year = work[0], work[4]
        label = f"[{named(work)}({year})]" if style != "labels" else f"[{label_of(work)}]"
        lines.append(f"\\bibitem{label}{{{key}}} {entry_of(work, how)}")
    return "\n".join([*lines, "\\end{thebibliography}\\end{document}"])


def label_of(work: tuple) -> str:
    family = re.sub(r"[^A-Za-z ]", "", work[1][0].partition(", ")[0]).split()[-1]
    return family[:3] + work[4][2:]


def typeset(text: str, folder: Path, name: str) -> bytes:
    file = folder / (re.sub(r"\W+", "-", name).strip("-") + ".tex")
    file.write_text(text, encoding="utf-8")
    for _ in range(3):
        run = subprocess.run(
            ["pdflatex", "-interaction=nonstopmode", "-halt-on-error", file.name],
            cwd=folder,
            capture_output=True,
            timeout=120,
        )
        if run.returncode:
            raise SystemExit(f"{name}: pdflatex failed\n{run.stdout.decode('utf-8', 'replace')[-1500:]}")
    return file.with_suffix(".pdf").read_bytes()


def inside(data: bytes, rectangles: list) -> str:
    """The text that PDFium finds inside the rectangles of a phrase."""
    import ctypes

    with PDFIUM:
        pdf, raw = opened(data)
        out = []
        for number, left, top, right, bottom in rectangles:
            page = pdf[int(number)]
            textpage, (width, height) = page.get_textpage(), page.get_size()
            box = [
                ctypes.c_double(v)
                for v in (left * width - 0.5, (1 - top) * height, right * width + 0.5, (1 - bottom) * height)
            ]
            size = raw.FPDFText_GetBoundedText(textpage, *box, None, 0)
            buffer = (ctypes.c_ushort * (size + 1))()
            raw.FPDFText_GetBoundedText(textpage, *box, buffer, size)
            out.append(bytes(buffer).decode("utf-16-le").rstrip("\0"))
            textpage.close()
            page.close()
        pdf.close()
    return " ".join(out)


def bare(text: str) -> str:
    return re.sub(r"[\W_]+", "", unicodedata.normalize("NFKD", text)).lower()


def check(name: str, how: dict, folder: Path) -> tuple[int, int, list[str]]:
    data = typeset(source(how), folder, name)
    reading = files.read(name + ".pdf", data)
    parsed = manuscript.parse(reading)
    found = whole = 0
    faults = []
    titles = {work[0]: work[2] for work in WORKS}
    for phrase, keys in PHRASES:
        words = max(re.sub(r"\{.*?\}", "\0", phrase).split("\0"), key=len).split()[:6]
        mine = [
            p for p in parsed["phrases"] if " ".join(words) in " ".join(reading.text[p["at"][0] : p["at"][1]].split())
        ]
        if len(mine) != 1:
            faults.append(f'the phrase "{" ".join(words)}" was found {len(mine)} times')
            whole += len(keys)
            continue
        cites = [parsed["cites"][c] for c in mine[0]["cites"]]
        entries = [parsed["sources"][c["found"][0]]["text"] for c in cites if len(c["found"]) == 1]
        for key in keys:
            whole += 1
            if sum(titles[key] in entry for entry in entries) == 1:
                found += 1
            else:
                faults.append(
                    f'"{" ".join(words)}": {key} was not found; it cites {[e[:30] for e in entries]}, written {[c["written"] for c in cites]}'
                )
        if len(entries) > len(keys):
            faults.append(f'"{" ".join(words)}": {len(entries)} entries for {len(keys)} citations')
        start, end = mine[0]["at"]
        seen, want = bare(inside(data, reading.rectangles(start, end))), bare(reading.text[start:end])
        if seen != want and abs(len(seen) - len(want)) > 3:
            faults.append(
                f'the highlight of "{" ".join(words)}" covers "{seen[:60]}..." ({len(seen)} letters), not "{want[:60]}..." ({len(want)})'
            )
    return found, whole, faults


def tables(folder: Path) -> tuple[int, int]:
    """How many rows of the tables are phrases of their own, each with its source alone, and with the cells beside it."""
    titles, found, whole = {work[0]: work[2] for work in WORKS}, 0, 0
    works = "\n".join(
        f"\\bibitem[{named(work)}({work[4]})]{{{work[0]}}} {entry_of(work, {'style': 'authors'})}" for work in WORKS
    )
    for name, (begin, head, row, end) in TABLES.items():
        for style, columns in (("authors", 1), ("authors", 2), ("numbers", 1), ("numbers", 2)):
            rows = [
                row.replace("CITET", f"\\citet{{{r[0]}}}")
                .replace("CITEP", f"\\citep{{{r[0]}}}")
                .replace("{1}", r[1])
                .replace("{2}", r[2])
                .replace("{3}", r[3])
                for r in ROWS
            ]
            text = "\n".join(
                [
                    f"\\documentclass[{'10pt,twocolumn' if columns == 2 else '11pt'}]{{article}}\\usepackage[{'authoryear,round' if style == 'authors' else 'numbers,square'}]{{natbib}}",
                    "\\usepackage{booktabs,tabularx}\\begin{document}The text before the table speaks of old "
                    "drivers \\citep{fox}.",
                    "\\begin{table}[h]\\caption{What others have found}\\centering",
                    begin,
                    head,
                    *rows,
                    end,
                    "\\end{table}",
                    "The text after the table speaks of the cold winters \\citep{virtanen}.",
                    "\\begin{thebibliography}{99}",
                    works,
                    "\\end{thebibliography}\\end{document}",
                ]
            )
            reading = files.read(name, typeset(text, folder, f"table {name} {style} {columns}"))
            parsed = manuscript.parse(reading)
            said = [
                (
                    " ".join(reading.text[slice(*p["at"])].split()),
                    "head" in p,
                    {
                        key
                        for key, title in titles.items()
                        for c in p["cites"]
                        for n in parsed["cites"][c]["found"]
                        if title in parsed["sources"][n]["text"]
                    },
                )
                for p in parsed["phrases"]
                if p["cites"]
            ]
            want = [(r[0], [r[k].split(" of ")[0].split(",")[0] for k in (1, 2, 3) if f"{{{k}}}" in row]) for r in ROWS]
            good = [
                key
                for key, cells in want
                if [keys for text, is_row, keys in said if key in keys] == [{key}]
                and any(is_row and keys == {key} and all(cell in text for cell in cells) for text, is_row, keys in said)
            ]
            around = all(
                any(text.startswith(f"The text {side} the table") and keys == {key} for text, _, keys in said)
                for side, key in (("before", "fox"), ("after", "virtanen"))
            )
            found, whole = found + len(good) + around, whole + len(ROWS) + 1
            print(
                f"{len(good):>3} of {len(ROWS)}  a table, {name}, {style}, {columns} column{'s' * (columns > 1)}"
                + ("" if around else "\n        the text around it is not whole"),
                flush=True,
            )
    return found, whole


def main() -> int:
    words = sys.argv[1:]
    keep = words[words.index("--keep") + 1] if "--keep" in words else ""
    words = [w for i, w in enumerate(words) if w != "--keep" and (i == 0 or words[i - 1] != "--keep")]
    total = [0, 0]
    with tempfile.TemporaryDirectory(prefix="sayswhere-latex-") as folder:
        place = Path(keep or folder)
        place.mkdir(parents=True, exist_ok=True)
        chosen = {name: how for name, how in layouts().items() if all(word in name for word in words)}
        for name, how in chosen.items():
            found, whole, faults = check(name, how, place)
            total[0] += found
            total[1] += whole
            print(f"{found:>3} of {whole}  {name}" + "".join(f"\n        {fault}" for fault in faults), flush=True)
        rows = tables(place) if not words else (0, 0)
    print(
        f"\n{total[0]} of {total[1]} citations found their entry, in {len(chosen)} layouts"
        + (
            f"; {rows[0]} of {rows[1]} rows of tables, and the texts around them, are as they should be"
            if rows[1]
            else ""
        )
    )
    return 0 if total[0] == total[1] and rows[0] == rows[1] else 1


if __name__ == "__main__":
    raise SystemExit(main())
