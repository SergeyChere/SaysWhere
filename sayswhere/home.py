# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The person's own folder, ~/.sayswhere or what SAYSWHERE_HOME names, apart from the program: the settings (an e-mail and a
key), the manuscripts, the answers, and the one library that the program needs."""

from __future__ import annotations

import importlib
import importlib.metadata
import json
import os
import subprocess
import sys
import threading
from pathlib import Path

BUILT = bool(getattr(sys, "frozen", False))  # one program with Python inside (packaging/): it has its library
NEEDS = "pypdfium2"
VERSION = 5  # its major version


def folder() -> Path:
    path = Path(os.environ.get("SAYSWHERE_HOME") or Path.home() / ".sayswhere")
    if not path.is_dir():
        path.mkdir(parents=True, mode=0o700)  # nobody else on this computer needs to look into it
    return path


def load(path: Path, default):
    """What a file of JSON holds; the default if there is none or it cannot be read."""
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def save(path: Path, value) -> None:
    """A file of JSON, written whole or not at all."""
    part = path.with_name(f"{path.name}.{threading.get_ident()}.part")
    try:
        with open(os.open(part, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as out:
            json.dump(value, out, ensure_ascii=False)
        part.replace(path)
    finally:
        part.unlink(missing_ok=True)  # still there only if the disk was full, or the file in use


def settings() -> dict:
    """The e-mail that signs the requests and the key of OpenAlex, "" where there is none yet."""
    kept = load(folder() / "settings.json", {})
    return {"email": kept.get("email", ""), "openalex_key": os.environ.get("SAYSWHERE_OPENALEX_KEY") or kept.get("openalex_key", "")}


def shown(key: str) -> str:
    """A key as the window shows it: that there is one, and which, by its last letters. The whole is not shown, since windows get
    photographed."""
    return key and "\u2022" * 8 + (key[-4:] if len(key) > 11 else "")


def library() -> None:
    """The one library that SaysWhere needs, put into the person's folder at the first start, so that nothing else on the
    computer changes."""
    if BUILT:
        return
    own = folder() / "lib" / f"python{sys.version_info[0]}.{sys.version_info[1]}"
    if own.is_dir() and str(own) not in sys.path:
        sys.path.insert(0, str(own))
    if _there():
        return
    print(f"SaysWhere needs one library, {NEEDS}: putting it into {own}", file=sys.stderr, flush=True)
    if str(own) not in sys.path:
        sys.path.insert(0, str(own))
    done = subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "--disable-pip-version-check", "--target", str(own),
                           f"{NEEDS}>={VERSION},<{VERSION + 1}"], check=False, env={**os.environ, "PIP_ROOT_USER_ACTION": "ignore"})
    importlib.invalidate_caches()
    if done.returncode or not _there():
        raise SystemExit(f"{NEEDS} could not be installed. It takes pip and a connection to pypi.org. On Debian and Ubuntu: "
                         "sudo apt install python3-pip")


def _there() -> bool:
    try:
        return importlib.metadata.version(NEEDS).split(".")[0] == str(VERSION)
    except importlib.metadata.PackageNotFoundError:
        return False
