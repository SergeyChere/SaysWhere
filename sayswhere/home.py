# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 SergeyChere
"""The person's own folder, ~/.sayswhere or what SAYSWHERE_HOME names, apart from the program: the settings (an e-mail
and a key), the manuscripts, the answers, and the one library that the program needs."""

from __future__ import annotations

import importlib
import importlib.metadata
import json
import os
import subprocess
import sys
import threading
import urllib.request
from pathlib import Path

from .text import in_pieces, put_together

BUILT = bool(getattr(sys, "frozen", False))  # one program with Python inside (packaging/): it has its library
NEEDS = "pypdfium2"
VERSION = 5  # its major version


def folder() -> Path:
    named = os.environ.get("SAYSWHERE_HOME")
    path, old = Path(named or Path.home() / ".sayswhere"), Path.home() / ".waldoc"
    if not path.is_dir() and not named and old.is_dir():
        _take_over(old, path)
    if not path.is_dir():
        path.mkdir(parents=True, mode=0o700)  # nobody else on this computer needs to look into it
    return path


def _take_over(old: Path, new: Path) -> None:
    """The folder of the time when the program was called waldoc, until the end of 2026, gets the new name, with the
    manuscripts, the answers and the settings in it. Not while that program is open, which would go on writing under the
    old name; and nothing is begun beside it, for the person would take their work for lost."""
    note = load(old / "window.json", {})
    if running(note.get("port") or 0, note.get("key") or "", "waldoc"):
        why = "waldoc is still open. Press Quit in its window, or Ctrl+C where it was started"
    else:
        try:
            old.rename(new)
            return
        except OSError as error:
            why = (
                f"the folder cannot be renamed ({error}). Close waldoc, if it is open, and whatever else shows that "
                "folder or a file in it"
            )
    raise SystemExit(
        f"SaysWhere was called waldoc before. Your manuscripts and answers, in {old}, come along, but {why}; then "
        "start SaysWhere once more."
    )


def running(port: int, key: str, name: str = "sayswhere") -> str:
    """A ticket to the window that is open already, from the note of it in the person's folder; "" if nobody answers to
    it."""
    request = urllib.request.Request(
        f"http://127.0.0.1:{port}/api/ticket",
        b"{}",
        {"Content-Type": "application/json", "Cookie": f"{name}-{port}={key}"},
    )
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(request, timeout=2) as answer:
            return str(json.loads(answer.read())["ticket"])
    except (OSError, ValueError, KeyError, TypeError):
        return ""


def load(path: Path, default):
    """What a file of JSON holds; the default if there is none or it cannot be read."""
    try:
        return json.loads(path.read_text(encoding="utf-8"), object_hook=put_together)
    except (OSError, ValueError):
        return default


def save(path: Path, value) -> None:
    """A file of JSON."""
    write(path, json.dumps(in_pieces(value), ensure_ascii=False))


def write(path: Path, text: str) -> None:
    """A file, written whole or not at all."""
    part = path.with_name(f"{path.name}.{threading.get_ident()}.part")
    try:
        with open(os.open(part, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as out:
            out.write(text)
        part.replace(path)
    finally:
        part.unlink(missing_ok=True)  # still there only if the disk was full, or the file in use


def settings() -> dict:
    """The e-mail that signs the requests and the key of OpenAlex, "" where there is none yet."""
    kept = load(folder() / "settings.json", {})
    return {
        "email": kept.get("email", ""),
        "openalex_key": os.environ.get("SAYSWHERE_OPENALEX_KEY") or kept.get("openalex_key", ""),
    }


def shown(key: str) -> str:
    """A key as the window shows it: that there is one, and which, by its last letters. The whole is not shown, since
    windows get photographed."""
    return key and "\u2022" * 8 + (key[-4:] if len(key) > 11 else "")


def library() -> None:
    """The one library that SaysWhere needs, put into the person's folder at the first start, so that nothing else on
    the computer changes."""
    if BUILT:
        return
    own = folder() / "lib" / f"python{sys.version_info[0]}.{sys.version_info[1]}"
    if own.is_dir():
        _look_into(own)
    if _there():
        return
    print(f"SaysWhere needs one library, {NEEDS}: putting it into {own}", file=sys.stderr, flush=True)
    _look_into(own)
    installed = _install(own)
    importlib.invalidate_caches()
    if not installed or not _there():
        raise SystemExit(
            f"{NEEDS} could not be installed. It takes pip and a connection to pypi.org. On Debian and Ubuntu: "
            "sudo apt install python3-pip"
        )


def _look_into(own: Path) -> None:
    if str(own) not in sys.path:
        sys.path.insert(0, str(own))


def _install(own: Path) -> bool:
    wanted, quietly = f"{NEEDS}>={VERSION},<{VERSION + 1}", ("--quiet", "--disable-pip-version-check")
    done = subprocess.run(
        [sys.executable, "-m", "pip", "install", *quietly, "--target", str(own), wanted],
        check=False,
        env={**os.environ, "PIP_ROOT_USER_ACTION": "ignore"},
    )
    return done.returncode == 0


def _there() -> bool:
    try:
        return importlib.metadata.version(NEEDS).split(".")[0] == str(VERSION)
    except importlib.metadata.PackageNotFoundError:
        return False
