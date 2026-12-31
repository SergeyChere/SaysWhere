# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""What was answered with an older version, whose reading was another one."""

import json
import unittest
from unittest import mock

from sayswhere import files, home
from sayswhere.review.answers import CONFIRMS, DENIES, NOWHERE, Answers
from sayswhere.review.document import Document
from sayswhere.review.report import report
from tests.support.cases import TEXT, ReviewCase
from tests.support.files import column, make_pdf


class KeptAnswersTests(ReviewCase):
    def test_a_line_that_was_cut_off(self):
        """When the computer was switched off, in the middle of a letter even: the next answer begins a line of its own,
        and is there at the next start."""
        whole = [
            json.dumps({"id": str(n), "document": "boats", "phrase": "Boote\u2028Bootsf\u00e4hren"}, ensure_ascii=False)
            for n in range(3)
        ]
        path = home.folder() / "answers.jsonl"
        path.write_bytes(f"{whole[0]}\n{whole[1]}".encode()[: -len('hren"}') - 1])
        Answers(path).add(json.loads(whole[2]))
        self.assertEqual([line.get("id") for line in Answers(path).lines], ["0", None, "2"])

    def test_what_an_older_version_has_kept(self):
        """It is cut into sentences anew, so that it has all its marks: a source of the web is read again, a file is
        there. A source whose site shuts out the crawlers that train AI was not read then, and is now."""
        document = self.home.add("short.txt", TEXT.encode())
        self.read(document)
        i, one = self.check(document, "Aspirin lowers the risk")
        walk, _ = self.check(document, "People who walk")
        key = document.give(
            walk, "", None, "walk.txt", b"People who walk live longer [3], says this file of plain text."
        )["source"]
        for file in [*document.folder.glob("sources/*.json"), *document.folder.glob("given/*.json")]:
            kept = json.loads(file.read_text(encoding="utf-8"))
            old = {
                **{k: v for k, v in kept.items() if k != "cut"},
                **({"sentences": [{"text": "An old cut of it."}]} if "sentences" in kept else {}),
            }
            file.write_text(json.dumps(old), encoding="utf-8")
        document = self.begun().document(document.id)
        self.read(document)
        self.assertTrue(document.view(i, one["source"])["places"][0]["relays"])
        self.assertEqual(
            [(place["text"], place["relays"]) for place in document.view(walk, key)["places"]],
            [("People who walk live longer [3], says this file of plain text.", True)],
        )
        file = document.folder / "sources" / f"{one['source']}.json"
        kept = {k: v for k, v in json.loads(file.read_text(encoding="utf-8")).items() if k not in ("cut", "sentences")}
        file.write_text(json.dumps({**kept, "outcome": "refused-ai-opt-out"}), encoding="utf-8")
        document = self.begun().document(document.id)
        self.read(document)
        self.assertTrue(document.view(i, one["source"])["places"])

    def test_what_was_torn_apart(self):
        """An older SaysWhere took half an entry for all of it, or two for one: what was said of it goes to the whole
        one, or to the first."""
        for n, old in enumerate(
            (
                TEXT.replace(" a trial. J Neurol 2018;5:1-9. doi:10.1000/good", ""),
                TEXT.replace("doi:10.1000/good\n2. ", "doi:10.1000/good "),
            )
        ):
            self.assertNotEqual(old, TEXT)
            read = files.read
            with mock.patch.object(files, "read", lambda name, data: read(name, old.encode())):
                document = self.home.add("short.txt", (TEXT + "\n" * n).encode())  # another manuscript each time
                self.answer(document, "Aspirin lowers the risk", CONFIRMS)
                was = self.check(document, "Aspirin lowers the risk")[1]["source"]
            again = self.begun().document(document.id)
            one = self.check(again, "Aspirin lowers the risk")[1]
            self.assertNotEqual(one["source"], was)
            self.assertEqual((again.state()["answers"].get(one["id"]), again.homeless()), (CONFIRMS, []))

    def test_the_last_entry_had_the_text_behind_it(self):
        """The answers on it, and the file that was given for it, go to the entry as it is now, and not to the text,
        which is most of what it was."""
        *entries, last = TEXT.rstrip().split("\n")
        behind = (
            "We thank Otto Holm of the Hospital of the Bay for the boats that he lent us in the winter of 2019, and the "
            "nurses of the night shift, who have counted them every morning, for their patience with us and the ducks."
        )
        text = "\n".join([*entries, last, "Acknowledgements", behind])
        read = files.read
        old = text.replace(f"{last}\nAcknowledgements\n", f"{last} Acknowledgements ")
        with mock.patch.object(files, "read", lambda name, data: read(name, old.encode())):
            document = self.home.add("boats.txt", text.encode())
            i, one = self.check(document, "A made-up number")
            document.give(i, one["source"], one["cite"], "own.txt", b"A made-up number means nothing, says this file.")
            self.answer(document, "A made-up number", CONFIRMS)
        again = self.begun().document(document.id)
        now = self.check(again, "A made-up number")[1]
        self.assertNotEqual(now["source"], one["source"])
        self.assertEqual((again.state()["answers"], again.homeless()), ({now["id"]: CONFIRMS}, []))
        self.assertEqual([*again.shelf.given], [now["source"]])

    def test_what_lost_its_label(self):
        """An older SaysWhere left the label in the text of an entry, glued two entries together, and did not see their
        citations. The answers to all of these stand; also one to a row of a table, which is kept with the head of the
        table."""
        ours, theirs = (
            "A. Roe. Counting birds in a town. J Birds 1, 1-9, 2001.",
            "Number of birds. The long list of birds.",
        )
        text = f"Birds are counted in the town every spring [Roe 2001]. On the side of theory (an older survey is [Tarn 1999]), Roe has shown that they return.\n\nReferences\n\n[Roe 2001] {ours}\n[Tarn 1999] B. Tarn. {theirs}\n"
        document = self.home.add("labels.txt", text.encode())
        (first, one), (second, other) = (
            self.check(document, "Birds are counted"),
            self.check(document, "On the side of theory"),
        )
        for n, (phrase, source, _, right) in enumerate(
            (
                ("Birds are counted in the town every spring.", f"[Roe 2001] {ours}", first, one),
                (
                    "Birds are counted in the town every spring [Roe 2001].",
                    f"[Roe 2001] {ours} \u2022 [Tarn 1999] B. Tarn. {theirs}",
                    first,
                    one,
                ),
                (
                    "On the side of theory, Roe has shown that they return.",
                    f"[Tarn 1999] B. Tarn. {theirs}",
                    second,
                    other,
                ),
            )
        ):
            self.home.answers = Answers(home.folder() / f"answers{n}.jsonl")
            self.home.answers.add(
                {
                    "id": "old",
                    "document": document.id,
                    "phrase": phrase,
                    "phrase_id": "0123456789ab",
                    "source": source,
                    "source_id": "ba9876543210",
                    "answer": DENIES,
                }
            )
            again = Document(document.folder, self.home)
            self.assertEqual((again.state()["answers"], again.homeless()), ({right["id"]: DENIES}, []), phrase)
        rows = [
            ("Work", "Of what", "Change"),
            ("Peto R (2018)", "Risk of stroke", "0.8"),
            ("Virtanen O (1999)", "Growth of barley", "1.2"),
        ]
        table = self.home.add(
            "table.pdf",
            make_pdf(
                [
                    [
                        *[
                            (x, 640 - 14 * n, 10, cell)
                            for n, row in enumerate(rows)
                            for x, cell in zip((40, 200, 330), row)
                        ],
                        *column(
                            [
                                "References",
                                "",
                                "1. Peto R. Aspirin and stroke: a trial. J Neurol 2018;5:1-9.",
                                "2. Virtanen O. Soil acidity and barley. Agronomy 1999;3:44-50.",
                            ],
                            40,
                            500,
                            9,
                            13,
                        ),
                    ]
                ]
            ),
        )
        i, one = self.check(table, "Risk of stroke")
        self.home.answers.add(
            {
                "id": "row",
                "document": table.id,
                "phrase": "Work | Of what | Change | [1] | Risk of stroke | 0.8",
                "phrase_id": "0123456789ab",
                "source": table.library.sources[one["source"]]["text"],
                "source_id": one["source"],
                "answer": DENIES,
            }
        )
        self.assertEqual(Document(table.folder, self.home).state()["answers"], {one["id"]: DENIES})

    def test_what_is_read_otherwise_now(self):
        """A newer SaysWhere reads a few phrases and entries a little otherwise: a hyphen, a point, the edge of a table.
        What the person said of them goes over to the same ones; what fits none is told in the report."""
        document = self.home.add("short.txt", TEXT.encode())
        self.read(document)
        for words, said in (
            ("Aspirin lowers the risk", CONFIRMS),
            ("It was withdrawn", DENIES),
            ("Barley grows", NOWHERE),
        ):
            self.answer(document, words, said)
        i, one = self.check(document, "walking helps")
        document.later(one["id"], True)
        walk, _ = self.check(document, "People who walk")
        mine = document.choose(walk, said="A study of people who walk every day and live longer")["source"]
        given = document.give(
            self.check(document, "Nobody has read")[0],
            self.check(document, "Nobody has read")[1]["source"],
            None,
            "book.txt",
            b"This is the last book, and nobody has read it.",
        )["source"]
        was = {name: list(getattr(document.paper, name)) for name in ("ids", "entries")}

        otherwise = (
            TEXT.replace("Aspirin lowers the risk of stroke", "Aspirin low-ers the risk of stroke")
            .replace("walking helps", "walk-ing helps")
            .replace("People who walk live longer", "People who walk live long-er")
            .replace("Aspirin and stroke: a trial", "Aspirin and stroke : a trial")
            .replace("A book that no one", "A book that no-one")
            .replace("Barley grows in acid soils", "Something else altogether is said here")
        )
        read = files.read
        with mock.patch.object(
            files,
            "read",
            lambda name, data: read(name, otherwise.encode() if data == TEXT.encode() else data),
        ):
            again = self.begun().document(document.id)
            self.read(again)
            for words in ("Aspirin low-ers", "walk-ing helps", "People who walk"):
                self.assertNotIn(again.paper.ids[self.check(again, words)[0]], was["ids"])
            answers = again.state()["answers"]
            i, one = self.check(again, "Aspirin low-ers")
            self.assertEqual(
                (answers[one["id"]], answers[self.check(again, "It was withdrawn")[1]["id"]]), (CONFIRMS, DENIES)
            )
            self.assertNotIn(one["source"], was["entries"])  # its entry is read otherwise, too
            self.assertEqual(again.state()["later"], [self.check(again, "walk-ing helps")[1]["id"]])
            self.assertEqual(
                [one["source"] for one in again.checks.of(self.check(again, "People who walk")[0])], [mine]
            )
            i, one = self.check(again, "Nobody has read")
            self.assertEqual((one["source"] == given, again.view(i, one["source"])["file"]), (False, "book.txt"))
            text = report(again)
            self.assertIn("1 confirmed, 1 not confirmed, 0 not found", text)
            self.assertIn("reads otherwise: 1</h2>", text)
            self.assertIn("<li>Barley grows in acid soils.<br><span class=of>place not found: Virtanen O.", text)
            self.assertIsNone(again.undo())  # the last answer: its phrase is not here
            self.assertEqual(
                again.undo(),
                {
                    "phrase": self.check(again, "It was withdrawn")[0],
                    "source": self.check(again, "It was withdrawn")[1]["source"],
                },
            )

    def test_a_table_that_was_no_table(self):
        """An older SaysWhere had its rows without their bars and their head; an answer to one goes over as well."""
        rows = [
            ("Work", "Of what", "Change"),
            ("Peto R (2018)", "Risk of stroke", "0.8"),
            ("Virtanen O (1999)", "Growth of barley", "1.2"),
        ]
        document = self.home.add(
            "table.pdf",
            make_pdf(
                [
                    [
                        *[
                            (x, 640 - 14 * n, 10, cell)
                            for n, row in enumerate(rows)
                            for x, cell in zip((40, 200, 330), row)
                        ],
                        *column(
                            [
                                "References",
                                "",
                                "1. Peto R. Aspirin and stroke: a trial. J Neurol 2018;5:1-9.",
                                "2. Virtanen O. Soil acidity and barley. Agronomy 1999;3:44-50.",
                            ],
                            40,
                            500,
                            9,
                            13,
                        ),
                    ]
                ]
            ),
        )
        i, one = self.check(document, "Risk of stroke")
        self.home.answers.add(
            {
                "id": "old",
                "document": document.id,
                "phrase": "Risk of stroke 0.8",
                "phrase_id": "0123456789ab",
                "source": document.library.sources[one["source"]]["text"],
                "source_id": one["source"],
                "answer": DENIES,
            }
        )
        self.assertEqual(self.begun().document(document.id).state()["answers"], {one["id"]: DENIES})


if __name__ == "__main__":
    unittest.main()
