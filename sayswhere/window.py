# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The window: a server for this computer alone, and one page (window.html) that a browser on it opens.

A manuscript under review is nobody else's business. The server listens at 127.0.0.1 only; it answers a request only if the
browser says that this page made it, so that no web site open beside it can ask for anything, not even for a picture of a
page; and it lets nothing be kept in the browser's cache.

Other people may have accounts on the same computer, and 127.0.0.1 is theirs as well. So the window opens with a key, made
anew at every start: a cookie keeps it, and without it there is no answer. The person's own browsers get it at the door, since
the system says whose they are (callers.py). Where it does not, the address that opens the window brings the key; the one for
the browser holds a ticket instead, good for one opening, since the list of a computer's programs shows it to everybody while
the browser starts. Linux also says whose the others are, and none of them is answered.

The window has a button that stops SaysWhere. The built program (packaging/), which has no terminal, stops by itself as well, soon
after its page was closed (Server.rest)."""

from __future__ import annotations

import json
import os
import secrets
import socket
import socketserver
import sys
import threading
import time
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

from . import __version__, documents, home
from .callers import own, whose
from .reader import PLACES
from .report import report
from .review import Home

PAGE, LOGO = Path(__file__).with_name("window.html"), Path(__file__).with_name("logo.png")
PORT = 8425
MOST = 200_000_000  # bytes of a file
KINDS = {"pdf": "application/pdf", "text": "text/plain; charset=utf-8", "html": "text/html"}
# a page that the person saved runs no program here, and loads nothing
SANDBOX = ("Content-Security-Policy", "sandbox; default-src 'none'; style-src 'unsafe-inline'")
HEADERS = (
    ("Cache-Control", "no-store"),
    ("X-Content-Type-Options", "nosniff"),
    ("Referrer-Policy", "no-referrer"),
    ("Cross-Origin-Resource-Policy", "same-origin"),
)
POLICY = (
    "Content-Security-Policy",
    "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src 'self'; connect-src 'self'; "
    "base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
)


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = os.name != "nt"  # on Windows it would let two windows share a port
    # requests that wait while it is busy: Windows refuses what finds no room, and the page would take SaysWhere for
    # stopped
    request_queue_size = 128

    def __init__(self, address: tuple, handler: type):
        super().__init__(address, handler)
        self.key, self.tickets = secrets.token_urlsafe(32), set()
        self.start = secrets.token_urlsafe(6)  # by which a page is known that an earlier start has served
        # how many requests were let in, and whether the last one said that the page was closed
        self.asked, self.left = 0, False
        self.cookie = f"sayswhere-{self.server_address[1]}"  # a browser sends the cookies of 127.0.0.1 to all its ports

    def server_bind(self) -> None:
        """As the parent does it, but without the name of this computer, for which it would ask the network: a Mac may
        wait half a minute for the answer, and the window with it."""
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]

    def ticket(self) -> str:
        one = secrets.token_urlsafe(24)
        self.tickets.add(one)
        return one

    def opens(self, key: str) -> bool:
        """Whether a key opens the window: its own one always, a ticket once."""
        try:
            self.tickets.remove(key)
            return True
        except KeyError:
            return secrets.compare_digest(key.encode(), self.key.encode())

    def handle_error(self, request, client_address) -> None:
        """Tells a fault on the console, as the parent does; but it is none that a page was closed before its answer
        came."""
        if not isinstance(sys.exception(), ConnectionError):
            super().handle_error(request, client_address)

    def rest(self, step: float = 5.0, closed: float = 130.0, quiet: float = 600.0) -> None:
        """Stops when nobody needs it: two minutes after its page was closed, or when no page has asked for anything for
        ten. An open page asks every minute at least, also behind others. The time that the computer sleeps does not
        count."""
        still = 0.0
        while still < (closed if self.left else quiet):
            before = self.asked
            time.sleep(step)
            still = still + step if self.asked == before else 0.0
        self.shutdown()


class Handler(BaseHTTPRequestHandler):
    owner: Home
    server: Server
    server_version, sys_version = "SaysWhere", ""

    def log_message(self, *args) -> None:
        pass

    def _send(self, status: int, body: bytes, kind: str, *more: tuple) -> None:
        self.send_response(status)
        for name, value in (
            ("Content-Type", kind),
            ("Content-Length", str(len(body))),
            *HEADERS,
            *([POLICY] if kind.startswith("text/html") else []),
            *more,
        ):
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def _json(self, value, status: int = 200) -> None:
        self._send(status, json.dumps(value, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

    def _from_this_page(self, at_the_door: bool = False) -> bool:
        """A request that this page made: its address is this computer's own, so that no web site's name was pointed
        here (DNS rebinding), and the browser names no other site as the one that asks. The page itself, which holds
        nothing, may be opened from anywhere (`at_the_door`)."""
        host = (self.headers.get("Host") or "").strip().lower()
        origin, site = self.headers.get("Origin"), self.headers.get("Sec-Fetch-Site")
        return (
            host.rsplit(":", 1)[0] in ("127.0.0.1", "localhost")
            and origin in (None, f"http://{host}")
            and (at_the_door or site in (None, "same-origin", "none"))
        )

    def _has_the_key(self) -> bool:
        given = dict(part.strip().partition("=")[::2] for part in (self.headers.get("Cookie") or "").split(";"))
        return secrets.compare_digest(
            given.get(self.server.cookie, "").encode("utf-8", "replace"), self.server.key.encode()
        )

    def _refused(self) -> tuple | None:
        """Why a request is not answered, and the status that says so; None for one of this page that brings the key."""
        if not self._from_this_page():
            return "only the window itself may ask this; open it as http://127.0.0.1:PORT", HTTPStatus.FORBIDDEN
        if self._of_another() or not self._has_the_key():
            return "this window is locked: start SaysWhere once more, without stopping it", HTTPStatus.UNAUTHORIZED
        # a newer SaysWhere may read a manuscript otherwise, and number its phrases so
        if self.headers.get("X-Start") not in (None, self.server.start):
            return "SaysWhere was started anew: load this page once more", HTTPStatus.CONFLICT
        self.server.asked, self.server.left = self.server.asked + 1, False
        return None

    def _of_another(self) -> bool:
        """Whether the system says that another person's program is asking. An administrator's is not turned away: it
        can read the folder as well, and on Windows' Linux it is the way from the browser to here."""
        person = whose(self.client_address[1], self.server.server_address[1])
        return person not in (None, 0, os.getuid() if hasattr(os, "getuid") else None) and os.getuid() != 0

    def _body(self, kind: str) -> bytes | None:
        """What a request of the page brings, of the kind expected; None, with the refusal sent, for any other."""
        length, given = (
            self.headers.get("Content-Length") or "",
            (self.headers.get("Content-Type") or "").split(";")[0].strip().lower(),
        )
        no = self._refused() or (
            (f"send {kind}", HTTPStatus.UNSUPPORTED_MEDIA_TYPE)
            if given != kind
            else (f"a file of 1 to {MOST:,} bytes, please", HTTPStatus.REQUEST_ENTITY_TOO_LARGE)
            if not length.isdecimal() or not 0 < int(length) <= MOST
            else None
        )
        if not no:
            return self.rfile.read(int(length))
        self._json({"error": no[0]}, no[1])
        self._leave()
        return None

    def _leave(self, still: float = 5.0, whole: float = 60.0) -> None:
        """Closes the connection of a request that brings what is not wanted, a file for a locked window, say. The rest
        of it is let in first and thrown away: a connection that is closed on a sender is reset, and the answer may be
        lost with it, so that the page would say that SaysWhere does not run."""
        self.close_connection, until = True, time.monotonic() + whole
        try:
            self.connection.shutdown(socket.SHUT_WR)
            self.connection.settimeout(still)
            while time.monotonic() < until and self.rfile.read1(1 << 20):
                pass
        except OSError:
            pass  # the sender has gone, or has nothing more to say

    def _answered(self, answer) -> None:
        """What a request asks for, sent; one that makes no sense is told so, and why."""
        try:
            found = answer()
        except (ValueError, KeyError, IndexError, TypeError) as error:
            return self._json(
                {"error": str(error) if isinstance(error, ValueError) else "no such thing"}, HTTPStatus.BAD_REQUEST
            )
        except Exception as error:  # a fault of the program: the page says so, and the window goes on
            return self._json({"error": f"{type(error).__name__}: {error}"}, HTTPStatus.INTERNAL_SERVER_ERROR)
        if isinstance(found, tuple):
            self._send(200, *found)
        elif found is None:
            self._json({"error": "not found"}, HTTPStatus.NOT_FOUND)
        else:
            self._json(found)

    def do_GET(self) -> None:  # noqa: N802 (the name is set by http.server)
        parts, query = (
            [unquote(p) for p in urlsplit(self.path).path.split("/") if p],
            {k: v[0] for k, v in parse_qs(urlsplit(self.path).query).items()},
        )
        if not parts and self._from_this_page(at_the_door=True):
            let_in = (not self._of_another() and self.server.opens(query.get("key", ""))) or (
                not self._has_the_key() and own(self.client_address[1], self.server.server_address[1])
            )
            # no page can read it
            key = (
                [
                    (
                        "Set-Cookie",
                        f"{self.server.cookie}={self.server.key}; Path=/; Max-Age=2592000; HttpOnly; SameSite=Strict",
                    )
                ]
                if let_in
                else []
            )
            if let_in and "key" in query:  # out of the address
                self._send(HTTPStatus.SEE_OTHER, b"", "text/plain", ("Location", "/"), *key)
            else:
                self._send(
                    200,
                    PAGE.read_bytes().replace(b"{START}", self.server.start.encode()),
                    "text/html; charset=utf-8",
                    *key,
                )
        elif parts == ["favicon.ico"]:
            self._send(200, b"", "image/x-icon")
        # a picture that came to another site would tell it who uses SaysWhere
        elif parts == ["logo.png"] and self._from_this_page():
            self._send(200, LOGO.read_bytes(), "image/png")
        elif no := self._refused():
            self._json({"error": no[0]}, no[1])
        elif parts == ["api", "state"]:
            settings = home.settings()
            self._json(
                {
                    "folder": str(home.folder()),
                    "version": __version__,
                    "email": settings["email"],
                    "key": home.shown(settings["openalex_key"]),
                    "documents": self.owner.listed(),
                }
            )
        else:
            self._answered(lambda: self._found(parts, query))

    def _found(self, parts: list[str], query: dict):
        document = self.owner.document(parts[2]) if parts[:2] == ["api", "documents"] and len(parts) > 2 else None
        if not document:
            return None
        what, key = (parts[3:5] + ["", ""])[:2]
        does = {
            "": document.shown,
            "state": lambda: document.state(int(query.get("since", 0))),
            "view": lambda: document.view(
                int(query["phrase"]), query["source"], int(query.get("count", PLACES)), query.get("said", "")
            ),
            "phrase": lambda: (
                document.phrase(int(query["phrase"]))
                if "phrase" in query
                else document.phrase_at(int(query["page"]), float(query["x"]), float(query["y"])) or {}
            ),
            "pages": lambda: (
                documents.picture(document.data, int(key), min(4000, max(200, int(query.get("width", 1200))))),
                "image/png",
            ),
            "files": lambda: (
                (
                    (document.folder / "given" / f"{key}.file").read_bytes(),
                    KINDS.get(document.given[key]["kind"], "application/octet-stream"),
                    *([SANDBOX] if document.given[key]["kind"] == "html" else []),
                )
                if key in document.given
                else None
            ),
            "report": lambda: (report(document).encode("utf-8"), "text/html; charset=utf-8"),
        }.get(what)
        return does() if does else None

    def do_POST(self) -> None:  # noqa: N802
        parts, query = (
            [unquote(p) for p in urlsplit(self.path).path.split("/") if p],
            {k: v[0] for k, v in parse_qs(urlsplit(self.path).query).items()},
        )
        file = parts == ["api", "documents"] or (len(parts) == 4 and parts[3] == "file")
        body = self._body("application/octet-stream" if file else "application/json")
        if body is None:
            return
        if file:
            name = unquote(self.headers.get("X-Name") or "a file")
            self._answered(lambda: self._given(parts, query, name, body))
        else:
            self._answered(lambda: self._told(parts, json.loads(body)))

    def _given(self, parts: list[str], query: dict, name: str, data: bytes):
        if len(parts) == 2:
            return {"id": self.owner.add(name, data).id}
        cite, document = query.get("cite") or None, self.owner.document(parts[2])
        return document and document.give(
            int(query["phrase"]), query.get("source", ""), int(cite) if cite else None, name, data
        )

    def _told(self, parts: list[str], said: dict):
        if parts == ["api", "settings"]:
            key, kept = str(said.get("key") or ""), home.settings()["openalex_key"]
            self.owner.set(str(said["email"]), kept if key == home.shown(kept) else key)
            return {}
        if parts == ["api", "ticket"]:
            return {"ticket": self.server.ticket()}
        if parts == ["api", "here"]:  # an open page says so now and then, and once more when it is closed
            self.server.left = bool(said.get("closed"))
            return {}
        if parts == ["api", "quit"]:
            threading.Timer(0.3, self.server.shutdown).start()  # after the answer
            return {}
        document = self.owner.document(parts[2]) if len(parts) == 4 and parts[:2] == ["api", "documents"] else None
        if not document:
            return None
        phrase, cite = int(said.get("phrase") or 0), said.get("cite")
        does = {
            "answer": lambda: document.answer(said) and document.state(),
            "undo": lambda: {"back": document.undo(float(said.get("worked") or 0)), **document.state()},
            "later": lambda: document.later(str(said["check"]), bool(said["on"])) or document.state(),
            "choose": lambda: document.choose(
                phrase, str(said.get("source") or ""), cite, str(said.get("entry") or ""), str(said.get("said") or "")
            ),
            "forget": lambda: document.forget(phrase, str(said["source"]), cite) or {},
            "again": lambda: document.again(str(said["source"])) or {},
            "agree": lambda: document.agree([str(key) for key in said["sources"]]) or document.state(),
            "measure": document.measure,
            "second": document.second_look,
            "stop": lambda: document.stop_measure() or {},
            "remove": lambda: self.owner.remove(document.id) or {},
        }.get(parts[3])
        return does() if does else None


