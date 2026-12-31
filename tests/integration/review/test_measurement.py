# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""How fast the person checks with SaysWhere and without it."""

import unittest

from sayswhere import home
from sayswhere.review.answers import CONFIRMS, DENIES, NOWHERE, Answers
from sayswhere.review.measurement import CHECKS
from tests.support.cases import TEXT, ReviewCase


class MeasurementTests(ReviewCase):
    def test_a_measurement(self):
        lines = "".join(f"Aspirin lowered the risk of stroke in town number {n} of the trial [1]. " for n in range(30))
        document = self.home.add(
            "many.txt",
            (
                lines
                + "\n\nReferences\n\n1. Peto R. Aspirin and stroke: a trial. J Neurol 2018;5:1-9. doi:10.1000/good\n"
            ).encode(),
        )
        with self.assertRaises(ValueError):
            self.home.add("few.txt", TEXT.encode()).stop_measure() or self.home.add(
                "few.txt", b"Nothing cited here, not a word of it."
            ).measure()
        self.read(document)
        run = document.measure()
        self.assertEqual((len(run["checks"]), run["done"]), (CHECKS, 0))
        alone = []
        for n in range(CHECKS):
            check = document.measurement.result()["next"]
            i, key = next(
                (i, one["source"])
                for i in range(len(document.paper.phrases))
                for one in document.checks.of(i)
                if one["id"] == check
            )
            view = document.view(i, key)
            alone.append(bool(view.get("alone")))
            self.assertEqual(alone[-1], "places" not in view)
            self.assertEqual(view["link"], "https://doi.org/10.1000/good")
            document.answer(
                {
                    "phrase": i,
                    "source": key,
                    "answer": CONFIRMS if n else NOWHERE,
                    "spent": 90 if alone[-1] else 30,
                    "paused": 10,
                    "worked": 20,
                }
            )
            self.assertTrue(document.view(i, key)["places"])  # once it is answered they may be seen
        self.assertEqual(alone, [alone[0], not alone[0]] * (CHECKS // 2))  # the two kinds take turns
        run = document.measurement.result()
        self.assertEqual(
            (run["done"], run["next"], run["shown"]["seconds"], run["alone"]["seconds"], run["times"]),
            (20, "", 20.0, 80.0, 4.0),
        )
        self.assertEqual(run["shown"]["not_found"] + run["alone"]["not_found"], 1)

        def answer(check: str, said: str, **more) -> None:
            i, key = next(
                (i, one["source"])
                for i in range(len(document.paper.phrases))
                for one in document.checks.of(i)
                if one["id"] == check
            )
            self.assertFalse(document.view(i, key).get("alone"))
            document.answer({"phrase": i, "source": key, "answer": said, "spent": 900, "worked": 20, **more})

        answer(run["checks"][3], DENIES)  # an answer changed later is no part of the measurement
        self.assertEqual({k: v for k, v in document.measurement.result().items() if k in run}, run)
        run = document.second_look()  # the one that was not found, and two others of each half
        missed = run["checks"][0]
        self.assertEqual(
            (len(run["second"]), missed in run["second"], run["next"], run["done"], run["looked"]),
            (5, True, run["second"][0], 20, 0),
        )
        self.assertRaises(ValueError, document.second_look)
        # what was said before is not shown
        self.assertEqual([check for check in run["second"] if check in document.state()["answers"]], [])
        for check in run["second"]:
            self.assertEqual(document.measurement.result()["next"], check)
            answer(check, CONFIRMS)
        run = document.measurement.result()
        self.assertEqual(
            (
                run["next"],
                run["looked"],
                run["shown"]["again"] + run["alone"]["again"],
                run["shown"]["same"] + run["alone"]["same"],
            ),
            ("", 5, 5, 4),
        )
        # of the first answers
        self.assertEqual((run["shown"]["seconds"], run["alone"]["seconds"], run["times"]), (20.0, 80.0, 4.0))
        self.assertEqual(document.state()["answers"][missed], CONFIRMS)  # the last word
        document.undo()
        self.assertEqual(document.measurement.result()["next"], run["second"][-1])
        document.stop_measure()
        self.assertIsNone(document.measurement.result())

    def test_the_usual_seconds(self):
        """The geometric mean: one long search among ten moves it little, and an answer given at once does not break
        it."""
        document = self.home.add(
            "many.txt",
            (
                "".join(f"Aspirin lowered the risk of stroke in town {n} [1]. " for n in range(4))
                + "\n\nReferences\n\n1. Peto R. Aspirin and stroke: a trial. J Neurol 2018;5:1-9. doi:10.1000/good\n"
            ).encode(),
        )
        self.read(document)
        document.measure()
        for seconds in (10, 0, 1000, 40):
            check = document.measurement.result()["next"]
            i, key = next(
                (i, one["source"])
                for i in range(len(document.paper.phrases))
                for one in document.checks.of(i)
                if one["id"] == check
            )
            document.answer({"phrase": i, "source": key, "answer": CONFIRMS, "spent": seconds})
        run = document.measurement.result()
        # of 10 and 1000, of 0.1 and 40
        self.assertEqual(sorted([run["shown"]["seconds"], run["alone"]["seconds"]]), [2.0, 100.0])

    def test_the_counter(self):
        """The answers of the last ten minutes of work; an undone one does not count, its time does."""
        answers = Answers(home.folder() / "counted.jsonl")
        for n in range(8):
            answers.add(
                {
                    "id": str(n),
                    "document": "d",
                    "phrase_id": str(n),
                    "source_id": "s",
                    "answer": CONFIRMS,
                    "worked": 100.0,
                }
            )
        self.assertEqual(answers.pace(), {"answers": 6, "seconds": 600})
        answers.undo("d", 50.0)
        self.assertEqual(answers.pace(), {"answers": 5, "seconds": 600})
        answers.add(
            {"id": "again", "document": "d", "phrase_id": "6", "source_id": "s", "answer": DENIES, "worked": 0.0}
        )
        self.assertEqual(answers.pace(), {"answers": 5, "seconds": 600})  # another answer to the same check
        with open(answers.path, "a", encoding="utf-8") as out:
            out.write('{"cut off')
        self.assertEqual(len(Answers(answers.path).of("d")), 7)


if __name__ == "__main__":
    unittest.main()
