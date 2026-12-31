# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Where sentences end in languages that have no capitals, or stops of their own."""

import unittest

from sayswhere.text.sentences import sentence_spans


class SentenceTests(unittest.TestCase):
    def test_letters_without_capitals(self):
        for sentences in (
            ["종이배는 찬물에서 한 시간 뜬다.", "나무배는 더 오래 뜬다."],
            ["나무배도 뜰 수 있는 것.", "종이배는 가라앉는다."],  # a word of one letter is no initial
            ["תטוף סירת הנייר שעה.", "סירת העץ צפה יותר."],
            ["تطفو قوارب الورق ساعة.", "لماذا تطفو؟", "لأن د. محمد طواها."],
            ["काग़ज़ की नाव एक घंटे तैरती है।", "लकड़ी की नाव देर तक तैरती है।"],
        ):
            self.assertEqual(self.cut(" ".join(sentences)), sentences)

    def test_stops_that_no_space_follows(self):
        for sentences in (
            ["纸船在冷水中漂浮一小时。", "木船漂得更久！", "为什么？", "pH 值是 7.2，木头很轻。"],
            ["紙の船は冷たい水に一時間浮かぶ。", "木の船はもっと長く浮かぶ。"],
        ):
            self.assertEqual(self.cut("".join(sentences)), sentences)

    def test_signs_of_formulas_begin_none(self):
        said = "The boats of set F. ˆ is a hat that no boat has."
        self.assertEqual(self.cut(said), [said])

    @staticmethod
    def cut(text: str) -> list[str]:
        return [text[start:end] for start, end in sentence_spans(text)]


if __name__ == "__main__":
    unittest.main()
