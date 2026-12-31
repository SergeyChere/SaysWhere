# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 SergeyChere
"""The languages of the window: each has every text that the window can show, and none that it no longer shows."""

import json
import re
import unittest

from sayswhere.window.handler import PAGE
from tests.support.texts import literals, of_the_program, templates

FILES = {one.stem: one for one in sorted((PAGE / "languages").glob("*.json"))}
CHOICE = re.search(r"LANGUAGES = \{(.*?)\}", (PAGE / "scripts" / "language.js").read_text(encoding="utf-8"), re.S)[1]
NAMES = dict(re.findall(r'(\w+): "([^"]+)"', CHOICE))  # each by its own name
CODES = {  # between quotes in the scripts, and seen by nobody, or the same in every language
    "1500px 0px",
    "Content-Type",
    "Ctrl+C",
    "Digit",
    "Enter",
    "Escape",
    "Google",
    "Google Scholar",
    "KeyZ",
    "NotAllowedError",
    "Numpad",
    "SaysWhere",
    "Translator",
    "banner alarm bad",
    "bare plain here",
    "button, a",
    "cites ",
    "does not confirm",
    "input, textarea, select",
    "li.on a",
    "noopener noreferrer",
    "note about",
    "place not found",
    '{"closed": true}',
}
SEEMS_SAID = re.compile(r"[^\W\d_]{2}.*\s|\s.*[^\W\d_]{2}|^[A-Z][a-z]")
TONGUES = re.compile(r"(?:[a-z]{2}(?:-\w+)? ){9}")  # a list of codes of languages
WORDS = re.compile(r"[^\W\d_]{2}")
SLOT = re.compile(r"\{\d+\}")


def said() -> set[str]:
    """Without a word in it, a text is the same everywhere."""
    seem = {one for one in literals() if SEEMS_SAID.search(one) and not TONGUES.match(one)}
    return (
        {one for one in seem | templates() | of_the_program() if WORDS.search(SLOT.sub("", one))}
        - CODES
        - {*NAMES.values()}
    )


class LanguageTests(unittest.TestCase):
    def test_every_text_stands_in_every_language(self):
        """A new text comes with its translations. Who does not speak a language may ask for them in the pull request."""
        for language, file in FILES.items():
            missing = said() - set(json.loads(file.read_text(encoding="utf-8")))
            self.assertEqual(sorted(missing), [], f"{language}: not translated, or to be named in CODES")

    def test_no_language_has_a_text_that_is_gone(self):
        known = literals() | templates() | of_the_program()
        for language, file in FILES.items():
            self.assertEqual(sorted(set(json.loads(file.read_text(encoding="utf-8"))) - known), [], language)

    def test_what_is_put_into_a_text(self):
        """And the spaces at its ends, for another piece stands beside it."""
        for language, file in FILES.items():
            for english, other in json.loads(file.read_text(encoding="utf-8")).items():
                with self.subTest(language, text=english):
                    self.assertEqual(sorted(SLOT.findall(other)), sorted(SLOT.findall(english)))
                    ends = [(one[:1].isspace(), one[-1:].isspace()) for one in (english, other)]
                    self.assertEqual(ends[0], ends[1])

    def test_the_choice_names_them(self):
        self.assertEqual(sorted(NAMES), sorted(["en", *FILES]))


if __name__ == "__main__":
    unittest.main()
