# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 SergeyChere
"""What was read of the sources of a manuscript."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from .. import home
from ..net import AGAIN
from ..sources import CUT, TOMORROW, Reader, from_file, is_it
from ..text import Worded

if TYPE_CHECKING:
    from .home import Home


class Shelf:
    """The sources are read by the one reader that all manuscripts share, or stand in files that the person gave
    (`given`). What was read is kept in the folder of the manuscript."""

    def __init__(self, folder: Path, owner: Home):
        self.folder, self.name, self.owner = folder, folder.name, owner
        self.given: dict[str, dict] = {}
        self.before: dict[str, dict] = {}  # what was read while there was an e-mail, as far as it was looked for

    @property
    def reader(self) -> Reader | None:
        """None without an e-mail."""
        return self.owner.reader

    def _name(self, key: str) -> str:
        return f"{self.name}/{key}"

    def _kept_file(self, key: str) -> Path:
        return self.folder / "sources" / f"{key}.json"

    def given_file(self, key: str) -> Path:
        return self.folder / "given" / f"{key}.file"

    def item(self, key: str) -> dict:
        """What is known of a source: the work, and its text, from the file that the person gave if there is one."""
        found = self.reader.known(self._name(key)) if self.reader else self._read_before(key)
        if key not in self.given:
            return found
        about = {name: one for name, one in found.items() if name not in ("sentences", "note", "without")}
        return {**about, "state": "done", **self.given[key]}

    def _kept(self, key: str) -> dict | None:
        """What an earlier day has left of a source, unless its sentences were cut otherwise then."""
        kept = home.load(self._kept_file(key), {})
        return kept if kept.get("cut") == CUT else None

    def _read_before(self, key: str) -> dict:
        if key not in self.before:
            self.before[key] = self._kept(key) or {"state": "none"}
        return self.before[key]

    def want(self, key: str, source: dict | None, place: int) -> None:
        """A source is to be read, unless it was before; None: it is a file, and was read. `place`: its turn."""
        name = self._name(key)
        kept = self._kept(key) if self.reader.known(name)["state"] == "none" else None
        if kept:
            self.reader.take(name, kept)
        elif source:
            self.reader.want(name, source, place)

    def want_first(self, key: str) -> None:
        self.reader.first(self._name(key))

    def forget(self, key: str) -> None:
        """What was read of a source, so that it is read anew."""
        self._kept_file(key).unlink(missing_ok=True)
        self.reader.forget(self._name(key))
        self.reader.wake()

    def keep(self, key: str, item: dict) -> None:
        """A source was read: what was read is kept, unless another try may go better."""
        if item["outcome"] in AGAIN or TOMORROW in (item["outcome"], item.get("without")):
            return
        if item.get("unreached") or item.get("missed"):
            return
        self._kept_file(key).parent.mkdir(exist_ok=True)
        home.save(self._kept_file(key), {**item, "cut": CUT})

    # the files that the person gave

    def load_given(self) -> None:
        """One that an older SaysWhere has cut into sentences otherwise is read anew."""
        for file in (self.folder / "given").glob("*.json"):
            kept = home.load(file, {})
            if kept.get("cut") != CUT:
                kept = {**kept, **from_file(kept["file"], self.given_file(file.stem).read_bytes())}
            self.given[file.stem] = kept

    def rename_given(self, names: dict[str, str]) -> None:
        for file in (self.folder / "given").glob("*"):
            if file.stem in names:
                file.replace(file.with_name(names[file.stem] + file.suffix))

    def give(self, key: str, read: dict, data: bytes) -> None:
        """`read`: what the file holds. That it does not look like the work is told."""
        title = self.item(key).get("title") or ""
        if not is_it(read, title):
            asks = "Its beginning does not show the title of the cited work, \u201c{0}\u201d: is it the right file?"
            read["doubt"] = Worded(asks, title)
        self.given_file(key).parent.mkdir(exist_ok=True)
        self.given_file(key).write_bytes(data)
        home.save(self.folder / "given" / f"{key}.json", read)
        self.given[key] = read

    def take_back(self, key: str) -> bool:
        """The file that the person gave for a source goes; whether there was one."""
        given = self.given.pop(key, None)
        for file in (self.folder / "given").glob(f"{key}.*"):
            file.unlink()
        return bool(given)
