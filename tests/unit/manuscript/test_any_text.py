# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""No text breaks the reading, whatever stands in it."""

import random
import unittest

from tests.support.manuscripts import read


class AnyTextTests(unittest.TestCase):
    PIECES = [
        [
            "Smith",
            "Lee",
            "van der Berg",
            "Das",
            "World Tensor Organization",
            "The tables team",
            "Inc.",
            "He",
            "Will",
            "O\u2019Neil",
            "J. Smith",
            "Иванов",
            "pyread",
        ],
        [
            "2018",
            "2018a",
            "2018a-c",
            "2018; 2019a",
            "2019",
            "2020",
            "n.d.",
            "n.d.-a",
            "in press",
            "submitted, 2020",
            "1900/1955",
            "[1900] 1955",
            "2010\u20132014",
        ],
        [
            "(",
            ")",
            "[",
            "]",
            ";",
            ",",
            "&",
            "and",
            "et al.",
            "see",
            "e.g.,",
            "p. 5",
            "Theorem 2",
            "Sections 2 and 3",
            "and references therein",
            "\u2013",
            ".",
            "?",
            "ibid.",
            "(WTO)",
            "\n",
            "\n\n",
            "A towns' sentence.",
        ],
        [
            "1",
            "2",
            "3",
            "12",
            "57",
            "\u00b9",
            "\u00b2",
            "\u2074",
            "\u207b",
            "^3",
            "[1]",
            "[2, 3]",
            "(1)",
            "x[1]",
            "f(x, y[2])",
            "10",
            "a",
            "cm",
            "H1N1",
            "10.1000/a",
            "https://example.org/a",
        ],
    ]
    ENTRIES = [
        "Smith, J. (2018a). One. J Test, 1, 1-9.",
        "Smith, J. (2018b). Two. J Test, 1, 1-9.",
        "Lee, C., & Smith, J. (2019). Three. J Test, 2, 3-4.",
        "\u2014\u2014\u2014. 2020. Four. J Test, 3, 4-5.",
        "World Tensor Organization. (2020). Five. Oslo.",
        "The tables team. (2018). Six. https://example.org/six",
        "Inc., D. (n.d.-a). Seven. https://example.org/7",
        "Das, S. (in press). Eight. J Test.",
        "He, K. (2019). Nine. J Test, 9, 1-9.",
        "239. doi:10.1000/b",
        "",
        "Table 1. No entry",
        "\u2014, and K. Doe, 2005: More.",
    ]

    def test_no_text_breaks_the_reading(self):
        for seed in range(2000):
            some = random.Random(seed)
            text = "".join(
                some.choice(some.choice(self.PIECES)) + some.choice(("", " ", " ")) for _ in range(some.randint(1, 90))
            )
            style, listed = (
                some.choice(("%s", "%s", "[{n}] %s", "{n}. %s", "{n} %s")),
                some.sample(self.ENTRIES, some.randint(0, len(self.ENTRIES))),
            )
            text += some.choice(("\n\nReferences\n", "\n\n")) + "\n".join(
                style.replace("{n}", str(n)).replace("%s", one) for n, one in enumerate(listed, 1)
            )
            with self.subTest(seed=seed):
                reading, parsed = read(text)
                self.assertTrue(
                    all(0 <= cite["at"][0] <= cite["at"][1] <= len(reading.text) for cite in parsed["cites"])
                )


if __name__ == "__main__":
    unittest.main()
