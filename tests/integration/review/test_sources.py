# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The sources beside a manuscript: a file of the person, a source about something else, an abstract alone."""

import unittest

from sayswhere.review.answers import CONFIRMS, DENIES
from sayswhere.review.report import report
from sayswhere.sources.cutting import cut
from tests.support.cases import ReviewCase, manuscript
from tests.support.files import column, epub, make_pdf


class SourceTests(ReviewCase):
    def test_a_source_as_a_file(self):
        document = self.home.add("manuscript.pdf", manuscript())
        self.read(document)
        i, one = self.check(document, "walking helps")
        texts = (
            [
                "A study behind a paywall",
                "",
                "We followed adults for ten years, and in this group walking helped a lot.",
            ],
            ["The town has a river and a bridge."],
            ["Its winter is mild."],
        )
        file = make_pdf([[*column(lines, 72, 700), (300, 30, 10, str(33 + n))] for n, lines in enumerate(texts)])
        document.give(i, one["source"], one["cite"], "poe 2018.pdf", file)
        view = document.view(i, one["source"])
        self.assertEqual(
            (view["outcome"], view["where"], view["given"], "doubt" in view), ("read", "a file you gave", True, False)
        )
        self.assertEqual(
            view["places"][0]["opens"],
            f"/api/documents/{document.id}/files/{one['source']}/poe%202018.pdf#page=1&:~:text=years%2C%20and%20in%20this%20group%20walking%20helped",
        )
        self.assertEqual((view["places"][0]["number"], view["title"]), ("33", "A study behind a paywall"))
        wrong = make_pdf(
            [column(["Barley in Finland", "", "Barley grows well in soils that have been limed for years."], 72, 700)]
        )
        document.give(i, one["source"], one["cite"], "other.pdf", wrong)
        self.assertIn("is it the right file?", document.view(i, one["source"])["doubt"])
        self.assertEqual(self.begun().document(document.id).view(i, one["source"])["outcome"], "read")  # kept
        document.forget(i, one["source"], one["cite"])
        self.assertEqual(document.view(i, one["source"])["outcome"], "closed")
        walk, _ = self.check(document, "People who walk")
        key = document.give(walk, "", None, "walk.txt", b"People who walk live longer, says this file of plain text.")[
            "source"
        ]
        self.assertTrue(
            document.view(walk, key)["places"][0]["opens"].endswith(
                "/walk.txt#:~:text=People%20who%20walk%20live%20longer%2C%20says%20this"
            )
        )
        document.forget(walk, key)
        self.assertEqual(document.checks.of(walk), [])
        with self.assertRaises(ValueError):
            document.give(walk, "", None, "scan.pdf", make_pdf([[]]))
        self.assertEqual(document.checks.of(walk), [])

    def test_a_book_as_an_epub(self):
        """It has no pages, but it says where those of the printed book begin: the author names one, and it is told."""
        document = self.home.add(
            "short.txt",
            b"The rook runs far [1, p. 8]. The king stands still [1].\n\nReferences\n\n"
            b"1. Mole K. Pieces on a farm. 6th ed. Farm Press; 2013.\n",
        )
        self.read(document)
        i, one = self.check(document, "The rook")
        chapter = (
            '<h1 id="p7">Pieces on a farm</h1><p>The rook runs far and nobody runs farther.</p>'
            '<p id="p8">On a farm the rook is slow.</p>'
        )
        pages = "".join(f'<li><a href="text/1%20one.xhtml#p{n}">{n}</a></li>' for n in (7, 8))
        book = epub([chapter], f'<nav epub:type="page-list"><ol>{pages}</ol></nav>')
        document.give(i, one["source"], one["cite"], "pieces.epub", book)
        view = document.view(i, one["source"])
        self.assertEqual((view["outcome"], "doubt" in view, view["page"], view["on"]), ("read", False, "8", True))
        told = [(place["text"][:20], place["page"], place["number"], place["opens"]) for place in view["places"][:2]]
        self.assertEqual(told, [("On a farm the rook i", None, "8", ""), ("The rook runs far an", None, "7", "")])
        said = {"phrase": i, "source": one["source"], "answer": CONFIRMS, "place": view["places"][1]["n"]}
        document.answer({**said, "sha256": document.library.item(one["source"])["sha256"]})
        self.assertIn("nobody runs farther.</q> (p. 7)<br>", report(document))

    def test_a_source_about_something_else(self):
        """Told when two thirds of the other sources share more words with the phrase, by the beginnings of the texts
        and by the whole; with an abstract alone, nine tenths by the beginnings; with fewer than ten sources read,
        nothing is."""
        listed = "\n".join(
            f"{n}. Author{n} A. Aspirin and stroke, part {n}. J Neurol 2018;{n}:1-9." for n in range(1, 13)
        )
        document = self.home.add(
            "list.txt",
            (
                "Aspirin lowers the risk of stroke in adults [1]. Two trials agree on aspirin [2, 3].\n\nReferences\n\n"
                + listed
            ).encode(),
        )
        self.read(document)
        (i, one), (two, _) = self.check(document, "Aspirin lowers"), self.check(document, "Two trials")
        near, far = (
            "Aspirin lowers the risk of stroke. We asked adults from Lyon. ",
            "Barley grows badly on the acid soil of the north. ",
        )

        def read(n: int, text: str, part: str = "full text", outcome: str = "read") -> None:
            self.home.reader.take(
                f"{document.id}/{document.paper.entries[n]}",
                {
                    "state": "done",
                    "outcome": outcome,
                    "part": part,
                    "url": "https://x.org/",
                    "sha256": f"{part} {text}",
                    "sentences": cut(text),
                },
            )

        for n in range(1, 12):
            read(n, near)
        self.assertEqual(document.vocabulary.apart(i, one["source"]), [])  # it was not read
        for text, part, said in (
            (far, "full text", [11, 11]),
            (near, "full text", []),
            (far * 60 + near, "full text", []),
            (near + far * 60, "full text", []),
            (far, "abstract", [11, 11]),
            (near, "abstract", []),
            (far * 60 + near, "abstract", [11, 11]),
        ):
            read(0, text, part)
            self.assertEqual(document.vocabulary.apart(i, one["source"]), said, (text[:60], part))
        # so many others are as far from it
        for n, whole, abstract in ((1, [10, 11], [10, 11]), (2, [9, 11], []), (3, [8, 11], []), (4, [], [])):
            read(n, far)
            for part, said in (("full text", whole), ("abstract", abstract)):
                read(0, far, part)
                self.assertEqual(document.vocabulary.apart(i, one["source"]), said, (n, part))
        # the other source of this phrase is not counted, nor an abstract among whole texts
        self.assertEqual(document.vocabulary.apart(two, document.paper.entries[1]), [7, 9])
        for n in range(1, 5):
            read(n, near)
        read(
            0,
            "Aspirin senkt das Risiko für einen Schlaganfall. Wir haben die Erwachsenen aus der Stadt gefragt, "
            "und sie haben es auch gesagt.",
        )
        # the right paper, in German: it shares no words, whatever it says
        self.assertEqual(document.vocabulary.apart(i, one["source"]), [])
        read(0, far)
        self.assertEqual(document.view(i, one["source"])["apart"], [11, 11])
        self.assertEqual(document.view(i, one["source"])["hinted"], [0, 0])
        self.assertEqual(
            [
                self.answer(document, "Aspirin lowers", DENIES, place=0, **more)["apart"]
                for more in ({"apart": True}, {})
            ],
            [True, False],
        )
        self.assertEqual(
            document.view(i, one["source"])["hinted"], [0, 0]
        )  # the last answer was given without the hint
        self.answer(document, "Aspirin lowers", CONFIRMS, place=0, apart=True)
        self.assertEqual(document.view(i, one["source"])["hinted"], [1, 1])  # one check, whatever was said of it before
        for n in (9, 10):
            read(n, "", outcome="closed")
        self.assertEqual(document.vocabulary.apart(i, one["source"]), [9, 9])
        read(11, "", outcome="closed")
        self.assertEqual(document.vocabulary.apart(i, one["source"]), [])  # nine are read

    def test_words_that_other_sources_have(self):
        """Of the other sources that were read whole, but for those that the phrase cites as well, it is known which
        have a word."""
        listed = "\n".join(
            f"{n}. Author{n} A. Aspirin and stroke, part {n}. J Neurol 2018;{n}:1-9." for n in range(1, 7)
        )
        document = self.home.add(
            "list.txt",
            (
                "As a result aspirin lowers the risk of stroke [1, 2]. It is said that this was known to the "
                "people of the town.\n\nReferences\n\n" + listed
            ).encode(),
        )
        self.read(document)
        i, one = self.check(document, "As a result")
        self.assertEqual(document.vocabulary.common(i, one["source"]), {})
        meant, empty, town = (
            "Aspirin and stroke.",
            "The result was clear, a risk.",
            "The bridges of the town are old, and it is said that they were built by the people.",
        )
        for n, said in enumerate(
            (
                [empty, meant],
                ["Stroke."],
                ["The result and the risk of it."],
                ["The result."],
                ["The risk of a result."],
                ["Aspirin and stroke."],
            )
        ):
            item = {
                "state": "done",
                "outcome": "read",
                "part": "abstract" if n == 5 else "full text",
                "url": "https://x.org/",
                "sha256": str(n),
                "sentences": [{"text": one} for one in [town] * 25 + said],
            }
            self.home.reader.take(f"{document.id}/{document.paper.entries[n]}", item)
        self.assertEqual(
            {word: round(share, 2) for word, share in document.vocabulary.common(i, one["source"]).items()},
            {"result": 1, "aspirin": 0, "lower": 0, "risk": 0.67, "strok": 0},
        )
        self.assertEqual(document.view(i, one["source"])["places"][0]["text"], meant)

    def test_a_book_for_all_its_phrases(self):
        """A file that is given once, a whole book, say, is the source of every phrase that cites it."""
        document = self.home.add(
            "short.txt",
            b"The king may stand still [1]. The rook runs far [1]. The bishop is slow in winter "
            b"[1].\n\nReferences\n\n1. Mole K. Pieces on a farm. 6th ed. Farm Press; 2013.\n",
        )
        self.read(document)
        (first, one), (last, _) = self.check(document, "The king"), self.check(document, "The bishop")
        self.assertEqual(document.view(last, one["source"])["outcome"], "not-found")
        document.give(
            first,
            one["source"],
            one["cite"],
            "pieces.txt",
            (
                "Pieces on a farm\n\n"
                + "The barn is old. " * 400
                + "In winter the bishop is slow, and nobody knows why."
            ).encode(),
        )
        view = document.view(last, one["source"])
        self.assertEqual(
            (view["outcome"], view["places"][0]["text"]),
            ("read", "In winter the bishop is slow, and nobody knows why."),
        )

    def test_an_abstract_alone(self):
        document = self.home.add(
            "short.txt",
            b"Walking helps after a stroke [1].\n\nReferences\n\n1. Fox D. A study with nothing but an abstract. "
            b"J Neurol 2013;10:1-9. doi:10.1000/abstract\n",
        )
        self.read(document)
        i, one = self.check(document, "Walking helps")
        self.assertEqual([document.view(i, one["source"])[k] for k in ("part", "without")], ["abstract", "closed"])
        self.answer(document, "Walking helps", CONFIRMS, place=0)
        self.assertIn("Only the abstract was read.", report(document))


if __name__ == "__main__":
    unittest.main()
