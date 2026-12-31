# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""A manuscript under review."""

from __future__ import annotations

import random
import re
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING

from .. import files, home
from ..references import identifiers
from ..sources import PLACES, from_file
from ..text import GAP
from . import page
from .answers import ANSWERS, NOWHERE, fingerprint, now
from .checks import Checks
from .choices import Choices
from .library import Library
from .measurement import Measurement
from .moving import moved
from .paper import Paper
from .shelf import Shelf
from .view import NOT_YET, CheckView
from .vocabulary import Vocabulary

if TYPE_CHECKING:
    from .home import Home

CONSENT = ("address", "unasked")  # what waits for the person's word: an address to open, words of the text to look up
SEARCHES, LONGEST_SEARCH = 20, 200  # that are written down with an answer, and their characters


class Document:
    """What it says (`paper`), what the person has said of it (`choices`), what is to be checked (`checks`), its sources
    (`library`) and what was read of them (`shelf`). The person's questions and answers come in here."""

    def __init__(self, folder: Path, owner: Home, reading: files.Reading | None = None):
        self.folder, self.id, self.owner, self.answers = folder, folder.name, owner, owner.answers
        self.meta = home.load(folder / "meta.json", {})
        self.data = (folder / "original").read_bytes()
        self.paper = Paper(reading or files.read(self.meta["name"], self.data))
        self.choices, self.shelf = Choices(folder), Shelf(folder, owner)
        self.checks = Checks(self.paper, self.choices)
        self.library = Library(self.paper, self.choices, self.shelf)
        self.vocabulary = Vocabulary(self.paper, self.checks, self.library)
        self.measurement = Measurement(self.id, self.choices, self.answers, lambda line: "-".join(self._pair_of(line)))
        self.lock = threading.RLock()
        self.version = self.layout = 1  # of what the page shows, and of which phrase cites what
        lines = self.answers.of(self.id).values()
        # the phrases and entries that a newer SaysWhere reads otherwise: the name of each -> the one that it has now
        self.moved = moved(self.paper, self.choices, self.library.texts(), lines)
        if self.moved:
            self.choices.rename(lambda key: self.moved.get(key, key))
            self.shelf.rename_given(self.moved)
        self.choices.keep_only(self.checks.ids())
        self.shelf.load_given()

    # ---- what the page shows --------------------------------------------------------------------------------------

    def shown(self) -> dict:
        return page.shown(self)

    def state(self, since: int = 0) -> dict:
        """What changes while the person works, for the page to ask again and again; only "v" if nothing did."""
        with self.lock:
            version = self.version
        return {"v": version} if since == version else {"v": version, **page.state(self)}

    def view(self, i: int, key: str, count: int = PLACES, said: str = "") -> dict:
        if self.library.item(key)["state"] in NOT_YET:
            self.shelf.want_first(key)
        return CheckView(self, i, key).show(count, said)

    def phrase(self, i: int) -> dict:
        at = self.paper.reading.rectangles(*self.paper.phrases[i]["at"])
        return {"phrase": i, **self.paper.wording(i), "checks": self.checks.of(i), "at": at}

    def phrase_at(self, page: int, x: float, y: float) -> dict | None:
        """The phrase under a point of a page, whether it cites or not, and where it stands."""
        n = self.paper.phrase_at(page, x, y)
        return None if n is None else self.phrase(n)

    def _pair_of(self, line: dict) -> tuple[str, str]:
        """The phrase and the source of an answer, under the names that the two have now."""
        phrase, source = (self.moved.get(line[name], line[name]) for name in ("phrase_id", "source_id"))
        return phrase, source

    def answers_that_stand(self) -> dict[tuple[str, str], dict]:
        """(phrase, source) -> the last answer."""
        return {self._pair_of(line): line for line in self.answers.of(self.id).values()}

    def homeless(self) -> list[dict]:
        """The answers to a phrase or on an entry that the manuscript, as it is read now, does not have."""
        here = {(self.paper.ids[i], one["source"]) for i, one in self.checks.all()}
        return [
            line
            for pair, line in self.answers_that_stand().items()
            if pair not in here
            and (line["phrase_id"] not in self.paper.ids or line["source_id"] not in self.library.sources)
        ]

    # ---- reading ----------------------------------------------------------------------------------------------------

    def ask(self) -> None:
        """All the sources, wanted in the order in which the manuscript cites them, then the rest of its list."""
        if not self.shelf.reader:
            return
        cited = (key for _, one in self.checks.all() for key in ([one["source"]] if one["source"] else one["choose"]))
        for place, key in enumerate(dict.fromkeys([*cited, *self.paper.entries])):
            self.shelf.want(key, self.library.to_read(key), place)

    def kept(self, key: str, item: dict) -> None:
        """A source was read."""
        try:
            self.shelf.keep(key, item)
        finally:
            self.changed()

    def again(self, key: str) -> None:
        """A source is looked up and read once more, before the others; an address of the manuscript, or a source that
        its text describes, with the person's consent."""
        if not self.shelf.reader:
            return
        if self.library.item(key).get("outcome") in CONSENT:
            self.choices.agreed.append(key)
            self._save()
        self.shelf.forget(key)
        self.ask()
        self.shelf.want_first(key)
        self.changed()

    def agree(self, keys: list[str]) -> None:
        """The person has seen the words of these sources, which stand in no list, and lets them go to Crossref."""
        for key in keys:
            if key in self.library.sources and self.library.item(key).get("outcome") == "unasked":
                self.again(key)

    # ---- what is kept -----------------------------------------------------------------------------------------------

    def changed(self, layout: bool = False) -> None:
        with self.lock:
            self.version += 1
            self.layout += layout

    def _save(self, layout: bool = False) -> None:
        texts = {**dict(zip(self.paper.ids, self.paper.claims)), **self.library.texts()}
        self.choices.save(texts, {*self.shelf.given})
        self.changed(layout)

    # ---- what the person answers ------------------------------------------------------------------------------------

    def answer(self, said: dict) -> dict:
        """An answer to a check, written down with what it rested on: the place, the fingerprint of the source's text,
        when the check was shown and when it was answered."""
        i, key, answer = int(said["phrase"]), said["source"], said["answer"]
        if answer not in ANSWERS or key not in self.library.sources or not 0 <= i < len(self.paper.phrases):
            raise ValueError("no such check, or no such answer")
        item, place, check = self.library.item(key), said.get("place"), f"{self.paper.ids[i]}-{key}"
        if place is not None and said.get("sha256", "") != item.get("sha256", ""):
            raise ValueError("the source was read anew meanwhile: look at its places once more")
        quoted = item["sentences"][int(place)] if place is not None and answer != NOWHERE else {}
        spent, paused = (max(0.0, float(said.get(name) or 0)) for name in ("spent", "paused"))
        line = {
            "id": fingerprint(check, now(), random.random()),
            "document": self.id,
            "name": self.meta["name"],
            **self._what_was_asked(i, key, item),
            "answer": answer,
            **_what_it_rests_on(item, quoted),
            **_how_it_was_looked_for(said, spent),
            **self.measurement.told_of(check, spent - paused),
        }
        self.answers.add(line)
        with self.lock:
            if check in self.choices.later:
                self.choices.put_off(check, False)
                self._save()
        self.changed()
        return line

    def _what_was_asked(self, i: int, key: str, item: dict) -> dict:
        source = self.library.sources[key]
        ids = item.get("ids") or source.get("ids") or {}
        return {
            "phrase": self.paper.claims[i],
            "phrase_id": self.paper.ids[i],
            "text": self.paper.wording(i)["text"],
            "source": source["text"],
            "source_id": key,
            "doi": ids.get("doi", ""),
        }

    def undo(self, worked: float = 0.0) -> dict | None:
        """The last answer, taken back: its check."""
        line = self.answers.undo(self.id, worked)
        self.changed()
        phrase, source = self._pair_of(line) if line else ("", "")
        return {"phrase": self.paper.ids.index(phrase), "source": source} if phrase in self.paper.ids else None

    def later(self, check: str, on: bool) -> None:
        with self.lock:
            self.choices.put_off(check, on)
            self._save()

    # ---- what the person says of a citation or a source ---------------------------------------------------------------

    def choose(self, i: int, key: str = "", cite: int | None = None, entry: str = "", said: str = "") -> dict:
        """What the person says of a check: that the citation, or a phrase without one, means an entry of the list
        (picked, or named by its number, its label, or its author and year); or, by a DOI, a number, an address or a
        title, what the entry is, or the source itself where there is no entry. "choose" holds several entries that fit.
        """
        said = " ".join(said.split())
        fit = [entry] if entry else self.paper.named(said) if said else []
        if len(fit) > 1:
            return {"choose": fit}
        if not fit and not said:
            raise ValueError("a number or a name from the list, a DOI, an address or a title, please")
        if not fit and key:
            self._set_work(key, _described(said))
            return {"source": key}
        meant = fit[0] if fit else self._add(_described(said))
        if meant not in self.library.sources:
            raise ValueError("no such entry")
        with self.lock:
            if cite is not None:
                self.choices.cites[self.paper.written(self.paper.cites[cite])] = meant
            else:
                self.choices.phrases.setdefault(self.paper.ids[i], []).append(meant)
            self._save(layout=True)
        self.ask()
        return {"source": meant}

    def _add(self, source: dict, data: bytes = b"") -> str:
        with self.lock:
            return self.library.add(source, data)

    def _set_work(self, key: str, source: dict | None) -> None:
        """What an entry is, as the person says: it is looked up and read anew."""
        with self.lock:
            self.choices.set_work(key, source)
            self._save()
        self.again(key)

    def forget(self, i: int, key: str, cite: int | None = None) -> None:
        """What the person said of a check, taken back: what the entry is, else what the citation or the phrase cites."""
        with self.lock:
            if self.shelf.take_back(key) and not self.library.sources[key].get("file"):
                pass  # the entry is as it was before the file
            elif key in self.choices.works:
                self._set_work(key, None)
            elif cite is not None:
                self.choices.cites.pop(self.paper.written(self.paper.cites[cite]), None)
            else:
                phrase = self.paper.ids[i]
                self.choices.phrases[phrase] = [one for one in self.choices.phrases.get(phrase, []) if one != key]
            self._save(layout=True)

    def give(self, i: int, key: str, cite: int | None, name: str, data: bytes) -> dict:
        """A source as a file that the person has: it stays in the manuscript's folder, and its places are shown."""
        read = from_file(name, data)
        if not key:
            own = self._add({"text": name, "ids": {}, "listed": False, "file": True}, data)
            key = self.choose(i, "", cite, entry=own)["source"]
        with self.lock:
            self.shelf.give(key, read, data)
            self._save()
        return {"source": key}

    # ---- the measurement --------------------------------------------------------------------------------------------

    def measure(self) -> dict:
        """A measurement begins."""
        answered, able = {"-".join(pair) for pair in self.answers_that_stand()}, {}
        for i, one in self.checks.all():
            if one["source"] and not self.paper.mute[i] and one["id"] not in answered:
                if self.library.item(one["source"]).get("outcome") == "read":
                    able[one["id"]] = True
        return self._measured(lambda: self.measurement.begin([*able]))

    def second_look(self) -> dict:
        return self._measured(self.measurement.look_again)

    def stop_measure(self) -> None:
        self._measured(self.measurement.stop)

    def _measured(self, step) -> dict | None:
        with self.lock:
            step()
            self._save()
        return self.measurement.result()


