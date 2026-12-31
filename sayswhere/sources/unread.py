# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Why there is no text of a source, or no more of it than an abstract."""

from __future__ import annotations

WHY = {
    "closed": "The paper is closed: no open copy is known.",
    "only-pdf": "An open copy exists, a PDF.",
    "no-copy": "No open copy was found.",
    "not-asked": "This does not look like a reference, so nothing of it was sent out. Name the source yourself.",
    "address": (
        "The manuscript gives a web address. Its owner, who may be the author, would see that somebody reads it; your "
        "e-mail is not sent there."
    ),
    "not-found": "",
    "pdf": "It is a PDF that SaysWhere could not read.",
    "refused-robots": "Its site does not let programs read it (robots.txt).",
    "refused-tdm": "Its site reserves the text against reading by programs.",
    "too-little-text": "Its page holds hardly any text.",
    "allowance": (
        "OpenAlex keeps its text, but the hundred texts that it gives away a day are used up: open the manuscript "
        "again tomorrow."
    ),
    "site-busy": "Its site asked to come later.",
    "skipped-site-slow": "Its site asks for pauses of more than a minute.",
}
WHY_NO_PDF = {  # of an open copy
    **WHY,
    "pdf": "SaysWhere could not read it.",
    "read": "SaysWhere found another text there, or hardly more than the abstract.",
}


def unread(item: dict) -> str:
    """Why there is no text of a source, or no more of it, in words for a person; "" where there is nothing to say."""
    is_read = item.get("outcome") == "read"
    what, note = item.get("without" if is_read else "outcome", ""), item.get("note", "")
    text, more = "Its text" if is_read else "The source", f": {note}" if note else ""
    if not what:
        return ""
    if what == "error":
        return f"{text} could not be reached{more}."
    said, barred = WHY.get(what, f"{text} could not be read ({note or what})."), item.get("barred")
    return f"{said} {WHY_NO_PDF.get(barred, f'SaysWhere could not get it{more}.')}" if said and barred else said
