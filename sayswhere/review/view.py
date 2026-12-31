# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""One check, as the page shows it."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING
from urllib.parse import quote

from ..references import identifiers, link_of, offered, title_in, unanswered, unfound
from ..sources import LIKELY, MOST, PLACES, find, jump, page_of, pages_named, places, unread
from ..text import GAP, keys, language
from .opening import opens, opens_file

if TYPE_CHECKING:
    from .document import Document

NOT_YET = ("waiting", "reading")
TELLS_LANGUAGE = 400  # sentences of a source
# of what is known of a source
TOLD = (
    "state",
    "outcome",
    "query",
    "title",
    "notices",
    "part",
    "where",
    "without",
    "pdf",
    "file",
    "doubt",
    "sha256",
)


class CheckView:
    """The phrase, the entry, what was read of the source, and the places closest to the phrase."""

    def __init__(self, document: Document, i: int, key: str):
        self.document, self.i, self.key = document, i, key
        self.paper, self.library = document.paper, document.library
        self.source, self.item = self.library.sources[key], self.library.item(key)
        self.id = f"{self.paper.ids[i]}-{key}"
        self.is_given = key in document.shelf.given

    def show(self, count: int = PLACES, said: str = "", turned: str = "") -> dict:
        """So many places as asked for, or, where the person has typed words, every place that has them. `turned`: the
        phrase in the language of the source. In the half of a measurement where the person searches alone, no more than
        the phrase, the entry and a link."""
        out = {**self._what(), "link": self._link(), "state": self.item["state"]}
        if self.document.measurement.is_alone(self.id):
            return {**out, "alone": True}
        out |= {name: self.item[name] for name in TOLD if name in self.item}
        out |= {**self._told_of_work(), "unread": unread(self.item)}
        if self.item.get("sentences") and not self.paper.mute[self.i]:
            out |= self._places(max(1, min(count, MOST)), said, turned)
        return out

    def _what(self) -> dict:
        work = self.document.choices.works.get(self.key, {})
        return {
            "id": self.id,
            "phrase": self.i,
            "source": self.key,
            **self.paper.wording(self.i),
            "mute": self.paper.mute[self.i],
            "entry": self.source["text"],
            "label": self.source.get("label") or "",
            "work": work.get("text", ""),
            "given": self.is_given,
        }

    def _link(self) -> str:
        """Where the source is read: a file that the person gave, or the work's address."""
        if self.is_given:
            name = quote(self.document.shelf.given[self.key]["file"], safe="")
            return f"/api/documents/{self.document.id}/files/{self.key}/{name}"
        link = self.item.get("link") or link_of(self.source.get("ids") or {}) or self.source.get("address") or ""
        return link if re.match("https?://", link) else ""  # a manuscript may hold any address, a script as well

    def _told_of_work(self) -> dict:
        entry, (wrong, small) = self.library.entry(self.key), self.library.doubts(self.key)
        return {
            "called": self.library.called(self.key),
            "unreached": unanswered(self.item),
            "wrong": wrong,
            "slips": small,
            "unfound": unfound(self.item, entry),
            "words": title_in(entry) if self.item.get("outcome") == "not-found" else "",
            "near": [{**one, "link": link_of(identifiers(one["take"]))} for one in offered(self.item)],
        }

    def _places(self, count: int, said: str, turned: str) -> dict:
        sentences, claim = self.item["sentences"], turned or self.paper.claims[self.i]
        page = next((one["page"] for one in self.document.checks.of(self.i) if one["source"] == self.key), "")
        on = pages_named(self.item.get("numbers") or [], page)
        if said:
            found = shown = find(said, sentences)
        else:
            common = {} if turned else self.document.vocabulary.common(self.i, self.key)
            found = places(claim, sentences, count + 1, on, common)
            shown = found[:count]
        apart, want = self.document.vocabulary.apart(self.i, self.key), keys(said or claim)
        spoken = language(_text_of(sentences[:TELLS_LANGUAGE]))
        is_foreign = spoken and self.paper.language and spoken != self.paper.language
        return {
            "page": page,
            "on": bool(on),
            "size": len(sentences),
            "language": spoken,
            "foreign": self.paper.claims[self.i] if is_foreign else "",  # it shares no words with such a source
            "turned": turned,
            "said": said,
            "likely": LIKELY,
            "more": not said and len(found) > count < MOST,  # whether further ones may be asked for
            "places": [self._place(one, want) for one in shown],
            "apart": apart,
            **({"hinted": self.document.answers.hinted()} if apart else {}),
        }

    def _place(self, place: dict, want: set[str]) -> dict:
        """A place with its neighbours, the number printed on its page, and the address that opens the source there."""
        n, sentences = place["n"], self.item["sentences"]
        words, (page, number) = jump(sentences, n, want), page_of(self.item, place)
        if self.is_given:
            address = opens_file(self._link(), self.item["kind"], page, words)
        else:
            address = opens(self.item, page, words)
        return {
            **place,
            "page": page,
            "around": [_text_of(sentences[max(0, n - 2) : n]), _text_of(sentences[n + 1 : n + 3])],
            "opens": address,
            "number": number,
        }


def _text_of(sentences: list[dict]) -> str:
    return " ".join(one["text"].replace(GAP, "") for one in sentences)
