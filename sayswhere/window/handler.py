# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 SergeyChere
"""One request to the window, and its answer."""

from __future__ import annotations

import json
import socket
import time
from collections.abc import Callable
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from typing import TYPE_CHECKING, Any
from urllib.parse import parse_qs, unquote, urlsplit

from ..review import Home
from ..text import Worded, in_pieces
from . import routes
from .guard import Guard, Refusal

if TYPE_CHECKING:
    from .server import Server

PAGE = Path(__file__).with_name("page")
KINDS = {
    ".json": "application/json; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".png": "image/png",
}
PARTS = {path.relative_to(PAGE).as_posix(): path for path in PAGE.rglob("*") if path.suffix in KINDS}
MOST = 200_000_000  # bytes of a file
A_MONTH = 2592000  # seconds that the browser keeps the key
HEADERS = (
    ("Cache-Control", "no-store"),
    ("X-Content-Type-Options", "nosniff"),
    ("Referrer-Policy", "no-referrer"),
    ("Cross-Origin-Resource-Policy", "same-origin"),
)
ALONE = "default-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
POLICY = "Content-Security-Policy", f"{ALONE}; script-src 'self'; style-src 'self'; img-src 'self'; connect-src 'self'"


class Handler(BaseHTTPRequestHandler):
    owner: Home
    server: Server
    guard: Guard
    server_version, sys_version = "SaysWhere", ""

    def log_message(self, *args) -> None:
        pass

    # what is asked

    def do_GET(self) -> None:
        parts, query = self._asked()
        if not parts and self.guard.is_from_page(at_the_door=True):
            self._open(query)
        elif parts == ["favicon.ico"]:
            self._send(200, b"", "image/x-icon")
        # a picture that came to another site would tell it who uses SaysWhere
        elif (part := PARTS.get("/".join(parts))) and self.guard.is_from_page():
            self._send(200, part.read_bytes(), KINDS[part.suffix])
        elif refused := self._refused():
            self._json({"error": refused.why}, refused.status)
        else:
            self._answer(lambda: routes.show(self.owner, parts, query))

    def do_POST(self) -> None:
        parts, query = self._asked()
        sends_file = routes.is_file(parts)
        body = self._body("application/octet-stream" if sends_file else "application/json")
        if body is None:
            return
        if sends_file:
            name = unquote(self.headers.get("X-Name") or "a file")
            self._answer(lambda: routes.take(self.owner, parts, query, name, body))
        else:
            self._answer(lambda: routes.do(self.server, self.owner, parts, json.loads(body)))

    def _asked(self) -> tuple[list[str], dict[str, str]]:
        """The address in parts, and what stands behind its question mark."""
        self.guard, asked = Guard(self.headers, self.client_address[1], self.server), urlsplit(self.path)
        parts = [unquote(part) for part in asked.path.split("/") if part]
        return parts, {name: values[0] for name, values in parse_qs(asked.query).items()}

    def _refused(self) -> Refusal | None:
        refused = self.guard.refusal()
        if not refused:
            self.server.asked, self.server.left = self.server.asked + 1, False
        return refused

    def _body(self, kind: str) -> bytes | None:
        """What a request of the page brings, of the kind expected; None, with the refusal sent, for any other."""
        length = self.headers.get("Content-Length") or ""
        given = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
        refused = self._refused()
        if not refused and given != kind:
            refused = Refusal(Worded("send {0}", kind), HTTPStatus.UNSUPPORTED_MEDIA_TYPE)
        if not refused and (not length.isdecimal() or not 0 < int(length) <= MOST):
            refused = Refusal(
                Worded("a file of 1 to {0} bytes, please", f"{MOST:,}"), HTTPStatus.REQUEST_ENTITY_TOO_LARGE
            )
        if not refused:
            return self.rfile.read(int(length))
        self._json({"error": refused.why}, refused.status)
        self._leave()
        return None

    # what is answered

    def _open(self, query: dict) -> None:
        """The page, with the key for whoever may have it; no page can read it."""
        let_in, name = self.guard.lets_in(query.get("key", "")), f"{self.server.cookie}={self.server.key}"
        cookie = ("Set-Cookie", f"{name}; Path=/; Max-Age={A_MONTH}; HttpOnly; SameSite=Strict")
        key = [cookie] if let_in else []
        if let_in and "key" in query:  # out of the address
            self._send(HTTPStatus.SEE_OTHER, b"", "text/plain", ("Location", "/"), *key)
        else:
            page = (PAGE / "index.html").read_bytes().replace(b"{START}", self.server.start.encode())
            self._send(200, page, "text/html; charset=utf-8", POLICY, *key)

    def _answer(self, find: Callable[[], Any]) -> None:
        """What a request asks for, sent; one that makes no sense is told so, and why."""
        try:
            found = find()
        except (ValueError, KeyError, IndexError, TypeError) as error:
            why = error.args[0] if isinstance(error, ValueError) and error.args else Worded("no such thing")
            return self._json({"error": why}, HTTPStatus.BAD_REQUEST)
        except Exception as error:  # a fault of the program: the page and the console say so, and the window goes on
            self.server.handle_error(self.request, self.client_address)
            return self._json({"error": f"{type(error).__name__}: {error}"}, HTTPStatus.INTERNAL_SERVER_ERROR)
        if isinstance(found, routes.Content):
            return self._send(200, found.body, found.kind, *found.headers)
        if found is None:
            return self._json({"error": Worded("not found")}, HTTPStatus.NOT_FOUND)
        return self._json(found)

    def _json(self, value: Any, status: int = 200) -> None:
        self._send(
            status, json.dumps(in_pieces(value), ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8"
        )

    def _send(self, status: int, body: bytes, kind: str, *more: tuple[str, str]) -> None:
        self.send_response(status)
        for name, value in (("Content-Type", kind), ("Content-Length", str(len(body))), *HEADERS, *more):
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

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
