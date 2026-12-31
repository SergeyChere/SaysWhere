# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 SergeyChere
"""In what the person sees the window."""

from __future__ import annotations

import os
import re
import subprocess
import webbrowser
from pathlib import PureWindowsPath

ABLE = ("brave.exe", "chrome.exe", "msedge.exe", "vivaldi.exe")  # to show a page without tabs and without an address
CHOICE = r"Software\Microsoft\Windows\Shell\Associations\UrlAssociations\http\UserChoice"


def show(address: str) -> None:
    """In a window of its own, with the icon of SaysWhere, if the browser that the person uses can do that; else in a
    tab. Another browser is not taken: papers open in the same one, and there the person is signed in to a library."""
    program = usual_browser()
    if program and program.name.lower() in ABLE:
        try:
            subprocess.Popen([str(program), f"--app={address}"], close_fds=True)
            return
        except OSError:
            pass  # it was moved, say
    webbrowser.open(address)


def usual_browser() -> PureWindowsPath | None:
    """The program that opens web pages, as Windows knows it; None if it does not tell, and on other systems."""
    if os.name != "nt":
        return None
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, CHOICE) as key:
            chosen = winreg.QueryValueEx(key, "ProgId")[0]
        command = winreg.QueryValue(winreg.HKEY_CLASSES_ROOT, rf"{chosen}\shell\open\command")
    except OSError:
        return None
    return program_of(command)


def program_of(command: str) -> PureWindowsPath | None:
    """C:\\Program Files\\...\\chrome.exe out of the command with which Windows opens a page."""
    found = re.match(r'"([^"]+)"|(.+?\.exe)\b', command.strip(), re.IGNORECASE)
    return PureWindowsPath(found[1] or found[2]) if found else None
