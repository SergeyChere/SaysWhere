# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""How often the right place is among those shown: measured on citations that people checked.

    python -m waldoc corpus

Sarol and others (2024) took 100 biomedical papers and 3,063 sentences that cite them; people read each cited paper and
marked the sentences that bear on the citing one. For 2,441 of the citations at least one sentence is marked: how often is
one of them among the first 1, 3, 5, 10 or 20 places? They also said whether the citing sentence is true to the paper, and
a reviewer looks for those that are not: their places are found less often, for they share fewer words with the source. The
corpus (github.com/ScienceNLP-Lab/Citation-Integrity, MIT, 8 MB) is downloaded once, each file checked against its
fingerprint. The command fails when a number falls by more than a point."""

from __future__ import annotations

import hashlib
import json
import re
import urllib.request
from pathlib import Path

from .sentences import keys, scores

FROM = "https://raw.githubusercontent.com/ScienceNLP-Lab/Citation-Integrity/e9823957bb263db9ae402351b76d88ff1a723712/Data/multivers-format/"
FILES = {"corpus.jsonl": "59f2309e1124c9d2ef8240d9c725e1a9377ced43ae34a13f222c7c42d40d8167",
         "claims-train.jsonl": "48984603853be69710e212529444de938dbc04fd1fb61b2bdc53bbdcdeb83167",
         "claims-dev.jsonl": "f7b6def22db00a74d6447dbdca4299d60d3773fa4d221065a26b85af1bc8d81a",
         "claims-test.jsonl": "a7ede7a9feca1601c775de2ce56a8c8b7560806fc4e230172fcf0bfc5a452365"}
MARK = re.compile(r"<\|(?:multi_|other_)?cit\|>")  # where a reference stood in the citing sentence
EMPTY = re.compile(r"\s*[\[(][\s,;\u2013-]*[\])]")  # the brackets that a mark leaves behind
ALL, RIGHT, WRONG, OPPOSITE = "all", "that are true to the paper", "with an error", "that say the opposite of the paper"
WAS = {ALL: {1: 24.3, 3: 41.6, 5: 49.9, 10: 63.2, 20: 77.1},  # percent, on 29 December 2026; in Minga it was 24.1, 39.1, 47.9, 61.2, 75.6
       RIGHT: {10: 65.8}, WRONG: {10: 55.0}, OPPOSITE: {10: 43.5}}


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


def measure(folder: Path) -> dict[str, tuple[int, dict[int, float]]]:
    """Of each kind of citations, how many there are, and the percent with a marked sentence among the first so many places."""
    papers = {int(row["doc_id"]): [str(s).strip() for s in row["abstract"]] for row in rows(folder / "corpus.jsonl")}
    cut: dict[tuple, tuple] = {}
    found, whole = {kind: dict.fromkeys(WAS[ALL], 0) for kind in WAS}, dict.fromkeys(WAS, 0)
    for part in ("train", "dev", "test"):
        for row in rows(folder / f"claims-{part}.jsonl"):
            cited = tuple(d for d in row.get("cited_doc_ids") or [] if d in papers)
            marked = {(int(doc), int(n)) for doc, sets in (row.get("evidence") or {}).items() for one in sets for n in one.get("sentences", [])}
            if cited not in cut:
                where = [(d, n) for d in cited for n, s in enumerate(papers[d]) if 12 <= len(s) <= 1500]
                cut[cited] = where, [keys(papers[d][n]) for d, n in where]
            where, sets = cut[cited]
            if not marked & set(where):
                continue
            claim = re.sub(r"\s+([.,;:])", r"\1", " ".join(EMPTY.sub("", MARK.sub("", str(row["claim"]))).split()))
            score = scores(keys(claim), sets)
            order = [where[i] for i in sorted(range(len(score)), key=lambda i: (-score[i], i))[:max(WAS[ALL])] if score[i] > 0]
            for kind in kinds(row["evidence"]):
                whole[kind] += 1
                for k in found[kind]:
                    found[kind][k] += bool(marked & set(order[:k]))
    return {kind: (whole[kind], {k: round(100 * n / max(whole[kind], 1), 1) for k, n in found[kind].items()}) for kind in WAS}


def main(folder: Path) -> int:
    now, fell = measure(fetched(folder)), False
    print("a sentence that people marked is among the first places:")
    for kind, was in WAS.items():
        count, shares = now[kind]
        for k, before in was.items():
            down = shares[k] < before - (1 if count > 500 else 5)  # of few citations one or two make a point
            fell = fell or down
            print(f"  {k:>2}: {shares[k]:.1f}%  (it was {before:.1f}%)" + ("" if kind == ALL else f"  of the {count} citations {kind}") + ("  FELL" if down else ""))
    return int(fell)
