# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Words and numbers: what is one word, and which of them say nothing."""

import unicodedata
import unittest

from sayswhere.files.web import parse_html
from sayswhere.sources.cutting import cut
from sayswhere.sources.places import places
from sayswhere.text.languages import language
from sayswhere.text.words import keys


class WordTests(unittest.TestCase):
    def test_a_number_is_one_word(self):
        """0.5 is neither 0 nor 5; and it is the same number however it is written, with a formula around it or none,
        and with its point in the middle of the line, as The Lancet prints it; a power of ten beside a point is a
        product."""
        for one, other in (
            ("0.5", "0,50"),
            ("1,200", "1200"),
            ("12.40", "12.4"),
            ("5.0", "5"),
            ("1.39", "1\u00b739"),
            ("1.1", "1\u00b710"),
            ("2 10 6", "2\u00b710^6"),
        ):
            self.assertEqual(keys(one), keys(other), (one, other))
        self.assertEqual((keys("0.5"), keys("5 of 0"), keys("10mg")), ({"0.5"}, {"5", "0"}, {"10"}))
        sentences = cut(
            "The yield was 5 tonnes in 0 of 4 years. The farms of the plain keep a book of their plots. The "
            "yield was 0.5 tonnes. Every farm was counted twice."
        )
        self.assertEqual(places("They found a yield of 0.5 tonnes.", sentences)[0]["text"], "The yield was 0.5 tonnes.")
        first = places(
            "The hazard ratio was 1.39 for five more apples a day.",
            cut(
                "The hazard ratio was 1\u00b702 for pears. The hazard ratio was 1\u00b739 for apples. The hazard "
                "ratio was 1\u00b711 for plums. The hazard ratio was 1\u00b75 for five more plums a day."
            ),
        )[0]
        self.assertEqual(
            (first["text"], [first["text"][a:b] for a, b in first["words"]]),
            ("The hazard ratio was 1\u00b739 for apples.", ["hazard", "ratio", "1\u00b739", "apples"]),
        )
        others = "".join(
            f"<p>The number of plots grows with every year of the count, as farm {n} says.</p>" for n in range(30)
        )
        page = parse_html(
            others
            + r'<p>We prove a lower bound of <math alttext="0.5n"><mn>0.5</mn><mi>n</mi></math> here.</p>'
            + others
        ).text
        found = places(
            "Every farm of n plots has at least 0.5n bare ones, a number that no count has beaten.", cut(page)
        )
        self.assertIn("We prove a lower bound of 0.5n here.", [one["text"] for one in found])
        self.assertEqual(
            [one["text"][a:b] for one in found if "bound" in one["text"] for a, b in one["words"]], ["0.5"]
        )

    def test_words_that_begin_as_little_ones_do(self):
        """ "Therapy" begins as "there" does, and "withdrawal" as "with": only the little words themselves say
        nothing."""
        bridges = [{"text": f"The town has {n} bridges and a river."} for n in range(2, 32)]
        found = places(
            "Therapy withdrawal leads to overdose",
            [*bridges[:9], {"text": "Therapy withdrawal was linked to overdose."}, *bridges[9:]],
        )
        self.assertEqual([one["n"] for one in found], [9])
        self.assertEqual(
            keys(
                "There they were with others, over there, within and without them, whereas those which would, "
                "could; therefore the other is mostly moreover"
            ),
            set(),
        )
        self.assertEqual(keys("Это является и они являются, которые также"), set())

    def test_letters_that_no_space_parts(self):
        """In Chinese, Japanese, Korean and Thai two that stand side by side are a word, but for those of Japanese that
        only join the others."""
        for said, words in (
            ("纸船漂浮", {"纸船", "船漂", "漂浮"}),
            ("DNA分子, 12 cm", {"dna", "分子", "12"}),
            ("紙の船がうかぶ", {"紙の", "の船", "船が"}),
            ("종이배는 뜬다", {"종이", "이배", "배는", "뜬다"}),
            ("船", set()),
        ):
            self.assertEqual(keys(said), words, said)
        text = "木头很轻。纸船在冷水中漂浮一小时。鸭子也漂浮。"
        found = places("纸船漂浮在冷水中", cut(text))
        self.assertEqual(found[0]["text"], "纸船在冷水中漂浮一小时。")
        self.assertEqual([found[0]["text"][a:b] for a, b in found[0]["words"]], ["纸船", "在冷水中", "漂浮"])

    def test_a_short_sentence_of_chinese_is_worth_showing(self):
        """Nine letters of it say as much as thirty of English."""
        sentences = [one["text"] for one in cut("木头很轻。没有人知道为什么。船。It is so.")]
        self.assertEqual(sentences, ["木头很轻。", "没有人知道为什么。"])

    def test_a_word_with_signs_that_are_no_letters(self):
        self.assertEqual(keys("काग़ज़ की नाव"), keys("नाव और काग़ज़") - keys("और"))
        self.assertEqual(keys(unicodedata.normalize("NFD", "Zürich über")), keys("Zürich über"))

    def test_the_language(self):
        for said, name in (
            ("Aspirin lowers the risk of stroke in adults, and it is safe.", "en"),
            ("Aspirin senkt die Sterblichkeit nach dem Herzinfarkt, und es ist sicher.", "de"),
            ("Аспирин снижает риск инсульта у взрослых, и это не так опасно, как кажется.", "ru"),
            ("L\u2019aspirine réduit le risque chez les adultes, et elle est sûre pour la plupart.", "fr"),
            ("Aspirin: 12 mg, 40 mg", ""),
            ("", ""),
        ):
            self.assertEqual(language(said), name, said)

    def test_near_languages(self):
        """By the little words that only one of them has."""
        for said, name in (
            ("Bådene af papir er ikke så tunge som dem af træ, og efter en time på søen blev de våde.", "da"),
            ("Båtene av papir er ikke så tunge som de av tre, og etter en time på sjøen ble de våte.", "no"),
            ("Lodě z papíru jsou lehké a plavou jen hodinu, ale ve vodě, která je studená, i déle.", "cs"),
            ("Lode z papiera sú ľahké a plávajú len hodinu, ale vo vode, ktorá je studená, aj dlhšie.", "sk"),
            ("Bådene er ikke så tunge som de var, og det er en god ting for os.", ""),  # nor "da" nor "no"
        ):
            self.assertEqual(language(said), name, said)

    def test_languages_with_letters_of_their_own(self):
        for said, name in (
            ("纸船在冷水中漂浮的时间更长。", "zh"),
            ("紙の船は冷たい水の上でより長く浮かぶ。", "ja"),
            ("종이배는 찬물에서 더 오래 뜬다 (12 cm).", "ko"),
            ("Τα χάρτινα καράβια επιπλέουν.", "el"),
            ("סירות הנייר צפות", "he"),
            ("Boats of paper, 纸船, float for an hour, and they are not as heavy as those of wood.", "en"),
        ):
            self.assertEqual(language(said), name, said)

    def test_letters_with_signs_of_their_own(self):
        """The vowels of Hindi are no letters, and a PDF may give an accent apart from its letter."""
        self.assertEqual(language("काग़ज़ की नाव ठंडे पानी में देर तक तैरती है और वह झील के पार भी जाती है।"), "hi")
        said = "Thuyền giấy nổi lâu hơn trong nước lạnh và không chìm khi có gió, vì các cạnh của nó được gấp lại."
        self.assertEqual(language(unicodedata.normalize("NFD", said)), "vi")


if __name__ == "__main__":
    unittest.main()
