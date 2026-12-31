# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""How often the right place is found, on citations that people have checked."""

from __future__ import annotations

import hashlib
import json
import random
import re
import urllib.request
from collections.abc import Iterator
from pathlib import Path

from ..review import BEGINNING, far
from ..text import keys, nearness, shares

FROM = (
    "https://raw.githubusercontent.com/ScienceNLP-Lab/Citation-Integrity/e9823957bb263db9ae402351b76d88ff1a723712/"
    "Data/multivers-format/"
)
FILES = {
    "corpus.jsonl": "59f2309e1124c9d2ef8240d9c725e1a9377ced43ae34a13f222c7c42d40d8167",
    "claims-train.jsonl": "48984603853be69710e212529444de938dbc04fd1fb61b2bdc53bbdcdeb83167",
    "claims-dev.jsonl": "f7b6def22db00a74d6447dbdca4299d60d3773fa4d221065a26b85af1bc8d81a",
    "claims-test.jsonl": "a7ede7a9feca1601c775de2ce56a8c8b7560806fc4e230172fcf0bfc5a452365",
}
OTHERS = 30  # sources beside the cited one, as in a manuscript
SHORTEST, LONGEST = 12, 1500  # characters of a sentence
MARK = re.compile(r"<\|(?:multi_|other_)?cit\|>")  # where a reference stood in the citing sentence
EMPTY = re.compile(r"\s*[\[(][\s,;\u2013-]*[\])]")  # the brackets that a mark leaves behind
ALL, RIGHT, WRONG, OPPOSITE = "all", "that are true to the paper", "with an error", "that say the opposite of the paper"
# percent, on 30 December 2026; before the beginning of a paper counted more it was 24.3, 41.6, 49.9, 63.2, 77.1
WAS = {ALL: {1: 33.3, 3: 55.8, 5: 65.1, 10: 76.9, 20: 85.2}, RIGHT: {10: 81.2}, WRONG: {10: 62.8}, OPPOSITE: {10: 57.6}}
HINT = 0.1, 13.1  # percent of the right sources and of the wrong ones at which it stands, on the same day
MANY, STEP, STEP_OF_FEW = 500, 1, 5  # of few citations one or two make a point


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


class Corpus:
    """`papers`: the sentences of each; `claims`: the citations."""

    def __init__(self, folder: Path):
        found = rows(folder / "corpus.jsonl")
        self.papers = {int(row["doc_id"]): [str(said).strip() for said in row["abstract"]] for row in found}
        self.claims = [row for part in ("train", "dev", "test") for row in rows(folder / f"claims-{part}.jsonl")]


class Places:
    """How often a marked sentence is among the first places. The other sources of the manuscript are drawn by lot, the
    same at every measurement."""

    def __init__(self, corpus: Corpus):
        self.corpus = corpus
        cited = dict.fromkeys(map(self._cited, corpus.claims))
        self.sentences = {ids: [*self._sentences(ids)] for ids in cited}  # (paper, number), its words
        said = {ids: set().union(*(words for _, words in found)) for ids, found in self.sentences.items()}
        lot, size = random.Random(0), min(OTHERS, len(cited) - 1)
        self.others = {ids: [said[one] for one in lot.sample([o for o in cited if o != ids], size)] for ids in cited}

    def _cited(self, row: dict) -> tuple[int, ...]:
        return tuple(one for one in row.get("cited_doc_ids") or [] if one in self.corpus.papers)

    def _sentences(self, ids: tuple[int, ...]) -> Iterator[tuple[tuple[int, int], set[str]]]:
        for paper in ids:
            for n, said in enumerate(self.corpus.papers[paper]):
                if SHORTEST <= len(said) <= LONGEST:
                    yield (paper, n), keys(said)

    def measured(self) -> dict[str, tuple[int, dict[int, float]]]:
        """Of each kind of citations, how many there are, and the percent with a marked sentence among the first so
        many places."""
        found, count = {kind: dict.fromkeys(WAS[ALL], 0) for kind in WAS}, dict.fromkeys(WAS, 0)
        for row in self.corpus.claims:
            marked = _marked(row)
            if not marked.isdisjoint(at for at, _ in self.sentences[self._cited(row)]):
                first = self._first(row)
                for kind in kinds(row["evidence"]):
                    count[kind] += 1
                    for k in found[kind]:
                        found[kind][k] += not marked.isdisjoint(first[:k])
        return {kind: (count[kind], {k: _percent(n, count[kind]) for k, n in found[kind].items()}) for kind in WAS}

    def _first(self, row: dict) -> list[tuple[int, int]]:
        """The sentences of the source closest to a citation, the closest first."""
        ids, want = self._cited(row), keys(claim_of(row))
        score = nearness(want, [words for _, words in self.sentences[ids]], shares(want, self.others[ids]))
        order = sorted(range(len(score)), key=lambda i: (-score[i], i))[: max(WAS[ALL])]
        return [self.sentences[ids][i][0] for i in order if score[i] > 0]


def _marked(row: dict) -> set[tuple[int, int]]:
    """The sentences that people have marked."""
    evidence = (row.get("evidence") or {}).items()
    return {(int(paper), int(n)) for paper, sets in evidence for one in sets for n in one.get("sentences", [])}


def _percent(part: int, whole: int) -> float:
    return round(100 * part / max(whole, 1), 1)


def hinted(corpus: Corpus) -> tuple[float, float]:
    """The percent of right sources, and that of wrong ones, at which the hint stands that a source may be about
    something else. Which papers are the others is drawn by lot, the same at every measurement."""
    claims, papers = [(claim_of(row), tuple(row["cited_doc_ids"])) for row in corpus.claims], {}
    for ids in sorted({ids for _, ids in claims}):
        whole = " ".join(" ".join(corpus.papers[one]) for one in ids if one in corpus.papers)
        papers[ids] = keys(whole[:BEGINNING]), keys(whole)
    marked, lot = [0, 0], random.Random(0)
    for claim, own in claims if len(papers) > OTHERS + 1 else ():
        wrong, *others = lot.sample([ids for ids in papers if ids != own], OTHERS + 1)
        for n, source in enumerate((own, wrong)):
            marked[n] += bool(far(keys(claim), {ids: papers[ids] for ids in (source, *others)}, source))
    return _percent(marked[0], len(claims)), _percent(marked[1], len(claims))


def main(folder: Path) -> int:
    corpus = Corpus(fetched(folder))
    fell, worse = _tell_places(Places(corpus).measured()), _tell_hint(*hinted(corpus))
    return int(fell or worse)


def _tell_places(now: dict[str, tuple[int, dict[int, float]]]) -> bool:
    """True if any of the numbers fell."""
    print("a sentence that people marked is among the first places:")
    fell = False
    for kind, was in WAS.items():
        count, among = now[kind]
        for k, before in was.items():
            down = among[k] < before - (STEP if count > MANY else STEP_OF_FEW)
            fell = fell or down
            of = "" if kind == ALL else f"  of the {count} citations {kind}"
            print(f"  {k:>2}: {among[k]:.1f}%  (it was {before:.1f}%){of}{'  FELL' if down else ''}")
    return fell


def _tell_hint(right: float, wrong: float) -> bool:
    """True if it stands at the wrong places more often."""
    worse = right > HINT[0] + STEP or wrong < HINT[1] - STEP
    print('the hint "may be about something else" stands')
    now, was = (
        f"{right:.1f}% of the right sources and at {wrong:.1f}% of the wrong ones",
        f"{HINT[0]:.1f}% and {HINT[1]:.1f}%",
    )
    print(f"  at {now}  (it was {was}){'  WORSE' if worse else ''}")
    return worse
