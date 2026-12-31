# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""A source as sentences: a file that the person gave, a saved page, and what is left out."""

import unittest
from urllib.parse import unquote

from sayswhere.sources.cutting import cut, from_file, is_it
from sayswhere.sources.jumping import jump
from sayswhere.sources.places import find, pages_named, places
from sayswhere.text.marks import GAP
from sayswhere.text.words import keys
from tests.support.files import column, make_pdf


class CuttingTests(unittest.TestCase):
    def test_a_file_that_the_person_gave(self):
        body = column(
            [
                "Many people take small doses of aspirin every day, and their doc-",
                "tors do not agree on what the small doses do.",
                "",
                "In a trial of adults aspirin lowered the risk of a first stro-",
                "ke by a fifth over five years,^{3} and the effect stayed after that.",
            ],
            72,
            700,
        )
        listed = column(
            [
                "References",
                "1. Roe A. Aspirin and the risk of a first stroke. J Neurol 2001;5:1-9.",
                "2. Poe B. The first stroke. Stroke 2003;8:20-31.",
                "3. Lee C. Aspirin, five years on. Lancet 2004;363:77-80.",
            ],
            72,
            500,
        )

        def page(n, lines):
            return [*lines, (300, 30, 10, str(n))]

        data = make_pdf(
            [
                page(
                    145,
                    column(
                        [
                            "Aspirin and stroke: a trial",
                            "",
                            "We thank everybody who took part in this long trial of ours.",
                        ],
                        72,
                        700,
                    ),
                ),
                page(146, body),
                page(147, listed),
            ]
        )
        item = from_file("paper.pdf", data)
        self.assertEqual((item["outcome"], item["numbers"]), ("read", ["145", "146", "147"]))
        texts = [one["text"] for one in item["sentences"]]
        # its own list of references says nothing
        self.assertFalse([t for t in texts if "Roe A." in t or "Lancet" in t], texts)
        best = places("Aspirin lowers the risk of a first stroke", item["sentences"])[0]
        self.assertEqual(
            (best["page"], best["text"][:74]),
            (1, "In a trial of adults aspirin lowered the risk of a first stroke by a fifth"),
        )
        self.assertEqual(
            unquote(jump(item["sentences"], best["n"], keys("Aspirin lowers the risk of a first stroke"))),
            ":~:text=aspirin lowered the risk of a first",
        )
        # its number is raised
        self.assertEqual([one["text"][:10] for one in item["sentences"] if one.get("relays")], ["In a trial"])
        named = places("We thank aspirin", item["sentences"], on=pages_named(item["numbers"], "145"))
        self.assertEqual((named[0]["page"], named[0]["named"]), (0, True))
        first = places(
            "The small doses of aspirin lower the risk of a stroke",
            item["sentences"],
            on=pages_named(item["numbers"], "145"),
        )[0]
        self.assertEqual((first["page"], "named" in first), (0, True))  # though another page is closer to the phrase
        self.assertTrue(
            is_it(item, "Aspirin and stroke: a trial") and not is_it(item, "Soil acidity and the growth of barley")
        )

    def test_a_page_that_the_person_saved(self):
        """It is read as a page of the web is, whatever its name says and in the encoding that it names."""
        page = (
            "<!-- saved -->\n<!DOCTYPE html><html><head><title>A trial</title><meta "
            "charset=\"windows-1251\"><script>var hidden = 'aspirin and stroke';</script></head><body>"
            "<nav>Menu Home</nav><p>Аспирин снижает <b>риск</b>.</p><p>Aspirin lowered it by a "
            "<i>fifth</i>.<sup>3</sup></p></body></html>"
        ).encode("cp1251")
        for name in ("saved.html", "saved.HTM", "saved"):
            item = from_file(name, page)
            self.assertEqual(
                [one["text"].rstrip(GAP) for one in item["sentences"]],
                ["Аспирин снижает риск.", "Aspirin lowered it by a fifth."],
            )
            self.assertEqual(
                (item["kind"], item["file"], "url" in item, item["sentences"][1]["relays"]), ("html", name, False, True)
            )
        self.assertEqual(from_file("plain.txt", b"If a < b, the <p> of the test is small.")["kind"], "text")
        with self.assertRaisesRegex(ValueError, "no text in it"):
            from_file("empty.html", b"<html><body><script>1</script></body></html>")

    def test_the_words_of_a_licence(self):
        said = [
            "Barley grows slowly in the cold of the north.",
            "This is an open access article distributed under the terms of the Creative Commons Attribution License.",
            "License: CC BY 4.0",
            "\u00a9 2020 The Authors.",
            "Copyright (c) 2019 by the society.",
            "All rights reserved.",
            "Journals chose a Creative Commons licence in 40 cases of 100.",
        ]
        self.assertEqual([one["text"] for one in cut("\n".join(said))], [said[0], said[-1]])

    def test_what_has_no_stops(self):
        """A table or a list that a file gives as one line of text: too long to be shown as a sentence, it is shown in
        parts, each on its own page. Nothing that was read is left out in silence."""
        cells = [f"antibody{n} rabbit 1:{n}" for n in range(400)]
        text = "The table lists what was used.\n" + "; ".join(cells) + "\nNobody was asked twice."
        pages = [int(k > 5000) for k in range(len(text))]
        parts = cut(text, pages)
        self.assertEqual(
            [parts[0]["text"], parts[-1]["text"]], ["The table lists what was used.", "Nobody was asked twice."]
        )
        self.assertEqual(" ".join(one["text"] for one in parts[1:-1]), "; ".join(cells))
        self.assertLess(max(len(one["text"]) for one in parts), 501)
        self.assertTrue(
            all(one["text"].endswith(";") for one in parts[1:-2]), [one["text"][-20:] for one in parts[1:-2]]
        )
        self.assertEqual({one["page"] for one in parts}, {0, 1})
        self.assertEqual([one["text"] for one in find("antibody399", parts)][0][-24:], "antibody399 rabbit 1:399")
        self.assertEqual([len(one["text"]) for one in cut("A" * 1600)], [500, 500, 500, 100])  # no word ends in it
        long = ("It was a long sentence of a law, " * 40)[:-2] + "."
        self.assertEqual([one["text"] for one in cut(long)], [long])  # as long as it may be


if __name__ == "__main__":
    unittest.main()
