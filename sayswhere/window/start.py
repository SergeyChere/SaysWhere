# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The start of the window."""

from __future__ import annotations

import os
import sys
import threading
import webbrowser

from .. import home
from ..review import Home
from .server import Server, make_server

PORT = 8425
PORTS = 20  # that are tried, one after another
ANSWERS = 0.3  # seconds until the server does


def main(port: int, browser: bool, measure: bool = False) -> int:
    """`port`: 0 for the usual one or the next that is free. A window that is open already is shown once more.
    `measure`: with the button that begins a measurement."""
    note = home.folder() / "window.json"  # where the window is and its key, for the next start
    was = home.load(note, {})
    one, key = was.get("port", 0), was.get("key", "")
    ticket = home.running(one, key) if one and port in (0, one) else ""
    server = None if ticket else _server(port)
    if server:
        one, ticket, key = server.server_address[1], server.ticket(), server.key
        home.save(note, {"port": one, "key": key})
    address = f"http://127.0.0.1:{one}/?key="
    how = "Quit in the window stops it, or Ctrl+C here" if server else "open already"
    behind = "#measure" if measure else ""
    print(f"SaysWhere is at {address}{key}{behind} ({how})", flush=True)
    if browser and _has_screen():
        threading.Timer(ANSWERS, webbrowser.open, [address + ticket + behind]).start()
    if server:
        _serve(server)
        note.unlink(missing_ok=True)
    return 0


def _server(port: int) -> Server:
    for one in [port] if port else range(PORT, PORT + PORTS):
        try:
            return make_server(Home(), one)
        except OSError:
            continue
    raise SystemExit(f"port {port or PORT} is taken: name another with --port")


def _serve(server: Server) -> None:
    if home.BUILT:
        threading.Thread(target=server.rest, daemon=True).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print()


def _has_screen() -> bool:
    if os.name == "nt" or sys.platform == "darwin":
        return True
    return bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))
