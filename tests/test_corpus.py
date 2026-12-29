# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""How the search for places is measured, on a corpus of four citations made up here. No network; instant."""

import json
import tempfile
import unittest
from pathlib import Path

from waldoc import corpus

PAPER = ["Daily aspirin lowered the risk of a second stroke by a fifth.", "Bleeding was more common among the older patients.", "Nobody was asked about the winter in the town.",
         *(f"In town number {n} the nurses called every family twice a year." for n in range(1, 30))]


class CorpusTests(unittest.TestCase):
    def test_right_and_wrong_citations(self):
        """What the people said of a citation tells how often its place is found: one mark on its evidence that is not
        "ACCURATE" makes it wrong. One without evidence does not count."""
        said = lambda *marks: {"7": [{"sentences": [n], "label": label} for n, label in marks]}  # noqa: E731
        claims = [("Aspirin lowered the risk of stroke [<|cit|>].", said((0, "ACCURATE"))), ("Older patients were bleeding more <|cit|>.", said((1, "ACCURATE"), (0, "OVERSIMPLIFY"))),
                  ("Summers were short, <|cit|>.", said((2, "CONTRADICT"))), ("Nothing is known <|cit|>.", {})]
        with tempfile.TemporaryDirectory() as folder:
            files = {"corpus.jsonl": [{"doc_id": 7, "abstract": PAPER}], "claims-dev.jsonl": [], "claims-test.jsonl": [],
                     "claims-train.jsonl": [{"claim": claim, "cited_doc_ids": [7], "evidence": evidence} for claim, evidence in claims]}
            for name, rows in files.items():
                (Path(folder) / name).write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
            now = corpus.measure(Path(folder))
        self.assertEqual({kind: (count, shares[10]) for kind, (count, shares) in now.items()},
                         {corpus.ALL: (3, 66.7), corpus.RIGHT: (1, 100.0), corpus.WRONG: (2, 50.0), corpus.OPPOSITE: (1, 0.0)})


if __name__ == "__main__":
    unittest.main()