def make_server(owner: Home, port: int = 0) -> Server:
    return Server(("127.0.0.1", port), type("Bound", (Handler,), {"owner": owner}))


def main(port: int, browser: bool) -> int:
    server, note = None, home.folder() / "window.json"  # where the window is and its key, for the next start
    was = home.load(note, {})
    one = was.get("port", 0)
    ticket, key = home.running(one, was.get("key", "")) if one and port in (0, one) else "", was.get("key", "")
    if not ticket:
        for one in [port] if port else range(PORT, PORT + 20):
            try:
                server = make_server(Home(), one)
                break
            except OSError:
                continue
        else:
            raise SystemExit(f"port {port or PORT} is taken: name another with --port")
        ticket, key = server.ticket(), server.key
        home.save(note, {"port": one, "key": key})
    address = f"http://127.0.0.1:{one}/?key="
    print(
        f"SaysWhere is at {address}{key}"
        + (" (Quit in the window stops it, or Ctrl+C here)" if server else " (open already)"),
        flush=True,
    )
    if browser and (
        os.name == "nt" or sys.platform == "darwin" or os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")
    ):
        threading.Timer(0.3, webbrowser.open, [address + ticket]).start()
    if server and home.BUILT:
        threading.Thread(target=server.rest, daemon=True).start()
    if server:
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print()
        note.unlink(missing_ok=True)
    return 0
