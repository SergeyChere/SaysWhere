# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 SergeyChere
"""In what the window is shown."""

import os
import unittest
from pathlib import Path, PureWindowsPath
from unittest import mock

from sayswhere.window import showing

ADDRESS = "http://127.0.0.1:8425/?key=made-up"
CHROME = r"C:\Program Files\Browser\chrome.exe"


class ShowingTests(unittest.TestCase):
    def shown_by(self, program: str, fails: bool = False) -> tuple[list, list]:
        """What was started, and what went to the browser as any address does."""
        started = mock.Mock(side_effect=OSError if fails else None)
        with (
            mock.patch.object(showing, "usual_browser", return_value=PureWindowsPath(program) if program else None),
            mock.patch.object(showing.subprocess, "Popen", started),
            mock.patch.object(showing.webbrowser, "open") as opened,
        ):
            showing.show(ADDRESS)
        return [one.args[0] for one in started.call_args_list], [one.args[0] for one in opened.call_args_list]

    def test_a_window_of_its_own(self):
        self.assertEqual(self.shown_by(CHROME), ([[CHROME, f"--app={ADDRESS}"]], []))

    def test_a_browser_that_has_none(self):
        """It is the person's own choice, and he is signed in there."""
        self.assertEqual(self.shown_by(r"C:\Browser\firefox.exe"), ([], [ADDRESS]))
        self.assertEqual(self.shown_by(""), ([], [ADDRESS]))

    def test_a_browser_that_does_not_start(self):
        self.assertEqual(self.shown_by(CHROME, fails=True)[1], [ADDRESS])

    def test_the_program_in_a_command(self):
        for command in (f'"{CHROME}" --single-argument %1', f"{CHROME} -- %1"):
            self.assertEqual(showing.program_of(command), PureWindowsPath(CHROME))
        self.assertIsNone(showing.program_of(""))

    def test_what_this_system_says(self):
        """On Windows the real one: a program that is there, if it is told at all."""
        found = showing.usual_browser()
        self.assertTrue(found is None or os.name == "nt" and Path(found).is_file(), found)


if __name__ == "__main__":
    unittest.main()
