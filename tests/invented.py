# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""How often SaysWhere tells of a reference that is made up, and how often of a real one, beside what others have published on the
very same references. It needs a network, and hours the first time, for Crossref answers one reference after another, so it is not
one of the unit tests:

    python tests/invented.py                 every set: gesis, chatgpt, neurips, citeaudit, changed, mixed, misplaced, misspelt, before
    python tests/invented.py gesis chatgpt   these sets
    python tests/invented.py changed 600     so many references of each, drawn by lot, the same ones every time
    python tests/invented.py --wrong gesis   and each reference that was judged otherwise than its set does

Each set is downloaded once and checked against its fingerprint. What the services answer is kept in ~/.sayswhere/benchmark, so that
a run that was stopped goes on where it was, and another one takes a minute. The requests are signed with the e-mail that SaysWhere
has, and OpenAlex is asked if it has a key; without an e-mail Crossref is asked at the pace that it allows to anybody.

A reference counts as told of when the window says that something is wrong with it (doubts.wrong_with). The line "with small things"
adds what is only a little otherwise than its work (doubts.slips): a name, a word of the title, the year. Books, reports and web
pages that nobody has are to be looked up by hand; that is no reproach, and does not count, but how many there are is said as well."""

from __future__ import annotations

import csv
import hashlib
import html
import io
import json
import math
import random
import re
import sqlite3
import sys
import threading
import time
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sayswhere import home  # noqa: E402
from sayswhere.catalogues.services.service import Service  # noqa: E402
from sayswhere.catalogues.works import Works  # noqa: E402
from sayswhere.net.gate import Gate  # noqa: E402
from sayswhere.references.comparing.journals import may_be_one  # noqa: E402
from sayswhere.references.reading.kinds import is_paper  # noqa: E402
from sayswhere.references.reading.numbers import identifiers  # noqa: E402
from sayswhere.references.reading.places import journal_in, place_in  # noqa: E402
from sayswhere.references.reading.titles import title_at  # noqa: E402
from sayswhere.references.telling import doubts  # noqa: E402
from sayswhere.sources.reader import Reader  # noqa: E402

RAW = "https://raw.githubusercontent.com/"
CITEAUDIT = (
    RAW + "shiiiikw/CiteAudit/99744f032ad3b42a1d09929ddcf7f3379e7320d5/data/benchmark.json",
    "0bf0a7b23d13f2ee355ee0742ffadf9b8bf7f8c025226dc9363d8ea012b1bae5",
)
SETS = {  # a set: what it is, where it is, its fingerprint
    "gesis": (
        "104 references of three papers, each checked by hand (Badalova and Mayr 2026, CC BY 4.0)",
        "https://zenodo.org/records/24762550/files/manual_reference_verification_dataset.csv?download=1",
        "md5:80fe4054970541b0f5a16d86678b99d8",
    ),
    "chatgpt": (
        "341 journal articles that ChatGPT cited, in 42 subjects, each checked by hand (Walters and Wilder 2023, "
        "as HALLMARK has them, MIT)",
        RAW
        + "rpatrik96/hallmark/848b453eb37c5cabeaa5ed73c2865e0f95af52c6/data/v1.2/supplement_chatgpt_citations.jsonl",
        "eb17181ee0a4a2225b8a80a3192b88f0e49781069ad448d22be05600450e0c94",
    ),
    "neurips": (
        "100 made-up references that GPTZero found in papers of NeurIPS 2025 (as AtomGPT has them, Apache 2.0)",
        RAW + "atomgptlab/hallucination_detector/1e4140b123a622bd5bf0117d126aa6b30258da30/data/neurips2025_hallucinated"
        ".json",
        "becb494b7f469f7aff12f55aaa2363a0a27351b4ccff724500a43344d0fc9ca9",
    ),
    "citeaudit": ("references out of real papers, each checked by hand (CiteAudit, arXiv:2602.23452)", *CITEAUDIT),
    "changed": (
        "references of which a program has changed two in five a little: a word of the title, an author, the "
        "year (the other part of CiteAudit)",
        *CITEAUDIT,
    ),
    "mixed": (
        "references put together out of real ones: the people of one paper, the title of another, or two halves "
        "of titles, and the place of a third (CiteAudit)",
        *CITEAUDIT,
    ),
    "misplaced": (
        "right references out of real papers, each with the journal, the volume, the pages and the year of "
        "another of the same year (CiteAudit)",
        *CITEAUDIT,
    ),
    "misspelt": (
        "right references out of real papers, with mistakes of the pen put into every third word of the title "
        "and into the names (CiteAudit)",
        *CITEAUDIT,
    ),
    "before": (
        "references out of papers of every field that came out before 2022, when no language model wrote them, "
        "and that give no number of the work (Crossref)",
        "https://api.crossref.org/works",
        "",
    ),
}
# What others have published on these sets: made-up references told of and missed, real ones told of and let pass
OTHERS = {
    "gesis": {
        "RefChecker": (34, 2, 34, 34),
        "Hallucinator": (30, 6, 27, 41),
        "CheckIfExist": (31, 5, 34, 34),
        "HalluCiteChecker": (18, 18, 20, 48),
        "HalRef": (27, 9, 50, 18),
        "BibCheck": (15, 21, 17, 51),
    },
    "chatgpt": {"bibtex-updater 1.4": (157, 12, 13, 159)},
    "neurips": {"GPTZero, whose list it is": (100, 0, 0, 0), "AtomGPT": (94, 6, 0, 0)},
    "citeaudit": {
        "GPTZero": (338, 129, 1358, 1531),
        "GPT-5.2": (366, 101, 1379, 1510),
        "Claude Sonnet 4.5": (349, 118, 756, 2133),
        "Gemini 3 Pro": (351, 116, 412, 2477),
        "CiteAudit, with Google and an LLM": (444, 23, 149, 2740),
        "CiteAnchor, with Google and an LLM": (378, 89, 54, 2835),
    },
    "changed": {
        "GPTZero": (1809, 691, 623, 2963),
        "GPT-5.2": (2284, 216, 0, 3586),
        "Claude Sonnet 4.5": (2475, 25, 3364, 222),
        "Gemini 3 Pro": (1879, 621, 511, 3075),
        "CiteAudit, with Google and an LLM": (2428, 72, 136, 3450),
    },
}
# of 256 references, by the first byte of their fingerprint: the rules were written while looking at these, so they are
# left out
TUNED = {"citeaudit": 64, "changed": 64, "mixed": 64, "misplaced": 64, "misspelt": 64, "before": 128}
# which paper, which of its references, and the beginning of its fingerprint
BEFORE = Path(__file__).with_name("before.tsv")


# ---- the sets
# ------------------------------------------------------------------------------------------------------------


def fetched(name: str, folder: Path) -> bytes:
    _, url, mark = SETS[name]
    file = folder / f"{Path(urlsplit(url).path).name}"
    if not file.is_file():
        with urllib.request.urlopen(
            urllib.request.Request(url, headers={"User-Agent": "SaysWhere benchmark"}), timeout=120
        ) as answer:
            file.write_bytes(answer.read())
    kind, _, digest = mark.rpartition(":")
    if hashlib.new(kind or "sha256", file.read_bytes()).hexdigest() != digest:
        raise SystemExit(f"{file} is not the file that it should be: remove it, and try again")
    return file.read_bytes()


def drawn(folder: Path) -> list[str]:
    """The references of the set "before", in the words that the publishers of these papers gave to Crossref."""
    file, wanted = (
        folder / "before.json",
        [line.split("\t") for line in BEFORE.read_text(encoding="utf-8").splitlines()],
    )
    if not file.is_file():
        have = {}
        for n in range(0, len(wanted), 40):
            query = urlencode(
                {
                    "filter": ",".join(f"doi:{doi}" for doi, _, _ in wanted[n : n + 40]),
                    "rows": 40,
                    "select": "DOI,reference",
                }
            )
            with urllib.request.urlopen(
                urllib.request.Request(f"{SETS['before'][1]}?{query}", headers={"User-Agent": "SaysWhere benchmark"}),
                timeout=120,
            ) as answer:
                have.update(
                    {work["DOI"].lower(): work.get("reference") or [] for work in json.load(answer)["message"]["items"]}
                )
            time.sleep(1)
        said = [
            plain(have[doi.lower()][int(n)].get("unstructured", ""))
            for doi, n, _ in wanted
            if len(have.get(doi.lower(), ())) > int(n)
        ]
        file.write_text(
            json.dumps(
                [one for one in said if mark(one)[:12] in {digest for _, _, digest in wanted}], ensure_ascii=False
            ),
            encoding="utf-8",
        )
    out = json.loads(file.read_text(encoding="utf-8"))
    if len(out) < len(wanted):
        print(f"{len(wanted) - len(out)} of the {len(wanted)} references are no longer at Crossref as they were")
    return out


def plain(said: str) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", said)).split())


def references(name: str, folder: Path) -> list[tuple[str, bool]]:
    """The references of a set, each with whether it is real, in the order of their fingerprints, which is that of a
    lot."""
    data = fetched(name, folder) if name != "before" else b""
    if name == "before":
        rows = [(said, True) for said in drawn(folder) if not tuned(name, said)]
    elif name == "gesis":
        rows = [
            (row["reference"], row["manual_label"] == "verified")
            for row in csv.DictReader(io.StringIO(data.decode("utf-8-sig")))
        ]
    elif name == "chatgpt":
        rows = [
            (written(row["fields"]), row["label"] == "VALID")
            for row in map(json.loads, data.decode("utf-8").splitlines())
        ]
    else:
        kind = {
            "citeaudit": "realworld",
            "changed": "generated",
            "mixed": "realworld",
            "misplaced": "realworld",
            "misspelt": "realworld",
        }.get(name)
        rows = [
            (row["citation"], bool(row["GT"]))
            for row in json.loads(data)["data"]
            if not kind or row["source_type"] == kind and not tuned(name, row["citation"])
        ]
    rows.sort(key=lambda row: mark(row[0])[2:])
    if name == "misspelt":
        return [(wrong, True) for said, real in rows if real and (wrong := misspelt(said))][:200]
    if name == "misplaced":
        return [(said, False) for said in misplaced([said for said, real in rows if real])]
    return [(said, False) for said in mixed([said for said, real in rows if real])] if name == "mixed" else rows


def misplaced(right: list[str]) -> list[str]:
    """Up to two hundred references as an author mixes up two of his own: the people and the title of one paper, and the
    journal, the volume, the pages and the year of another of the same year."""
    parts = [
        (said[: at[1]].rstrip(" .,"), said[at[1] :].lstrip(" .,"), *journal_in(said))
        for said in right
        if not identifiers(said) and all(place_in(said)) and (at := title_at(said))
    ]
    others = [
        next((one[1] for one in parts[n + 1 :] + parts[:n] if one[3] == year and not may_be_one(one[2], name)), "")
        for n, (_, _, name, year) in enumerate(parts)
    ]
    return [f"{begun}{'' if begun[-1] in '?!' else '.'} {place}" for (begun, *_), place in zip(parts, others) if place][
        :200
    ]


def mixed(right: list[str]) -> list[str]:
    """Two hundred references that a language model might make up out of real ones: the people of one paper, the title
    of another and the journal, the pages and the year of a third; in every other one the title is two halves of two."""
    parts = [
        (said[: at[0]], said[slice(*at)], said[at[1] :])
        for said in right
        if is_paper(said) and not identifiers(said) and (at := title_at(said))
    ]
    parts = [
        one
        for one in parts
        if one[0].strip()[-1:] == "."
        and one[2][:1] == "."
        and re.search(r"\b(?:19|20)\d\d\b", one[2])
        and not re.search(r"\d", one[0])
        and len(one[1].split()) > 5
    ]
    out, most = [], min(200, len(parts) // 4)
    for n in range(most):
        (people, *_), (_, title, _), (*_, place), (_, other, _) = (parts[n + most * k] for k in range(4))
        half, rest = title.split(), other.split()
        out.append(
            people + (title if n % 2 else " ".join(half[: (len(half) + 1) // 2] + rest[len(rest) // 2 :])) + place
        )
    return out


def misspelt(entry: str) -> str:
    """A reference to a paper, without its number, with a letter left out, changed, or in the place of the next one: in
    every third word of its title, three at least, and in the names of the first people; "" for one that has too few
    words for it."""
    drawn, at = random.Random(mark(entry)), title_at(entry)
    if not at or identifiers(entry) or not is_paper(entry):
        return ""

    def slip(word: str) -> str:
        n, how = drawn.randrange(1, len(word) - 1), drawn.randrange(3)
        return word[:n] + (
            word[n + 1 :]
            if not how
            else word[n + 1] + word[n] + word[n + 2 :]
            if how == 1
            else drawn.choice("aeiourstln") + word[n + 1 :]
        )

    title, names = (
        [*re.finditer(r"[^\W\d_]{5,}", entry[slice(*at)])],
        [*re.finditer(r"[^\W\d_]{5,}", entry[: at[0]])][:4],
    )
    if len(title) < 4:
        return ""
    chosen = [(at[0] + one.start(), one[0]) for one in drawn.sample(title, max(3, len(title) // 3))] + [
        (one.start(), one[0]) for one in names
    ]
    for start, word in sorted(chosen, reverse=True):
        entry = entry[:start] + slip(word) + entry[start + len(word) :]
    return entry


def mark(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def written(fields: dict) -> str:
    """A reference as ChatGPT was asked to write it, in the style of the APA: the set keeps its parts but for the volume
    and the pages."""
    people = [one.strip() for one in fields["author"].split(" and ")]
    more = "others" in people
    turned = [
        f"{one.split()[-1]}, {' '.join(one.split()[:-1])}" if len(one.split()) > 1 else one
        for one in people
        if one != "others"
    ]
    said = ", ".join(turned) + ", et al." if more else ", & ".join(filter(None, (", ".join(turned[:-1]), turned[-1])))
    return f"{said} ({fields['year']}). {fields['title']}. {fields['journal']}."


def tuned(name: str, text: str) -> bool:
    return int(mark(text)[:2], 16) < TUNED[name]


# ---- what the services answer, kept
# ----------------------------------------------------------------------------------------


class Kept:
    """The answers of the services, each kept under its question, without what signs it."""

    def __init__(self, file: Path):
        self.db, self.lock = sqlite3.connect(file, check_same_thread=False), threading.Lock()
        self.db.execute("create table if not exists answers (asked text primary key, status integer, body blob)")

    @staticmethod
    def name(url: str) -> str:
        parts = urlsplit(url)
        return urlunsplit(
            (
                *parts[:3],
                urlencode(
                    [
                        (k, v)
                        for k, v in parse_qsl(parts.query, keep_blank_values=True)
                        if k not in ("mailto", "email", "api_key")
                    ]
                ),
                "",
            )
        )

    def over(self, get):
        """Service.get, which asks only what was not asked before; an answer that is none is not kept."""

        def kept(service, url, *more, **named):
            with self.lock:
                found = self.db.execute(
                    "select status, body from answers where asked = ?", (self.name(url),)
                ).fetchone()
            if found:
                return service._ended(found[0], body=found[1])
            status, body = get(service, url, *more, **named)
            if not service.trouble:
                with self.lock:
                    self.db.execute("insert or replace into answers values (?, ?, ?)", (self.name(url), status, body))
                    self.db.commit()
            return status, body

        return kept


# ---- what SaysWhere says
# -----------------------------------------------------------------------------------------------------


def verdict(reader: Reader, entry: str) -> tuple[str, list[str]]:
    """What the window tells of a reference: "wrong", "small", "by hand" or "" for nothing; and in which words."""
    for left in (2, 1, 0):
        item, _, _ = reader.finder.identify({"text": entry, "ids": identifiers(entry), "listed": True})
        if not doubts.unanswered(item) or not left:
            break
        time.sleep(60)
        reader.wake()
    for kind, said in (
        ("wrong", doubts.wrong_with(item, entry)),
        ("small", doubts.slips(item, entry)),
        ("by hand", [doubts.unfound(item, entry)]),
    ):
        if any(said):
            return kind, said
    return "unknown" if item.get("unreached") else "", [item["unreached"]] if item.get("unreached") else []


def between(part: int, whole: int) -> str:
    """The 95 % interval of a share, after Wilson. The sets are drawn from few papers, so the true one is wider."""
    if not whole:
        return ""
    z, p = 1.96, part / whole
    middle, half = p + z * z / (2 * whole), z * math.sqrt(p * (1 - p) / whole + z * z / (4 * whole * whole))
    return f"{100 * max(0.0, middle - half) / (1 + z * z / whole):.0f}\u2013{100 * (middle + half) / (1 + z * z / whole):.0f}"


def line(name: str, told: int, missed: int, alarms: int, passed: int) -> str:
    def of(part, whole):
        return f"{100 * part / whole:5.1f} ({between(part, whole)})" if whole else "      \u2013"

    both = alarms + passed > 0  # of a set without real references nothing is known but how many it tells of
    shares = of(told, told + missed), of(alarms, alarms + passed), of(told, (told + alarms) * both)
    return (
        f"  {name:38} "
        + "".join(f"{one:17}" for one in shares)
        + (f"{2 * told / max(1, 2 * told + alarms + missed):5.2f}" if both else "    \u2013")
    )


def measure(name: str, reader: Reader, folder: Path, most: int, wrong: bool) -> None:
    rows, count, said = references(name, folder)[:most], Counter(), []
    print(f"\n{name}: {'' if SETS[name][0][0].isdecimal() else f'{len(rows)} '}{SETS[name][0]}", flush=True)
    with ThreadPoolExecutor(12) as pool:
        for n, ((entry, real), (kind, why)) in enumerate(
            zip(rows, pool.map(lambda row: verdict(reader, row[0]), rows)), 1
        ):
            count[real, kind] += 1
            said.append((entry, real, kind, why))
            if n % 50 == 0:
                print(f"  {n} of {len(rows)}", end="\r", file=sys.stderr, flush=True)

    def total(real, *kinds):
        return sum(n for (r, kind), n in count.items() if r is real and kind in kinds)

    print(f"  {'':38} {'made up, told':16} {'real, told':16} {'told, made up':16} {'F1':>5}")
    for label, kinds in (("SaysWhere", ("wrong",)), ("SaysWhere, with small things", ("wrong", "small"))):
        others = {"wrong", "small", "by hand", ""} - {*kinds}
        print(line(label, total(False, *kinds), total(False, *others), total(True, *kinds), total(True, *others)))
    for other, numbers in OTHERS.get(name, {}).items():
        print(line(other, *numbers))
    every = Counter(real for _, real, _, _ in said)
    print(
        f"  to be looked up by hand: {total(False, 'by hand')} of the {every[False]} made up"
        + (f", {total(True, 'by hand')} of the {every[True]} real" if every[True] else "")
    )
    if unknown := total(True, "unknown") + total(False, "unknown"):
        print(f"  {unknown} could not be checked, for a service did not answer, and are not counted: run it once more")
    for entry, real, kind, why in said if wrong else ():
        if (kind == "wrong") == real:
            print(f"\n  {'real' if real else 'made up'}, {kind or 'nothing told'}: {entry}\n    {'; '.join(why)}")


def main() -> int:
    chosen = [one for one in sys.argv[1:] if not one.startswith("-") and not one.isdecimal()] or list(SETS)
    most = min((int(one) for one in sys.argv[1:] if one.isdecimal()), default=1_000_000)
    if unknown := set(chosen) - set(SETS):
        raise SystemExit(f"no such set: {', '.join(unknown)}; there are {', '.join(SETS)}")
    folder, settings = home.folder() / "benchmark", home.settings()
    folder.mkdir(exist_ok=True)
    works = Works(settings["email"] or "https://github.com/SergeyChere/sayswhere", settings["openalex_key"])
    crossref, openalex = works.services.crossref, works.services.openalex
    if not crossref.signed:  # what Crossref allows to anybody: one request at a time, one a second
        crossref.searches.gate = crossref.works.gate = Gate(1.0, 1)
        crossref.searches.timeout = crossref.works.timeout = 90
    Service.get = Kept(folder / "answers.sqlite").over(Service.get)
    print(
        f"Percent, with the 95 % interval. OpenAlex is {'asked' if openalex.key else 'not asked, for SaysWhere has no key of it'}."
    )
    for name in chosen:
        measure(name, Reader(works.mail, works=works), folder, most, "--wrong" in sys.argv)
    return 0


if __name__ == "__main__":
    sys.exit(main())
