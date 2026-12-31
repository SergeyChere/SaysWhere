# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""How often the right place is found."""

from __future__ import annotations

import hashlib
import json
import random
import re
import urllib.request
from pathlib import Path

from ..review import BEGINNING, far
from ..text import keys, nearness, shares

FROM = (
    "https://raw.githubusercontent.com/ScienceNLP-Lab/Citation-Integrity/e9823957bb263db9ae402351b76d88ff1a723712/Dat"
    "a/multivers-format/"
)
FILES = {
    "corpus.jsonl": "59f2309e1124c9d2ef8240d9c725e1a9377ced43ae34a13f222c7c42d40d8167",
    "claims-train.jsonl": "48984603853be69710e212529444de938dbc04fd1fb61b2bdc53bbdcdeb83167",
    "claims-dev.jsonl": "f7b6def22db00a74d6447dbdca4299d60d3773fa4d221065a26b85af1bc8d81a",
    "claims-test.jsonl": "a7ede7a9feca1601c775de2ce56a8c8b7560806fc4e230172fcf0bfc5a452365",
}
OTHERS = 30  # sources beside the cited one, when the hint is measured
MARK = re.compile(r"<\|(?:multi_|other_)?cit\|>")  # where a reference stood in the citing sentence
EMPTY = re.compile(r"\s*[\[(][\s,;\u2013-]*[\])]")  # the brackets that a mark leaves behind
ALL, RIGHT, WRONG, OPPOSITE = "all", "that are true to the paper", "with an error", "that say the opposite of the paper"
# percent, on 30 December 2026; before the beginning of a paper counted more it was 24.3, 41.6, 49.9, 63.2, 77.1
WAS = {ALL: {1: 33.3, 3: 55.8, 5: 65.1, 10: 76.9, 20: 85.2}, RIGHT: {10: 81.2}, WRONG: {10: 62.8}, OPPOSITE: {10: 57.6}}
HINT = 0.1, 13.1  # percent of the right sources and of the wrong ones at which it stands, on the same day


def fetched(folder: Path) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    for name, fingerprint in FILES.items():
        file = folder / name
        if not file.is_file():
            print(f"downloading {FROM}{name}")
            with urllib.request.urlopen(FROM + name, timeout=60) as answer:
                file.write_bytes(answer.read())
        if hashlib.sha256(file.read_bytes()).hexdigest() != fingerprint:
            raise SystemExit(f"{file} is not the file this measurement was made on: delete it and run again")
    return folder


def rows(file: Path) -> list[dict]:
    return [json.loads(line) for line in file.read_text(encoding="utf-8").splitlines() if line.strip()]


def kinds(evidence: dict) -> set[str]:
    """What the people said of a citation: it is wrong if one of the marks on its evidence is not "ACCURATE"."""
    labels = {one["label"] for sets in evidence.values() for one in sets}
    return {ALL, RIGHT if labels <= {"ACCURATE"} else WRONG, *([OPPOSITE] if "CONTRADICT" in labels else [])}


def claim_of(row: dict) -> str:
    return re.sub(r"\s+([.,;:])", r"\1", " ".join(EMPTY.sub("", MARK.sub("", str(row["claim"]))).split()))


def hinted(folder: Path) -> tuple[float, float]:
    """The percent of right sources, and that of wrong ones, at which the hint stands. Which papers are the others is
    drawn by lot, the same at every measurement."""
    said = {
        int(row["doc_id"]): " ".join(str(s).strip() for s in row["abstract"]) for row in rows(folder / "corpus.jsonl")
    }
    claims = [
        (claim_of(row), tuple(row["cited_doc_ids"]))
        for part in ("train", "dev", "test")
        for row in rows(folder / f"claims-{part}.jsonl")
    ]
    papers = {}
    for ids in sorted({ids for _, ids in claims}):
        whole = " ".join(said[d] for d in ids if d in said)
        papers[ids] = keys(whole[:BEGINNING]), keys(whole)
    marked, lot = [0, 0], random.Random(0)
    for claim, own in claims if len(papers) > OTHERS + 1 else ():
        wrong, *others = lot.sample([ids for ids in papers if ids != own], OTHERS + 1)
        for n, source in enumerate((own, wrong)):
            marked[n] += bool(far(keys(claim), {ids: papers[ids] for ids in (source, *others)}, source))
    return tuple(round(100 * n / max(len(claims), 1), 1) for n in marked)


def measure(folder: Path) -> dict[str, tuple[int, dict[int, float]]]:
    """Of each kind of citations, how many there are, and the percent with a marked sentence among the first so many
    places. As in a manuscript there are other sources beside the cited one, drawn by lot, the same at every
    measurement."""
    papers = {int(row["doc_id"]): [str(s).strip() for s in row["abstract"]] for row in rows(folder / "corpus.jsonl")}
    claims = [
        (tuple(d for d in row.get("cited_doc_ids") or [] if d in papers), row)
        for part in ("train", "dev", "test")
        for row in rows(folder / f"claims-{part}.jsonl")
    ]
    cut: dict[tuple, tuple] = {}
    for cited in dict.fromkeys(cited for cited, _ in claims):
        where = [(d, n) for d in cited for n, s in enumerate(papers[d]) if 12 <= len(s) <= 1500]
        cut[cited] = where, [keys(papers[d][n]) for d, n in where]
    said, lot = {cited: set().union(*sets) for cited, (_, sets) in cut.items()}, random.Random(0)
    others = {
        cited: [said[one] for one in lot.sample([one for one in cut if one != cited], min(OTHERS, len(cut) - 1))]
        for cited in cut
    }
    found, whole = {kind: dict.fromkeys(WAS[ALL], 0) for kind in WAS}, dict.fromkeys(WAS, 0)
    for cited, row in claims:
        marked = {
            (int(doc), int(n))
            for doc, sets in (row.get("evidence") or {}).items()
            for one in sets
            for n in one.get("sentences", [])
        }
        where, sets = cut[cited]
        if not marked & set(where):
            continue
        want = keys(claim_of(row))
        score = nearness(want, sets, shares(want, others[cited]))
        order = [
            where[i] for i in sorted(range(len(score)), key=lambda i: (-score[i], i))[: max(WAS[ALL])] if score[i] > 0
        ]
        for kind in kinds(row["evidence"]):
            whole[kind] += 1
            for k in found[kind]:
                found[kind][k] += bool(marked & set(order[:k]))
    return {
        kind: (whole[kind], {k: round(100 * n / max(whole[kind], 1), 1) for k, n in found[kind].items()})
        for kind in WAS
    }


def main(folder: Path) -> int:
    now, fell = measure(fetched(folder)), False
    print("a sentence that people marked is among the first places:")
    for kind, was in WAS.items():
        count, among = now[kind]
        for k, before in was.items():
            down = among[k] < before - (1 if count > 500 else 5)  # of few citations one or two make a point
            fell = fell or down
            print(
                f"  {k:>2}: {among[k]:.1f}%  (it was {before:.1f}%)"
                + ("" if kind == ALL else f"  of the {count} citations {kind}")
                + ("  FELL" if down else "")
            )
    right, wrong = hinted(folder)
    worse = right > HINT[0] + 1 or wrong < HINT[1] - 1
    print('the hint "may be about something else" stands')
    print(
        f"  at {right:.1f}% of the right sources and at {wrong:.1f}% of the wrong ones  (it was {HINT[0]:.1f}% and {HINT[1]:.1f}%)"
        + ("  WORSE" if worse else "")
    )
    return int(fell or worse)
