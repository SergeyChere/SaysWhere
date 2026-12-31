# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The places of a source that are closest to a phrase."""

import unittest

from sayswhere.sources.cutting import cut
from sayswhere.sources.places import find, pages_named, places, places_by_ways


class PlaceTests(unittest.TestCase):
    def test_the_closest_places_first(self):
        text = (
            "We grew barley.\nAspirin lowered the risk of stroke by a fifth. Bleeding was rare in both groups of "
            "adults.\nThe stroke unit was in Lyon."
        )
        sentences = cut(text)
        found = places("Aspirin lowers the risk of stroke", sentences)
        self.assertEqual(
            [p["text"] for p in found],
            [
                "Aspirin lowered the risk of stroke by a fifth.",
                "The stroke unit was in Lyon.",
                "We grew barley.",
                # of a short text everything is shown
                "Bleeding was rare in both groups of adults.",
            ],
        )
        self.assertEqual(
            [found[0]["text"][a:b] for a, b in found[0]["words"]], ["Aspirin", "lowered", "risk", "stroke"]
        )
        many = cut("\n".join(f"Aspirin and stroke, sentence number {n}." for n in range(30)))
        self.assertEqual((len(places("aspirin and stroke", many)), len(places("barley", many))), (10, 0))

    def test_a_thought_in_several_ways(self):
        """What stands high for most of them goes before the first one of a single way."""
        sentences = cut(
            "Glass boats sink in the first night.\nA hull of glass does not last until the morning.\n"
            "Boats are painted in spring.\nThe night was cold."
        )
        ways = ["Glass boats sink at night", "a glass hull does not last", "glass sinks"]
        found = places_by_ways(ways, sentences, 2)
        self.assertEqual([one["n"] for one in found], [0, 1])
        self.assertEqual([found[1]["text"][a:b] for a, b in found[1]["words"]][:2], ["hull", "glass"])
        self.assertEqual([one["n"] for one in places_by_ways(ways[1:2], sentences, 1)], [1])
        # of a short text everything is shown, and what has none of the words comes last
        self.assertEqual([one["n"] for one in places_by_ways(["snow", "the paint of a boat"], sentences)], [2, 0, 1, 3])
        self.assertEqual(places_by_ways([], sentences), [])

    def test_the_beginning_of_a_paper(self):
        """What others cite of a paper mostly stands in its title and its abstract: a sentence there that shares two
        words of three with the phrase goes before one of the methods that shares them all, but not one that shares a
        single word."""
        town = [f"Town number {n} keeps a book of its bridges." for n in range(2, 60)]
        early, late, little = (
            "Boats of paper leak within an hour.",
            "The boats of paper that leak were dried on the pond.",
            "The pond was dug by hand.",
        )

        def found(*said):
            return [one["text"] for one in places("Boats leak on every pond", cut("\n".join(said)), 2)]

        self.assertEqual(found(town[0], early, *town[1:], late), [early, late])
        self.assertEqual(found(town[0], little, *town[1:], late), [late, little])
        self.assertEqual(found(*town, early, late), [late, early])

    def test_a_word_that_all_sources_have(self):
        """ "Result" and "particularly" may stand but once in a source, and say nothing of it all the same: every paper
        has them."""
        town = [f"Town number {n} keeps a book of its bridges." for n in range(2, 30)]
        empty, meant = "The result was particularly clear.", "Boats of paper leak."

        def found(**more):
            return places("As a result boats leak particularly", cut("\n".join([*town, empty, meant])), 1, **more)[0][
                "text"
            ]

        self.assertEqual((found(), found(common={"result": 1.0, "particu": 0.9, "boat": 0.1})), (empty, meant))

    def test_a_board_drawn_with_letters(self):
        """The text of a PDF holds the squares of a chess board as letters: its rows are numbered, and it is no place.
        The person finds it by its words all the same."""
        board = (
            " ".join(f"{8 - n} {'0Z0Z0Z0Z' if n % 2 == 0 else 'Z0ZKZ0Z0'}" for n in range(8))
            + " a b c d e f g h, the first row"
        )
        sentences = cut(
            "\n".join(
                [f"The judges of town number {n} came by train." for n in range(30, 60)]
                + ["The judges sat in the first row of the hall, and saw every move.", board]
            )
        )
        found = places("Within 4 hours the 8 judges in the first row had seen 7 of the 20 moves", sentences)
        self.assertEqual(
            (found[0]["text"], board in [one["text"] for one in found]),
            ("The judges sat in the first row of the hall, and saw every move.", False),
        )
        self.assertEqual([one["text"] for one in find("first row", sentences)], [sentences[-2]["text"], board])
        for said in (
            "The marks H3K4me3, H3K27ac, H3K9me3 and H3K36me3 were seen.",
            "H3K4me3 H3K27ac H3K9me3 H3K36me3 row",
            "8 4 7 2 1 0 0 12",
            "It is 0Z0Z0Z0Z here.",
        ):
            self.assertEqual(
                places("The mark H3K4me3 was seen in row 8, it is here", [{"text": said}, *sentences])[0]["text"], said
            )

    def test_every_place_with_the_words_that_the_person_types(self):
        sentences = cut(
            "Aspirin lowered the risk by 0.5 a year. Cafés were open. The risk of bleeding rose.\nNobody took "
            "aspirin at risk of a bleed. It was 5 or 0. It was 1\u00b739 then."
        )

        def said(words):
            return [(one["n"], [one["text"][a:b] for a, b in one["words"]]) for one in find(words, sentences)]

        self.assertEqual(said("risk"), [(0, ["risk"]), (2, ["risk"]), (3, ["risk"])])
        self.assertEqual(said("Bleed RISK"), [(2, ["risk", "bleeding"]), (3, ["risk", "bleed"])])
        self.assertEqual(
            (said("cafe"), said("0.5"), said("horse"), said(" ,"), said("isk")),
            ([(1, ["Cafés"])], [(0, ["0.5"])], [], [], []),
        )
        self.assertEqual(
            (said("1.39"), said("1\u00b739"), said("39")), ([(5, ["1\u00b739"])], [(5, ["1\u00b739"])], [])
        )
        self.assertEqual(len(find("risk", sentences, 2)), 2)

    def test_the_pages_that_the_author_names(self):
        numbers = ["1044", "1045", "1046", "1047", ""]
        self.assertEqual(
            [pages_named(numbers, said) for said in ("1045", "1045-1047", "1045-7", "12", "", "p")],
            [{1}, {1, 2, 3}, {1, 2, 3}, set(), set(), set()],
        )


if __name__ == "__main__":
    unittest.main()
