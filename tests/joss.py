# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Real papers whose citations are known: the Journal of Open Source Software keeps beside each PDF the same paper marked up
(JATS), which says of every citation what it cites. How many of the sources that a paper cites are tied to its text? It needs
git, a network and a few minutes, so it is not one of the unit tests:

    git clone --depth 1 --filter=blob:none --no-checkout https://github.com/openjournals/joss-papers FOLDER
    python tests/joss.py FOLDER [HOW MANY]      so many papers, 200 if not said, spread evenly over all
    python tests/joss.py FOLDER joss.03866 ...  these papers, and what is wrong with each

The PDFs cite by author and year, and nearly every citation is a link. Where pandoc is installed, the papers are also set anew
as Word files without any links, once with the numbers of the sources in square brackets, as IEEE prints them, and once with
raised ones, as Nature does. A source that no citation was tied to is either shown to the person as not resolved, or passed over
in silence, which is the worse of the two. It fails when the share of those that are tied falls by more than a point."""

import collections
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path
from xml.etree import ElementTree

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sayswhere import citations, documents  # noqa: E402

WAS = {"PDF": 98.0, "square": 100.0, "raised": 99.2}  # percent of the sources that 200 papers cite, on 29 December 2026
LAST = 11821  # the newest paper on that day: later ones would change which are drawn
STYLE = """<style xmlns="http://purl.org/net/xbiblio/csl" class="in-text" version="1.0"><info><title>numbers</title><id>numbers</id><updated>2026-12-29T00:00:00+00:00</updated></info>
<citation collapse="citation-number"><sort><key variable="citation-number"/></sort><layout {layout}><text variable="citation-number"/></layout></citation>
<bibliography><layout suffix="."><text variable="citation-number" suffix=". "/><names variable="author" suffix=". "><name initialize-with=". " name-as-sort-order="all" sort-separator=", "/></names>
<group delimiter=", "><text variable="title"/><text variable="container-title"/><text variable="volume"/><text variable="page"/><date variable="issued"><date-part name="year"/></date><text variable="DOI" prefix="doi:"/></group></layout></bibliography></style>"""
NUMBERS = {"square": 'prefix="[" suffix="]" delimiter=", "', "raised": 'vertical-align="sup" delimiter=","'}


# ---- what a paper cites --------------------------------------------------------------------------------------------


def bare(text: str) -> str:
    text = (
        unicodedata.normalize("NFKD", text)
        .lower()
        .replace("ß", "ss")
        .replace("ø", "o")
        .replace("ł", "l")
        .replace("ı", "i")
    )
    return re.sub(r"[^a-z0-9]", "", text)


def words_of(element) -> str:
    return " ".join("".join(element.itertext()).split()) if element is not None else ""


def marked_up(file: Path) -> tuple[dict[str, dict], list[tuple[str, list[str]]]]:
    """The works that a paper lists, by their keys, and its citations: the words of each, and the keys that it means."""
    root, works, cites = ElementTree.parse(file).getroot(), {}, []
    for ref in root.iter("ref"):
        about = next((child for child in ref if child.tag in ("element-citation", "mixed-citation")), None)
        if about is not None:
            title = next(
                filter(None, (words_of(about.find(name)) for name in ("article-title", "chapter-title", "source"))), ""
            )
            people = [
                {"family": words_of(name.find("surname")), "given": words_of(name.find("given-names"))}
                if name.find("surname") is not None
                else {"literal": words_of(name)}
                for name in about.iter()
                if name.tag in ("name", "string-name", "collab")
            ]
            doi, year = (
                next((words_of(one) for one in about.iter("pub-id") if one.get("pub-id-type") == "doi"), ""),
                words_of(about.find("year"))[:4],
            )
            works[ref.get("id", "")] = {
                "title": bare(re.sub(r"\\[a-z]+", " ", title)),
                "first": bare(next(iter(people[0].values()))) if people else "",
                "year": year,
                "doi": doi.lower(),
                "as it is": {
                    "id": ref.get("id", "").removeprefix("ref-"),
                    "type": "article-journal",
                    "title": title,
                    "author": people,
                    "container-title": words_of(about.find("source")),
                    "DOI": doi,
                    "volume": words_of(about.find("volume")),
                    "page": words_of(about.find("fpage")),
                    **({"issued": {"date-parts": [[int(year)]]}} if year.isdecimal() else {}),
                },
            }
    for one in root.iter("xref"):
        if one.get("ref-type") == "bibr" and (keys := [key for key in one.get("rid", "").split() if key in works]):
            cites.append((words_of(one), keys))
    return works, cites


def entries(sources: list[dict], works: dict[str, dict]) -> dict[int, set[str]]:
    """Which works the entries are that SaysWhere has read: a whole entry has the title of its work, or its DOI. A title
    of one short word, "Pip", stands in many entries, so there the author and the year have to be the work's as well."""
    texts, out = [bare(one["text"]) for one in sources], {}
    for key, work in works.items():
        title = work["title"][:50]

        def beside(n):
            return work["first"] in texts[n][:90] and work["year"] in texts[n]

        fit = [n for n, text in enumerate(texts) if title and title in text and (len(title) > 8 or beside(n))] or [
            n for n, one in enumerate(sources) if work["doi"] and one["ids"].get("doi", "").lower() == work["doi"]
        ]
        for n in [n for n in fit if beside(n)] or fit:
            out.setdefault(n, set()).add(key)
    return out


