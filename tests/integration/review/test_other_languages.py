# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""A manuscript in one language, and a source in another: they share no words, so the page has the phrase translated."""

from tests.support.cases import ReviewCase
from tests.support.manuscripts import IN_RUSSIAN


class OtherLanguagesTests(ReviewCase):
    def test_a_phrase_in_the_language_of_the_source(self):
        """The page gets the phrase to translate, and asks with the translation."""
        document = self.home.add("рукопись.txt", IN_RUSSIAN.encode())
        self.read(document)
        i, one = self.check(document, "Аспирин снижает")
        view = document.view(i, one["source"])
        self.assertEqual((view["language"], view["foreign"], view["turned"]), ("en", document.paper.claims[i], ""))
        self.assertEqual([place["words"] for place in view["places"] if place["words"]], [])
        turned = "Aspirin lowers the risk of stroke by a sixth"
        view = document.view(i, one["source"], turned=turned)
        self.assertEqual((view["turned"], view["foreign"]), (turned, document.paper.claims[i]))
        first = view["places"][0]
        self.assertTrue(first["text"].startswith("Daily aspirin lowered the risk of stroke by a fifth"), first)
        marked = [first["text"][start:end] for start, end in first["words"]]
        self.assertEqual(marked, ["aspirin", "lowered", "risk", "stroke"])

    def test_one_language(self):
        """Then there is nothing to translate; nor where a language cannot be told."""
        document = self.home.add("short.txt", IN_RUSSIAN.encode())
        i, one = self.check(document, "Аспирин снижает")
        said = "Аспирин и инсульт\n\nАспирин снижает риск инсульта, и это не ново: так было и раньше, как и у нас."
        document.give(i, one["source"], one["cite"], "своя.txt", said.encode())
        self.assertEqual([document.view(i, one["source"])[key] for key in ("language", "foreign")], ["ru", ""])
        document.give(i, one["source"], one["cite"], "words.txt", b"Aspirin stroke trial. Nurses.")
        self.assertEqual([document.view(i, one["source"])[key] for key in ("language", "foreign")], ["", ""])
