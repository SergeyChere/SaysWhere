# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 SergeyChere
"""Sentences whose parts stay apart."""

import copy
import tempfile
import unittest
from pathlib import Path

from sayswhere import home
from sayswhere.text import Worded, in_pieces, joined


class WordedTests(unittest.TestCase):
    def test_it_is_a_text_like_any_other(self):
        said = Worded("{0} has {1} boats", "The pond", 3)
        self.assertEqual(said, "The pond has 3 boats")
        self.assertEqual((said.words, said.parts), ("{0} has {1} boats", ("The pond", "3")))

    def test_braces_in_what_was_put_in(self):
        """As a title has them that was written in TeX."""
        said = Worded("not found: {0}", "The {B}oats of {0}")
        self.assertEqual(said, "not found: The {B}oats of {0}")
        self.assertEqual(copy.deepcopy(said).parts, said.parts)

    def test_what_the_window_is_sent(self):
        near = Worded("the closest is {0}", joined(["Brandt", Worded("{0} others", 2)], " and "))
        self.assertEqual(near, "the closest is Brandt and 2 others")
        names = {"worded": "{0} and {1}", "with": ["Brandt", {"worded": "{0} others", "with": ["2"]}]}
        said = {"near": [{"worded": "the closest is {0}", "with": [names]}], "year": 2012}
        self.assertEqual(in_pieces({"near": (near,), "year": 2012}), said)

    def test_it_is_written_down_and_read_again(self):
        note = {"note": Worded("{0} did not answer", "Crossref")}
        with tempfile.TemporaryDirectory() as folder:
            home.save(Path(folder) / "works.json", note)
            read = home.load(Path(folder) / "works.json", None)
        self.assertEqual((read, read["note"].parts), (note, ("Crossref",)))


if __name__ == "__main__":
    unittest.main()