# ---- what SaysWhere makes of it
# ---------------------------------------------------------------------------------------


def read(name: str, data: bytes, works: dict, cites: list) -> dict | None:
    """How many sources are cited, how many of them are tied to the text or shown as not resolved, and what is wrong:
    the sources that were passed over in silence, and the citations that lead to somebody else's work. None where the
    marked-up paper is another one than the PDF, which happens."""
    reading = documents.read(name, data)
    whole = bare(reading.text)
    if 2 * sum(work["title"][:30] in whole for work in works.values()) < len(works):
        return None
    parsed = citations.parse(reading)
    # and what each citation means, by its words
    which, meant = entries(parsed["sources"], works), collections.defaultdict(set)
    for words, keys in cites:
        meant[bare(words)].update(keys)
    tied, asked, astray = set(), set(), []
    for cite in parsed["cites"]:
        if cite["how"] == "address" and not parsed["list"]:
            continue  # the DOI of an entry, in a list that was taken for text: some papers have no heading above it
        led = {key for n in cite["found"] for key in which.get(n, ())}
        words = " ".join(reading.text[slice(*cite["at"])].split())
        if citations.state_of(cite) != "found":
            asked |= led | {
                key
                for key, work in works.items()
                if work["first"] and work["first"] in bare(cite["written"]) and work["year"] in words
            }
            continue
        tied |= led
        # "2018a": the marked-up paper may give the letters in another order
        lettered = re.search(r"(?:\d{4}|n\.d\.-)[a-h]\b", words)
        if (
            led
            and re.search(r"[^\W\d_]{3}", words)
            and not lettered
            and meant.get(bare(words))
            and not led & meant[bare(words)]
        ):
            astray.append(f"{words} -> {parsed['sources'][cite['found'][0]]['text'][:60]}")
    # by nothing else can its entry be told
    cited = {key for _, keys in cites for key in keys if works[key]["title"] or works[key]["doi"]}
    return {
        "cited": len(cited),
        "tied": len(cited & tied),
        "asked": len(cited & asked - tied),
        "lost": sorted(cited - tied - asked),
        "astray": astray,
    }


def grouped(inlines: list) -> list:
    """The citations of a passage as an author would write them for numbers: "(A; B)", each of them a link of its own in
    the marked-up paper, is one citation of two works, without the brackets."""
    out: list = []
    rest = list(inlines)
    while rest:
        one = rest.pop(0)
        if one["t"] == "Cite" and out and out[-1]["t"] == "Str" and out[-1]["c"].endswith("("):
            works, n = list(one["c"][0]), 0
            while True:
                between = next(
                    (
                        k
                        for k in range(n, len(rest))
                        if not (
                            rest[k]["t"] in ("Space", "SoftBreak")
                            or rest[k] in ({"t": "Str", "c": ";"}, {"t": "Str", "c": ","})
                        )
                    ),
                    len(rest),
                )
                if between == n or between == len(rest) or rest[between]["t"] != "Cite":
                    break
                works, n = works + rest[between]["c"][0], between + 1
            if n < len(rest) and rest[n]["t"] == "Str" and rest[n]["c"].startswith(")"):
                before, after = out.pop()["c"][:-1], rest[n]["c"][1:]
                out += [
                    *([{"t": "Str", "c": before}] if before else []),
                    {"t": "Cite", "c": [works, one["c"][1]]},
                    *([{"t": "Str", "c": after}] if after else []),
                ]
                rest = rest[n + 1 :]
                continue
        out.append(one)
    return out


def rewritten(part):
    if isinstance(part, dict):
        return {key: rewritten(value) for key, value in part.items()}
    if isinstance(part, list):
        part = [rewritten(one) for one in part]
        return grouped(part) if any(isinstance(one, dict) and one.get("t") == "Cite" for one in part) else part
    return part


