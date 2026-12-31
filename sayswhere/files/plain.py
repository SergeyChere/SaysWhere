# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Text files."""

from __future__ import annotations

import re
import unicodedata

from .powers import RAISED, raised
from .reading import Reading


def decoded(data: bytes) -> str:
    for encoding in ("utf-8-sig", *(["utf-16"] if data[:2] in (b"\xff\xfe", b"\xfe\xff") else []), "cp1251"):
        try:  # shortcut: a text that is not UTF-8 is taken for Windows' Cyrillic; a guesser when others turn up
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def plain_reading(data: bytes) -> Reading:
    text = decoded(data).replace("\r\n", "\n").replace("\r", "\n")
    out, spans, length = [], [], 0
    for piece in filter(None, re.split(f"([{RAISED}]+(?:[,\u2013\u2014-][{RAISED}]+)*)", text)):
        above, piece = piece[0] in RAISED, unicodedata.normalize("NFKC", piece)
        if above:
            piece = raised("".join(out)[-60:], piece)
            if piece.startswith("["):
                spans.append((length, length + len(piece)))
        out.append(piece)
        length += len(piece)
    return Reading("".join(out), end=length, raised=spans, folded=True)
