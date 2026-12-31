# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""What the person is told of a source without a text."""

import unittest

from sayswhere.sources import unread


class UnreadTests(unittest.TestCase):
    def test_why_there_is_no_text(self):
        for item, said in (
            ({"outcome": "read"}, ""),
            ({}, ""),
            ({"outcome": "closed"}, "The paper is closed: no open copy is known."),
            ({"outcome": "read", "without": "closed"}, "The paper is closed: no open copy is known."),
            ({"outcome": "not-found"}, ""),
            (
                {"outcome": "error", "note": "Crossref did not answer"},
                "The source could not be reached: Crossref did not answer.",
            ),
            ({"outcome": "read", "without": "error"}, "Its text could not be reached."),
            (
                {"outcome": "http-error", "note": "the site answered 404"},
                "The source could not be read (the site answered 404).",
            ),
        ):
            self.assertEqual(unread(item), said, item)

    def test_why_an_open_copy_was_not_read(self):
        for barred, said in (
            ("refused-robots", "Its site does not let programs read it (robots.txt)."),
            ("pdf", "SaysWhere could not read it."),
            ("read", "SaysWhere found another text there, or hardly more than the abstract."),
            ("http-error", "SaysWhere could not get it: the site answered 403."),
        ):
            item = {"outcome": "only-pdf", "barred": barred, "note": "the site answered 403"}
            self.assertEqual(unread(item), f"An open copy exists, a PDF. {said}", barred)


if __name__ == "__main__":
    unittest.main()
