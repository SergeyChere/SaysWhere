# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""What the page may ask, and what is done for it: a table for each kind of request."""

from __future__ import annotations

import threading
from collections.abc import Callable
from typing import TYPE_CHECKING, Any, NamedTuple

from .. import __version__, files, home
from ..review import Document, Home, report
from ..sources import PLACES

if TYPE_CHECKING:
    from .server import Server

KINDS = {
    "pdf": "application/pdf",
    "text": "text/plain; charset=utf-8",
    "html": "text/html",
    "epub": "application/epub+zip",
}
# the report, and a page that the person saved: no program runs there, and nothing is loaded
QUIET = "default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
REPORT = ("Content-Security-Policy", QUIET)
SANDBOX = ("Content-Security-Policy", f"sandbox; {QUIET}")
WIDTHS = 200, 1200, 4000  # pixels of a page: the fewest, as many as usual, the most
ANSWERED = 0.3  # seconds until an answer has gone out


class Content(NamedTuple):
    """An answer that is no JSON."""

    body: bytes
    kind: str
    headers: tuple[tuple[str, str], ...] = ()


# what is shown of a manuscript: (it, what stands behind the name in the address, what is asked)


def _view(document: Document, key: str, query: dict) -> dict:
    count = int(query.get("count", PLACES))
    return document.view(int(query["phrase"]), query["source"], count, query.get("said", ""), query.get("turned", ""))


def _phrase(document: Document, key: str, query: dict) -> dict:
    if "phrase" in query:
        return document.phrase(int(query["phrase"]))
    return document.phrase_at(int(query["page"]), float(query["x"]), float(query["y"])) or {}


def _picture(document: Document, key: str, query: dict) -> Content:
    fewest, usual, most = WIDTHS
    width = min(most, max(fewest, int(query.get("width", usual))))
    return Content(files.picture(document.data, int(key), width), "image/png")


def _file(document: Document, key: str, query: dict) -> Content | None:
    given = document.shelf.given.get(key)
    if not given:
        return None
    kind = KINDS.get(given["kind"], "application/octet-stream")
    return Content(document.shelf.given_file(key).read_bytes(), kind, (SANDBOX,) if given["kind"] == "html" else ())


def _report(document: Document, key: str, query: dict) -> Content:
    return Content(report(document).encode("utf-8"), "text/html; charset=utf-8", (REPORT,))


SHOWN: dict[str, Callable[[Document, str, dict], Any]] = {
    "": lambda document, key, query: document.shown(),
    "state": lambda document, key, query: document.state(int(query.get("since", 0))),
    "missing": lambda document, key, query: document.library.missing(),
    "view": _view,
    "phrase": _phrase,
    "pages": _picture,
    "files": _file,
    "report": _report,
}


# what is done with a manuscript: (it, what the person has said)


def _choose(document: Document, said: dict) -> dict:
    words = {name: str(said.get(name) or "") for name in ("source", "entry", "said")}
    return document.choose(_phrase_of(said), words["source"], said.get("cite"), words["entry"], words["said"])


def _phrase_of(said: dict) -> int:
    return int(said.get("phrase") or 0)


def _undo(document: Document, said: dict) -> dict:
    return {"back": document.undo(float(said.get("worked") or 0)), **document.state()}


DONE: dict[str, Callable[[Document, dict], Any]] = {
    "answer": lambda document, said: document.answer(said) and document.state(),
    "undo": _undo,
    "later": lambda document, said: document.later(str(said["check"]), bool(said["on"])) or document.state(),
    "choose": _choose,
    "forget": lambda document, said: document.forget(_phrase_of(said), str(said["source"]), said.get("cite")) or {},
    "again": lambda document, said: document.again(str(said["source"])) or {},
    "agree": lambda document, said: document.agree([str(key) for key in said["sources"]]) or document.state(),
    "measure": lambda document, said: document.measure(),
    "second": lambda document, said: document.second_look(),
    "stop": lambda document, said: document.stop_measure() or {},
}


# what is done with the window: (its server, the manuscripts, what the person has said)


def _settings(server: Server, owner: Home, said: dict) -> dict:
    """A key that comes back as it was shown is the one that is there."""
    key, kept = str(said.get("key") or ""), home.settings()["openalex_key"]
    owner.set(str(said["email"]), kept if key == home.shown(kept) else key)
    return {}


def _here(server: Server, owner: Home, said: dict) -> dict:
    """An open page says so now and then, and once more when it is closed."""
    server.left = bool(said.get("closed"))
    return {}


def _quit(server: Server, owner: Home, said: dict) -> dict:
    threading.Timer(ANSWERED, server.shutdown).start()
    return {}


OF_WINDOW: dict[str, Callable[[Server, Home, dict], dict]] = {
    "settings": _settings,
    "ticket": lambda server, owner, said: {"ticket": server.ticket()},
    "here": _here,
    "quit": _quit,
}


# which of these an address names; None for one that names nothing

OF_DOCUMENTS = ["api", "documents"]


def show(owner: Home, parts: list[str], query: dict) -> Any:
    if parts == ["api", "state"]:
        return _state(owner)
    document = _document(owner, parts)
    what, key = (parts[3:5] + ["", ""])[:2]
    return SHOWN[what](document, key, query) if document and what in SHOWN else None


def do(server: Server, owner: Home, parts: list[str], said: dict) -> Any:
    if len(parts) == 2 and parts[0] == "api" and parts[1] in OF_WINDOW:
        return OF_WINDOW[parts[1]](server, owner, said)
    if len(parts) != 4 or parts[:2] != OF_DOCUMENTS:
        return None
    if parts[3] == "remove":
        return {} if owner.remove(parts[2]) else None
    document = owner.document(parts[2])
    return DONE[parts[3]](document, said) if document and parts[3] in DONE else None


def is_file(parts: list[str]) -> bool:
    """Whether a file is sent to this address: a manuscript, or one of its sources."""
    return parts == OF_DOCUMENTS or len(parts) == 4 and parts[3] == "file"


def take(owner: Home, parts: list[str], query: dict, name: str, data: bytes) -> Any:
    if len(parts) == 2:
        return {"id": owner.add(name, data).id}
    document, cite = owner.document(parts[2]), query.get("cite")
    if not document:
        return None
    return document.give(int(query["phrase"]), query.get("source", ""), int(cite) if cite else None, name, data)


def _document(owner: Home, parts: list[str]) -> Document | None:
    return owner.document(parts[2]) if parts[:2] == OF_DOCUMENTS and len(parts) > 2 else None


def _state(owner: Home) -> dict:
    settings = home.settings()
    return {
        "folder": str(home.folder()),
        "version": __version__,
        "email": settings["email"],
        "key": home.shown(settings["openalex_key"]),
        "documents": owner.listed(),
    }
