# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The page of the window: every script uses only those below it, as docs/repository.md has them, and no program stands in
the page itself. The rest of its form is Biome's to check (biome.json)."""

import re
import unittest

from sayswhere.window.handler import KINDS, PAGE, PARTS, POLICY
from tests.support import ROOT

SCRIPTS = PAGE / "scripts"
IMPORT = re.compile(r'^(?:import|export) [^"]*?from "\./(\w+)\.js";$', re.M | re.S)


def uses() -> dict[str, set[str]]:
    """A script -> those that it imports."""
    return {one.stem: set(IMPORT.findall(one.read_text(encoding="utf-8"))) for one in sorted(SCRIPTS.glob("*.js"))}


class PageTests(unittest.TestCase):
    def test_the_map_of_the_scripts(self):
        """From the top down: it names all of them, and none uses one above it."""
        said = (ROOT / "docs" / "repository.md").read_text(encoding="utf-8")
        part = said.split("## The page")[1].split("## ")[0]
        listed = [one for line in re.findall(r"^    (\S.*?)  ", part, re.M) for one in re.findall(r"\w+", line)]
        self.assertEqual(sorted(listed), sorted(uses()))
        for name, used in uses().items():
            above = [one for one in used if listed.index(one) <= listed.index(name)]
            self.assertEqual(above, [], f"{name} uses what stands above it")

    def test_every_script_is_used(self):
        known, waiting = set(), {"main"}
        while waiting:
            known |= waiting
            waiting = {one for name in waiting for one in uses()[name]} - known
        self.assertEqual(known, set(uses()))

    def test_no_program_in_the_page_itself(self):
        """Then the browser can be told to run none but these files: words of a manuscript could never be one."""
        page = (PAGE / "index.html").read_text(encoding="utf-8")
        self.assertEqual(re.findall(r"<script[^>]*>[^<]+|<style|\son\w+=|\sstyle=", page), [])
        self.assertNotIn("unsafe", POLICY[1])
        for one in SCRIPTS.glob("*.js"):
            said = one.read_text(encoding="utf-8")
            self.assertEqual(re.findall(r"innerHTML|outerHTML|insertAdjacentHTML|\beval\(|new Function", said), [], one)

    def test_every_file_of_it_is_served(self):
        files = {one.relative_to(PAGE).as_posix() for one in PAGE.rglob("*") if one.is_file()}
        self.assertEqual(files - set(PARTS), {"index.html"})
        self.assertEqual({one.suffix for one in PARTS.values()}, set(KINDS))


if __name__ == "__main__":
    unittest.main()
