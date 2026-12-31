# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""What stays of a manuscript that the person has removed: nothing."""

import shutil
import unittest
from unittest import mock

from sayswhere import home
from sayswhere.review.answers import CONFIRMS, DENIES
from sayswhere.review.document import Document
from tests.support.cases import TEXT, ReviewCase


class RemovingTests(ReviewCase):
    def answered(self, name: str, text: str, answer: str) -> Document:
        """A manuscript with one answer in it, and a file that the person gave."""
        document = self.home.add(name, text.encode())
        self.read(document)
        i, one = self.check(document, "Aspirin lowers the risk")
        document.give(i, one["source"], one["cite"], "own.txt", b"Aspirin lowered the risk, says this file of mine.")
        place = document.view(i, one["source"])["places"][0]
        document.answer(
            {"phrase": i, "source": one["source"], "place": place["n"], "answer": answer, **self.sha(document, one)}
        )
        return document

    def sha(self, document: Document, one: dict) -> dict:
        return {"sha256": document.library.item(one["source"])["sha256"]}

    def kept(self) -> str:
        """All that stands in the person's folder: the names of the files, and their words."""
        files = [path for path in home.folder().rglob("*") if path.is_file()]
        return "\n".join(f"{path}\n{path.read_bytes().decode('utf-8', 'replace')}" for path in files)

    def test_nothing_of_it_stays(self):
        gone = self.answered("the glass boats.txt", TEXT, CONFIRMS)
        stays = self.answered("the ponds.txt", TEXT.replace("Lyon", "Oslo"), DENIES)
        with open(self.home.answers.path, "a", encoding="utf-8") as out:
            out.write('{"document": "cut off when the computer was switched off')
        self.home = self.begun()
        self.assertIn("glass boats", self.kept())
        self.assertTrue(self.home.remove(gone.id))
        for left in ("glass boats", gone.id, "cut off"):
            self.assertNotIn(left, self.kept())
        self.assertEqual([one["name"] for one in self.home.listed()], ["the ponds.txt"])
        for owner in (self.home, self.begun()):  # now, and at the next start
            answers = owner.document(stays.id).answers_that_stand().values()
            self.assertEqual([line["answer"] for line in answers], [DENIES])
        self.assertFalse(self.home.remove(gone.id))

    def test_it_is_not_opened_for_that(self):
        """Its sources would be asked for; and one that a newer SaysWhere cannot read would stay for ever."""
        document = self.home.add("boats.txt", TEXT.encode())
        self.read(document)
        (document.folder / "original").write_bytes(b"\x00\x01\x02 no text")
        self.home, asked = self.begun(), len(self.services.hits)
        self.assertTrue(self.home.remove(document.id))
        self.assertEqual((self.home.listed(), len(self.services.hits)), ([], asked))

    def test_a_file_that_is_in_use(self):
        """The manuscript is listed until all of it is gone, so that it can be removed once more."""
        document = self.answered("boats.txt", TEXT, CONFIRMS)
        with mock.patch.object(shutil, "rmtree", side_effect=PermissionError("in use")), self.assertRaises(OSError):
            self.home.remove(document.id)
        self.assertEqual([one["name"] for one in self.home.listed()], ["boats.txt"])
        self.assertTrue(self.home.remove(document.id))
        self.assertNotIn("boats", self.kept())


if __name__ == "__main__":
    unittest.main()
