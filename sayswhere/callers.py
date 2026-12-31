# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Whose program is calling. 127.0.0.1 belongs to everybody who has an account on the computer; but the system knows the program
at the other end of a connection, and each system tells of it in a way of its own."""

from __future__ import annotations

import ctypes
import os
import socket
import struct
import subprocess
import sys
from pathlib import Path

HERE = "127.0.0.1"


def whose(port: int, asked: int) -> int | None:
    """The number of the person whose program asks from one port of this computer at another; None where the system does
    not tell (it is Linux that does)."""
    here = f"{int.from_bytes(socket.inet_aton(HERE), sys.byteorder):08X}"
    for table in ("tcp", "tcp6"):  # in the second one the address has zeros and FFFF before it
        try:
            for line in Path("/proc/net", table).read_text(encoding="ascii").splitlines()[1:]:
                _, own, other, _, _, _, _, person, *_ = line.split()
                if own.endswith(f"{here}:{port:04X}") and other.endswith(f"{here}:{asked:04X}"):
                    return int(person)
        except (OSError, ValueError):
            continue
    return None


def own(port: int, asked: int) -> bool:
    """Whether the system says that it is a program of this same person that asks from one port of this computer at
    another. Such a program can read the person's folder as well, so nothing need be kept from it. An administrator's
    does not count, since others come through it: a browser outside of Windows' Linux, say. False also where the system
    does not tell."""
    try:
        if sys.platform == "win32":
            return _at_this_desk(port, asked)
        if os.getuid() == 0:
            return False
        return _listed(port, asked) if sys.platform == "darwin" else whose(port, asked) == os.getuid()
    except (OSError, ValueError, subprocess.SubprocessError):
        return False


def _listed(port: int, asked: int) -> bool:
    """A Mac shows everybody the connections of their own programs."""
    said = subprocess.run(
        ["/usr/sbin/lsof", "-nP", "-a", f"-u{os.getuid()}", f"-iTCP@{HERE}:{port}", "-Fn"],
        capture_output=True,
        timeout=5,
        check=False,
    )
    return f"n{HERE}:{port}->{HERE}:{asked}".encode() in said.stdout.splitlines()


def _at_this_desk(port: int, asked: int) -> bool:
    """Windows names the program at each end of a connection, and the session in which a program runs. Everybody who is
    signed in has a session of their own; number 0 is that of the services, which run for all."""
    size = ctypes.c_ulong(1 << 20)  # enough for 43,000 connections
    table = ctypes.create_string_buffer(size.value)
    # 4: the connections, each with its program
    if ctypes.windll.iphlpapi.GetExtendedTcpTable(table, ctypes.byref(size), False, socket.AF_INET, 4, 0):
        return False

    def session(program: int) -> int:
        found = ctypes.c_ulong(0)
        return found.value if ctypes.windll.kernel32.ProcessIdToSessionId(program, ctypes.byref(found)) else 0

    ends, lines = (
        (socket.inet_aton(HERE), port.to_bytes(2, "big"), socket.inet_aton(HERE), asked.to_bytes(2, "big")),
        int.from_bytes(table.raw[:4], "little"),
    )
    programs = [
        program
        for _, *found, program in struct.iter_unpack("<I4s2s2x4s2s2xI", table.raw[4 : 4 + 24 * lines])
        if tuple(found) == ends
    ]
    return bool(programs) and session(programs[0]) == session(os.getpid()) != 0