def _described(said: str) -> dict:
    """A source by what the person has typed: a number, an address or a title."""
    source = {"text": said, "ids": identifiers(said), "listed": False, "agreed": True}
    if re.match(r"https?://\S+$", said):
        return {**source, "address": said}
    return source if source["ids"] else {**source, "titled": True}


def _what_it_rests_on(item: dict, quoted: dict) -> dict:
    return {
        "quote": quoted.get("text", "").replace(GAP, ""),
        "page": quoted["page"] + 1 if "page" in quoted else None,
        "read": item.get("part", ""),
        "sha256": item.get("sha256", ""),
        "relays": bool(quoted.get("relays")),
        "of": len(item.get("sentences") or ()),
    }


def _how_it_was_looked_for(said: dict, spent: float) -> dict:
    """`seen`: how many places were shown; `apart`: whether the hint was; `searched`: the words that were typed."""
    shown = datetime.fromtimestamp(time.time() - spent).astimezone().isoformat(timespec="milliseconds")
    return {
        "apart": bool(said.get("apart")),
        "seen": int(said.get("seen") or 0),
        "searched": [str(words)[:LONGEST_SEARCH] for words in said.get("searched") or ()][:SEARCHES],
        "shown": shown,
        "answered": now(),
        "worked": round(max(0.0, float(said.get("worked") or 0)), 1),
    }
