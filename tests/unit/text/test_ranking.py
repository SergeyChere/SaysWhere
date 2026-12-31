# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""How close a sentence is to a phrase."""

import unittest

from sayswhere.text.ranking import scores


class RankingTests(unittest.TestCase):
    def test_places_that_are_equally_close(self):
        """Two sentences that share as much with the phrase are equal to the last digit, or their order would be a
        matter of chance: a set gives its words in another order every time that Python is started."""
        for n in range(40):
            pairs = [(f"one{n}{kind}", f"two{n}{kind}") for kind in "abcdefgh"]
            others = [set(pair) for often, pair in enumerate(pairs, 1) for _ in range(often)]
            first, second = scores(
                {word for pair in pairs for word in pair},
                [{one for one, _ in pairs}, {two for _, two in pairs}, *others],
            )[:2]
            self.assertEqual(first, second)


if __name__ == "__main__":
    unittest.main()
