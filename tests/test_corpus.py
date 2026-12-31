# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""How the search for places is measured, on a corpus of four citations made up here. No network; instant."""

import json
import tempfile
import unittest
from pathlib import Path

from sayswhere.commands import corpus

PAPER = [
    "Daily aspirin lowered the risk of a second stroke by a fifth.",
    "Bleeding was more common among the older patients.",
    "Nobody was asked about the winter in the town.",
    *(f"In town number {n} the nurses called every family twice a year." for n in range(1, 30)),
]


class CorpusTests(unittest.TestCase):
    def test_right_and_wrong_citations(self):
        """What the people said of a citation tells how often its place is found: one mark on its evidence that is not
        "ACCURATE" makes it wrong. One without evidence does not count."""

        def said(*marks):
            return {"7": [{"sentences": [n], "label": label} for n, label in marks]}

        claims = [
            ("Aspirin lowered the risk of stroke [<|cit|>].", said((0, "ACCURATE"))),
            ("Older patients were bleeding more <|cit|>.", said((1, "ACCURATE"), (0, "OVERSIMPLIFY"))),
            ("Summers were short, <|cit|>.", said((2, "CONTRADICT"))),
            ("Nothing is known <|cit|>.", {}),
        ]
        with tempfile.TemporaryDirectory() as folder:
            files = {
                "corpus.jsonl": [{"doc_id": 7, "abstract": PAPER}],
                "claims-dev.jsonl": [],
                "claims-test.jsonl": [],
                "claims-train.jsonl": [
                    {"claim": claim, "cited_doc_ids": [7], "evidence": evidence} for claim, evidence in claims
                ],
            }
            for name, rows in files.items():
                (Path(folder) / name).write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
            now = corpus.Places(corpus.Corpus(Path(folder))).measured()
        self.assertEqual(
            {kind: (count, shares[10]) for kind, (count, shares) in now.items()},
            {corpus.ALL: (3, 66.7), corpus.RIGHT: (1, 100.0), corpus.WRONG: (2, 50.0), corpus.OPPOSITE: (1, 0.0)},
        )

    def test_the_hint(self):
        """Every fifth paper of forty shares no word with the claims of the others: where it stands in the place of the
        cited one, the hint does; where the right one stands, it does not."""
        papers = [
            {
                "doc_id": n,
                "abstract": [f"Barley grows well in the wet field number {n}."]
                if n % 5 == 0
                else [f"Aspirin lowered the risk of stroke in village number {n}."],
            }
            for n in range(40)
        ]
        claims = [
            {
                "claim": (
                    f"In village {n} aspirin lowers the risk of stroke" if n % 5 else f"In field {n} barley grows well"
                )
                + " [<|cit|>].",
                "cited_doc_ids": [n],
                "evidence": {},
            }
            for n in range(40)
        ]
        with tempfile.TemporaryDirectory() as folder:
            for name, rows in {
                "corpus.jsonl": papers,
                "claims-dev.jsonl": [],
                "claims-test.jsonl": claims,
                "claims-train.jsonl": [],
            }.items():
                (Path(folder) / name).write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
            right, wrong = corpus.hinted(corpus.Corpus(Path(folder)))
        self.assertEqual(right, 0.0)
        self.assertTrue(5 < wrong < 35, wrong)  # 16 of 100, by lot


if __name__ == "__main__":
    unittest.main()
