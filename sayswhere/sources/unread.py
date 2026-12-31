# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 SergeyChere
"""Why there is no text of a source, or no more of it than an abstract."""

from __future__ import annotations

from ..text import Worded, joined

WHY = {
    "closed": Worded("The paper is closed: no open copy is known."),
    "only-pdf": Worded("An open copy exists, a PDF."),
    "no-copy": Worded("No open copy was found."),
    "not-asked": Worded(
        "This does not look like a reference, so nothing of it was sent out. Name the source yourself."
    ),
    "address": Worded(
        "The manuscript gives a web address. Its owner, who may be the author, would see that somebody reads it; your "
        "e-mail is not sent there."
    ),
    "not-found": "",
    "pdf": Worded("It is a PDF that SaysWhere could not read."),
    "refused-robots": Worded("Its site does not let programs read it (robots.txt)."),
    "refused-tdm": Worded("Its site reserves the text against reading by programs."),
    "too-little-text": Worded("Its page holds hardly any text."),
    "allowance": Worded(
        "OpenAlex keeps its text, but the hundred texts that it gives away a day are used up: open the manuscript "
        "again tomorrow."
    ),
    "site-busy": Worded("Its site asked to come later."),
    "skipped-site-slow": Worded("Its site asks for pauses of more than a minute."),
}
WHY_NO_PDF = {  # of an open copy
    **WHY,
    "pdf": Worded("SaysWhere could not read it."),
    "read": Worded("SaysWhere found another text there, or hardly more than the abstract."),
}


def unread(item: dict) -> str:
    """Why there is no text of a source, or no more of it, in words for a person; "" where there is nothing to say."""
    is_read = item.get("outcome") == "read"
    what, note = item.get("without" if is_read else "outcome", ""), item.get("note", "")
    if not what:
        return ""
    more = Worded(": {0}", note) if note else ""
    if what == "error" and is_read:
        return Worded("Its text could not be reached{0}.", more)
    if what == "error":
        return Worded("The source could not be reached{0}.", more)
    said, barred = WHY[what] if what in WHY else _unread(is_read, note or what), item.get("barred")
    if not said or not barred:
        return said
    return joined([said, WHY_NO_PDF.get(barred) or Worded("SaysWhere could not get it{0}.", more)], " ")


def _unread(is_read: bool, why: str) -> str:
    if is_read:
        return Worded("Its text could not be read ({0}).", why)
    return Worded("The source could not be read ({0}).", why)
