# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The phrases of a manuscript: where each begins and ends, and what is looked for."""

import unittest

from sayswhere import files, manuscript
from tests.support.files import column, make_pdf, run
from tests.support.manuscripts import NUMBERED, read


class PhraseTests(unittest.TestCase):
    def test_sentences(self):
        """A shortened word and an initial end no sentence; a citation after the full stop belongs to the sentence
        before it."""
        text = (
            "George W. Bush was there [1]. It is so (Fig. 2).[2] The next one is here. See p. 15 of ref. 3 for "
            "more. As was shown. [4] says the same. "
            "By Dr. Smith et al. (2020) it was seen. По данным И. И. Иванова (см. рис. 2) это так."
        )
        reading, parsed = read(text + NUMBERED)
        self.assertEqual(
            [reading.text[slice(*p["at"])] for p in parsed["phrases"]],
            [
                "George W. Bush was there [1].",
                "It is so (Fig. 2).[2]",
                "The next one is here.",
                "See p. 15 of ref. 3 for more.",
                "As was shown.",
                "[4] says the same.",
                "By Dr. Smith et al. (2020) it was seen.",
                "По данным И. И. Иванова (см. рис. 2) это так.",
            ],
        )
        self.assertEqual([len(p["cites"]) for p in parsed["phrases"]], [1, 1, 0, 1, 0, 1, 1, 0])
        for whole in (
            "It was seen in crystals (T. Schirmer, private communication) and later.",
            "The gene (accession no. AI979399) was bought.",
        ):
            self.assertEqual(len(read(whole)[1]["phrases"]), 1, whole)

    def test_points_of_a_list(self):
        reading, parsed = read(
            "Walls stop the light [1]. \u2022 holes let it through [2] \u2022 nobody knows why." + NUMBERED
        )
        self.assertEqual(
            [(reading.text[slice(*p["at"])], len(p["cites"])) for p in parsed["phrases"]],
            [("Walls stop the light [1].", 1), ("\u2022 holes let it through [2]", 1), ("\u2022 nobody knows why.", 0)],
        )

    def test_the_words_that_are_looked_for(self):
        reading, parsed = read("Aspirin lowers [1], as Smith et al. (2020) say, the risk of stroke [2, 3]." + NUMBERED)
        self.assertEqual(
            manuscript.claim_of(reading.text, parsed, parsed["phrases"][0]),
            "Aspirin lowers, as say, the risk of stroke.",
        )

    def test_words_with_an_address_behind_them(self):
        """A name that leads to its site, as papers on software write it, is a word of the sentence, and the best one to
        look for. An address that stands in the text itself is none, nor is a piece of one that a line has cut."""
        said = [
            "The jobs of pondmq (Roe, 2019) ran fast; for more see https://ponds.example/",
            "jobs/all of last year.",
            "",
            "Repository",
        ]
        listed = column(["Roe, R. (2019). Jobs in a pond. J Test, 1, 2-3."], 54, 600)
        page = [(54, 740, 14, "How ponds are kept"), *column(said, 54, 700), (54, 630, 12, "References"), *listed]
        plain, links = files.read("m.pdf", make_pdf([page])), []
        for words in ("pondmq", "jobs/all", "Repository"):
            at = plain.text.index(words)
            _, left, top, right, bottom = plain.rectangles(at, at + len(words))[0]
            box = (left * 612, (1 - bottom) * 792, right * 612, (1 - top) * 792)
            links.append((0, box, f"https://ponds.example/{words}"))
        reading, parsed = read("", "m.pdf", make_pdf([page], links=links))
        written = [one["written"] for one in parsed["cites"]]
        self.assertEqual(written, ["pondmq", "(Roe, 2019)", "https://ponds.example/jobs/all", "Repository"])
        claim = manuscript.claim_of(reading.text, parsed, parsed["phrases"][1])
        self.assertEqual(claim, "The jobs of pondmq ran fast; for more see of last year.")
        silent = [manuscript.says_nothing(reading.text, parsed, phrase) for phrase in parsed["phrases"]]
        self.assertEqual(silent, [False, False, True])

    def test_a_highlight_covers_the_phrase_and_nothing_else(self):
        pdf = make_pdf(
            [
                column(
                    [
                        "Aspirin lowers the risk of stroke [1]. Bleeding is more com-",
                        "mon with it [2]. We followed adults.",
                    ],
                    54,
                    700,
                )
            ]
        )
        reading, parsed = read("", "m.pdf", pdf)
        self.assertEqual([reading.rectangles(*p["at"])[0][0] for p in parsed["phrases"]], [0, 0, 0])
        self.assertEqual([len(reading.rectangles(*p["at"])) for p in parsed["phrases"]], [1, 2, 1])
        self.assertTrue(run("x").startswith("<w:r>"))


if __name__ == "__main__":
    unittest.main()
