# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The person's manuscripts."""

from __future__ import annotations

import hashlib
import re
import shutil
import threading
from pathlib import Path

from .. import files, home
from ..catalogues import Works
from ..net import Web
from ..sources import Reader
from .answers import Answers, now
from .document import Document


class Home:
    """The person's folder: the settings, the manuscripts, the answers, and the one reader of sources. Without an e-mail
    there is no reader, so that nobody can be asked for anything."""

    def __init__(self, works: Works | None = None, web: Web | None = None):
        self.folder = home.folder() / "documents"
        self.folder.mkdir(exist_ok=True)
        self.answers = Answers(home.folder() / "answers.jsonl")
        self.open: dict[str, Document] = {}
        self.lock = threading.RLock()
        self.works, self.web = works, web
        self.reader: Reader | None
        self._begin()

    def _begin(self) -> None:
        settings, self.reader = home.settings(), None
        if settings["email"]:
            self.reader = Reader(settings["email"], settings["openalex_key"], self.works, self.web, self._kept)

    def _kept(self, name: str, item: dict) -> None:
        document, _, key = name.partition("/")
        if document in self.open:
            self.open[document].kept(key, item)

    def set(self, email: str, key: str) -> None:
        """The e-mail that signs the requests, "" to ask nobody for anything, and the key of OpenAlex, "" to do
        without."""
        email, key = email.strip(), key.strip()
        if not re.fullmatch(r"([!-?A-~]+@[!-?A-~]+\.[!-?A-~]+)?", email) or not re.fullmatch(r"[\w.-]*", key, re.A):
            raise ValueError("an e-mail address, please, and the key as OpenAlex shows it, or nothing")
        home.save(home.folder() / "settings.json", {"email": email, "openalex_key": key})
        if self.reader:
            self.reader.stop()
        self._begin()
        for document in list(self.open.values()):
            document.ask()
            document.changed()

    def listed(self) -> list[dict]:
        out = [
            {"id": folder.name, **home.load(folder / "meta.json", {})}
            for folder in self.folder.iterdir()
            if (folder / "meta.json").is_file()
        ]
        return sorted(
            ({**one, "answers": len(self.answers.of(one["id"]))} for one in out),
            key=lambda one: one.get("added", ""),
            reverse=True,
        )

    def add(self, name: str, data: bytes) -> Document:
        """A manuscript, from its file; the same file again is the same manuscript."""
        key = hashlib.sha256(data).hexdigest()[:16]
        folder, reading = self.folder / key, None
        if not (folder / "meta.json").is_file():
            reading = files.read(name, data)  # one that cannot be read is refused before anything is kept
            folder.mkdir(exist_ok=True)
            (folder / "original").write_bytes(data)
            home.save(folder / "meta.json", {"name": name, "added": now()})
        return self.document(key, reading)

    def document(self, key: str, reading: files.Reading | None = None) -> Document | None:
        with self.lock:
            if key not in self.open and self._has(key):
                self.open[key] = Document(self.folder / key, self, reading)
                self.open[key].ask()  # what is read from now on finds the manuscript open
            return self.open.get(key)

    def _has(self, key: str) -> bool:
        return bool(re.fullmatch(r"[0-9a-f]{16}", key)) and (self.folder / key / "meta.json").is_file()

    def remove(self, key: str) -> bool:
        """A manuscript, what was read for it, and the answers in it; gives whether it was there. It is not opened for
        that: its sources would be asked for, and one that can be read no more would stay."""
        with self.lock:
            if not self._has(key):
                return False
            document = self.open.pop(key, None)
            for one in document.library.sources if document and self.reader else ():
                self.reader.forget(f"{key}/{one}")
            self.answers.forget(key)
            _delete(self.folder / key)
            return True


def _delete(folder: Path) -> None:
    """Its note goes last: if something hinders, a file that is in use, say, the manuscript is still listed, and can be
    removed once more."""
    for path in folder.iterdir():
        if path.is_dir():
            shutil.rmtree(path)
        elif path.name != "meta.json":
            path.unlink()
    shutil.rmtree(folder)