def as_word(jats: Path, works: dict, form: str) -> bytes:
    """The paper as a Word file that cites by numbers."""

    def pandoc(*how, **more):
        return subprocess.run(
            ["pandoc", *how], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=120, check=True, **more
        ).stdout

    with tempfile.TemporaryDirectory(prefix="sayswhere-joss-") as folder:
        style = Path(folder) / "numbers.csl"
        style.write_text(STYLE.replace("{layout}", NUMBERS[form]), encoding="utf-8")
        listed = Path(folder) / "works.json"  # pandoc itself finds them in half of the papers
        listed.write_text(json.dumps([work["as it is"] for work in works.values()]), encoding="utf-8")
        paper = rewritten(json.loads(pandoc("-f", "jats", "-t", "json", "-s", str(jats.resolve()))))
        paper["meta"].pop("references", None)
        return pandoc(
            "-f",
            "json",
            "-t",
            "docx",
            "--citeproc",
            "--csl",
            str(style),
            "--bibliography",
            str(listed),
            "-M",
            "reference-section-title=References",
            "-o",
            "-",
            input=json.dumps(paper).encode(),
            cwd=folder,
        )


def one_paper(folder: Path, forms: list[str], name: str) -> dict[str, dict]:
    file, out = folder / name / f"10.21105.{name}.jats", {}
    try:
        works, cites = marked_up(file)
    except ElementTree.ParseError:
        return {}
    for form in forms if cites else ():
        try:
            data = file.with_suffix(".pdf").read_bytes() if form == "PDF" else as_word(file, works, form)
        except (OSError, subprocess.SubprocessError):
            continue  # pandoc cannot read this one
        if found := read(
            "paper.pdf" if form == "PDF" else "paper.docx",
            data,
            works,
            cites if form == "PDF" else [("", keys) for _, keys in cites],
        ):
            out[form] = found
    return out


# ---- the papers ----------------------------------------------------------------------------------------------------


def drawn(folder: Path, words: list[str]) -> list[str]:
    """The papers that are named, or so many of all those that have both files, spread evenly."""
    names = [word for word in words if word.startswith("joss.")]
    listed = subprocess.run(
        ["git", "-C", str(folder), "ls-tree", "-r", "--name-only", "HEAD"],
        stdout=subprocess.PIPE,
        text=True,
        check=True,
    ).stdout
    kinds = collections.Counter(m[1] for m in re.finditer(r"^(joss\.\d+)/10\.21105\.\1\.(?:jats|pdf)$", listed, re.M))
    both = sorted(name for name, count in kinds.items() if count == 2 and int(name[5:]) <= LAST)
    many = min(int(next((word for word in words if word.isdecimal()), 200)), len(both))
    names = names or [both[n * len(both) // many] for n in range(many)]
    files = [f"{name}/10.21105.{name}.{kind}" for name in names for kind in ("jats", "pdf")]
    missing = [file for file in files if not (folder / file).is_file()]
    if missing:
        print(f"fetching {len(missing)} files", flush=True)
        subprocess.run(
            ["git", "-c", "gc.auto=0", "-C", str(folder), "restore", "--source=HEAD", "--pathspec-from-file=-"],
            input="\n".join(missing),
            text=True,
            check=True,
        )
    return names


def main() -> int:
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    folder, words = Path(sys.argv[1]), sys.argv[2:]
    names, named = drawn(folder, words), any(word.startswith("joss.") for word in words)
    forms, fell = ["PDF", *(NUMBERS if shutil.which("pandoc") else ())], False
    with ProcessPoolExecutor(os.cpu_count()) as pool:
        papers = dict(zip(names, pool.map(partial(one_paper, folder, forms), names, chunksize=4)))
    for form in forms:
        read_ = {name: out[form] for name, out in papers.items() if form in out}
        total = {
            key: sum(out[key] if isinstance(out[key], int) else len(out[key]) for out in read_.values())
            for key in ("cited", "tied", "asked", "lost", "astray")
        }
        share = 100 * total["tied"] / max(total["cited"], 1)
        if named:
            for name, out in read_.items():
                print(
                    "".join(
                        f"{name}, {form}: {what}\n"
                        for what in (*(f"lost {key}" for key in out["lost"]), *out["astray"])
                    ),
                    end="",
                )
        down = not named and share < WAS[form] - 1
        fell = fell or down
        what = (
            "PDF, by author and year"
            if form == "PDF"
            else f"Word, numbers {'in square brackets' if form == 'square' else 'raised'}"
        )
        print(
            f"{what}: {len(read_)} papers cite {total['cited']} sources; {share:.1f}% are tied to the text (it was {WAS[form]:.1f}%){'  FELL' if down else ''}, "
            f"{total['asked']} are shown as not resolved, {total['lost']} are passed over in silence; {total['astray']} citations lead to another work",
            flush=True,
        )
    return int(fell)


if __name__ == "__main__":
    raise SystemExit(main())
