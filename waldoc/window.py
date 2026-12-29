# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The window: a server for this computer alone, and one page (window.html) that a browser on it opens.

A manuscript under review is nobody else's business. The server listens at 127.0.0.1 only; it answers a request only if the
browser says that this page made it, so that no web site open beside it can ask for anything, not even for a picture of a
page; and it lets nothing be kept in the browser's cache."""

from __future__ import annotations

import json
import os
import threading
import urllib.request
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

from . import documents, home
from .report import report
from .review import Home

PAGE = Path(__file__).with_name("window.html")
PORT = 8425
MOST = 200_000_000  # bytes of a file
KINDS = {"pdf": "application/pdf", "text": "text/plain; charset=utf-8"}


class Handler(BaseHTTPRequestHandler):
    owner: Home
    server_version, sys_version = "waldoc", ""

    def log_message(self, *args) -> None:
        pass

    def _send(self, status: int, body: bytes, kind: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        if kind.startswith("text/html"):
            self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; "
                                                        "img-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, value, status: int = 200) -> None:
        self._send(status, json.dumps(value, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

    def _from_this_page(self, at_the_door: bool = False) -> bool:
        """A request that this page made: its address is this computer's own, so that no web site's name was pointed here
        (DNS rebinding), and the browser names no other site as the one that asks. The page itself, which holds nothing, may
        be opened from anywhere (`at_the_door`)."""
        host = (self.headers.get("Host") or "").strip().lower()
        origin, site = self.headers.get("Origin"), self.headers.get("Sec-Fetch-Site")
        return host.rsplit(":", 1)[0] in ("127.0.0.1", "localhost") and origin in (None, f"http://{host}") and \
            (at_the_door or site in (None, "same-origin", "none"))

    def _body(self, kind: str) -> bytes | None:
        """What a request of the page brings, of the kind expected; None, with the refusal sent, for any other."""
        length = self.headers.get("Content-Length") or ""
        if not self._from_this_page():
            self._json({"error": "only the window itself may ask this; open it as http://127.0.0.1:PORT"}, HTTPStatus.FORBIDDEN)
        elif (self.headers.get("Content-Type") or "").split(";")[0].strip().lower() != kind:
            self._json({"error": f"send {kind}"}, HTTPStatus.UNSUPPORTED_MEDIA_TYPE)
        elif not length.isdigit() or not 0 < int(length) <= MOST:
            self._json({"error": f"a file of 1 to {MOST:,} bytes, please"}, HTTPStatus.REQUEST_ENTITY_TOO_LARGE)
        else:
            return self.rfile.read(int(length))
        self.close_connection = True
        return None

    def _answered(self, answer) -> None:
        """What a request asks for, sent; one that makes no sense is told so, and why."""
        try:
            found = answer()
        except ValueError as error:
            self._json({"error": str(error)}, HTTPStatus.BAD_REQUEST)
            return
        except (KeyError, IndexError, TypeError):
            self._json({"error": "no such thing"}, HTTPStatus.BAD_REQUEST)
            return
        except Exception as error:  # a fault of the program: the page says so, and the window goes on
            self._json({"error": f"{type(error).__name__}: {error}"}, HTTPStatus.INTERNAL_SERVER_ERROR)
            return
        if isinstance(found, tuple):
            self._send(200, *found)
        elif found is None:
            self._json({"error": "not found"}, HTTPStatus.NOT_FOUND)
        else:
            self._json(found)

    def do_GET(self) -> None:  # noqa: N802 (the name is set by http.server)
        parts, query = [unquote(p) for p in urlsplit(self.path).path.split("/") if p], {k: v[0] for k, v in parse_qs(urlsplit(self.path).query).items()}
        if not self._from_this_page(at_the_door=not parts):
            self._json({"error": "only the window itself may ask this"}, HTTPStatus.FORBIDDEN)
        elif not parts:
            self._send(200, PAGE.read_bytes(), "text/html; charset=utf-8")
        elif parts == ["favicon.ico"]:
            self._send(200, b"", "image/x-icon")
        elif parts == ["api", "state"]:
            settings = home.settings()
            self._json({"waldoc": str(home.folder()), "email": settings["email"], "key": bool(settings["openalex_key"]), "documents": self.owner.listed()})
        else:
            self._answered(lambda: self._found(parts, query))

    def _found(self, parts: list[str], query: dict):
        document = self.owner.document(parts[2]) if parts[:2] == ["api", "documents"] and len(parts) > 2 else None
        if not document:
            return None
        match parts[3:]:
            case []:
                return document.shown()
            case ["state"]:
                return document.state(int(query.get("since", 0)))
            case ["view"]:
                return document.view(int(query["phrase"]), query["source"])
            case ["phrase"]:
                return document.phrase(int(query["phrase"])) if "phrase" in query else \
                    document.phrase_at(int(query["page"]), float(query["x"]), float(query["y"])) or {}
            case ["pages", number]:
                return documents.picture(document.data, int(number), min(4000, max(200, int(query.get("width", 1200))))), "image/png"
            case ["files", key, _]:
                file = document.folder / "given" / f"{key}.file"
                return (file.read_bytes(), KINDS.get(document.given[key]["kind"], "application/octet-stream")) if key in document.given else None
            case ["report"]:
                return report(document).encode("utf-8"), "text/html; charset=utf-8"
        return None

    def do_POST(self) -> None:  # noqa: N802
        parts, query = [unquote(p) for p in urlsplit(self.path).path.split("/") if p], {k: v[0] for k, v in parse_qs(urlsplit(self.path).query).items()}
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
        return document and document.give(int(query["phrase"]), query.get("source", ""), int(cite) if cite else None, name, data)

    def _told(self, parts: list[str], said: dict):
        if parts == ["api", "settings"]:
            self.owner.set(str(said["email"]), str(said.get("key") or (home.settings()["openalex_key"] if said.get("same") else "")))
            return {}
        document = self.owner.document(parts[2]) if len(parts) == 4 and parts[:2] == ["api", "documents"] else None
        if not document:
            return None
        phrase, cite = int(said.get("phrase") or 0), said.get("cite")
        match parts[3]:
            case "answer":
                document.answer(said)
                return document.state()
            case "undo":
                return {"back": document.undo(float(said.get("worked") or 0)), **document.state()}
            case "later":
                document.later(str(said["check"]), bool(said["on"]))
                return document.state()
            case "choose":
                return document.choose(phrase, str(said.get("source") or ""), cite, str(said.get("entry") or ""), str(said.get("said") or ""))
            case "forget":
                document.forget(phrase, str(said["source"]), cite)
                return {}
            case "again":
                document.again(str(said["source"]))
                return {}
            case "measure":
                return document.measure()
            case "stop":
                document.stop_measure()
                return {}
            case "remove":
                self.owner.remove(document.id)
                return {}
        return None


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = os.name != "nt"  # on Windows it would let two windows share a port


def make_server(owner: Home, port: int = 0) -> Server:
    return Server(("127.0.0.1", port), type("Bound", (Handler,), {"owner": owner}))


def running(port: int) -> bool:
    """Whether a window on the same folder is open there already."""
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(f"http://127.0.0.1:{port}/api/state", timeout=2) as answer:
            return json.loads(answer.read()).get("waldoc") == str(home.folder())
    except (OSError, ValueError, AttributeError):
        return False


def main(port: int, browser: bool) -> int:
    server = None
    for one in [port] if port else range(PORT, PORT + 20):
        if running(one):
            break
        try:
            server = make_server(Home(), one)
            break
        except OSError:
            continue
    else:
        raise SystemExit(f"port {port or PORT} is taken: name another with --port")
    address = f"http://127.0.0.1:{one}"
    print(f"waldoc is at {address}" + ("" if server else ", open already") + (" (Ctrl+C stops it)" if server else ""), flush=True)
    if browser and (os.name == "nt" or os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
        threading.Timer(0.3, webbrowser.open, [address]).start()
    if server:
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print()
    return 0
