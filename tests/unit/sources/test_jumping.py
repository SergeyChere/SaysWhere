# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The words by which a browser finds a place, and the addresses in an entry."""

import unittest
from urllib.parse import unquote

from sayswhere.sources.cutting import cut
from sayswhere.sources.finder import ADDRESS
from sayswhere.sources.jumping import jump
from sayswhere.text.marks import GAP
from sayswhere.text.words import keys


class JumpingTests(unittest.TestCase):
    def test_the_words_for_the_browser(self):
        """5 to 8 whole words in a row, from a piece where nothing was left out, found once in the source."""
        text = (
            f"Aspirin lowered the risk of stroke in the first trial{GAP}. Aspirin lowered the risk of stroke in the second trial of adults{GAP}, "
            f"by 20% at 100{GAP}^2{GAP} mg. Short{GAP} one{GAP} here{GAP} only{GAP}.\nThe \u201cgood\u201d nurses, in Lyon, wrote down what it cost. The well-known price was 1,200 euro."
        )
        sentences = cut(text)
        want = keys("aspirin lowers the risk of stroke")
        said = [unquote(jump(sentences, i, want)) for i in range(4)]
        self.assertEqual(
            said[:3],
            [":~:text=lowered the risk of stroke in the first", ":~:text=lowered the risk of stroke in the second", ""],
        )
        self.assertEqual(jump(sentences, 3, set()), ":~:text=nurses%2C%20in%20Lyon%2C%20wrote%20down%20what%20it")
        self.assertEqual(jump(sentences, 4, set()), ":~:text=The%20well%2Dknown%20price%20was")
        for one, words in zip(sentences, said):
            words = words.removeprefix(":~:text=")
            self.assertEqual("\n".join(s["text"] for s in sentences).count(words) if words else 1, 1)
            self.assertTrue(not words or any(words in piece for piece in one["text"].split(GAP)))
            self.assertFalse(words.endswith("trial"))  # a word that touches what was left out is not whole on the page
        self.assertEqual(
            jump(cut(f"Aspirin lowers the risk{GAP}. It is so."), 0, want), ":~:text=Aspirin%20lowers%20the"
        )

    def test_addresses(self):
        for entry, address in (
            ("OEIS, oeis.org/A000045, 2026.", "oeis.org/A000045,"),
            ("See www.example.org.", "www.example.org"),
            ("At example.org, 2020.", "example.org"),
            ("https://x.org/a b", "https://x.org/a"),
            ("J.Org.Chem. 2001;5:1.", None),
            ("doi:10.1000/film.org/a", None),
            ("a.smith@example.org", None),
            ("e.g. this one, i.e. that.", None),
            ("Vol.3/4, pp.5", None),
        ):
            self.assertEqual(next(iter(ADDRESS.findall(entry)), None), address, entry)


if __name__ == "__main__":
    unittest.main()
