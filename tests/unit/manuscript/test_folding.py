# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""A list of references in a text whose lines are broken at some width, as in an e-mail."""

import textwrap
import unittest

from tests.support.manuscripts import BEHIND, BOATS, read

LONG = "Roe A. What is known of boats. https://boats.example.org/what-the-ducks-have-seen-in-the-winter-of-2001"


def broken(text: str) -> list[str]:
    return textwrap.wrap(text, 40, break_long_words=False, break_on_hyphens=False)


class FoldingTests(unittest.TestCase):
    def test_every_entry_is_put_together(self):
        """And the text behind the list is broken as well: it is no part of the last one."""
        listed = [*BOATS[:3], LONG, BOATS[3]]
        for form in ("{}. {}", "[{}] {}", "{1}"):
            above = [line for n, one in enumerate(listed, 1) for line in broken(form.format(n, one))]
            for name, behind in {**BEHIND, "nothing": ""}.items():
                below = [line for one in behind.split("\n") for line in broken(one)]
                _, parsed = read("\n".join(["Boats sink in the first night.", "References", *above, *below]))
                self.assertEqual([one["text"] for one in parsed["sources"] if one["listed"]], listed, (form, name))

    def test_the_place_of_an_entry_is_that_of_its_lines(self):
        above = [line for one in BOATS for line in broken(one)]
        reading, parsed = read("\n".join(["Boats sink in the first night.", "References", *above]))
        for one, said in zip(parsed["sources"], BOATS):
            self.assertEqual(" ".join(reading.text[slice(*one["at"])].split()), said)

    def test_paragraphs_stay_as_they_are(self):
        _, parsed = read("\n".join(["Boats sink in the first night.", "References", *BOATS]))
        self.assertEqual([one["text"] for one in parsed["sources"]], BOATS)


if __name__ == "__main__":
    unittest.main()
