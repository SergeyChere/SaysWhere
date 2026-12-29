# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""What a site allows: robots.txt (RFC 9309) and the well-known file of TDMRep, by which it reserves its texts against mining.

robots.txt that cannot be reached (a server error, a timeout) means that nothing may be fetched, as RFC 9309 requires; a
robots.txt that is missing (another 4xx answer) means that everything may be, except that we treat 401 and 403 as "nothing",
to be careful. The rules are those for SaysWhere, or those for everybody. What a site says to a crawler of another name, one that
collects pages for training AI, say, is no rule for SaysWhere: there is no AI in it, and it reads a page for one person."""

from __future__ import annotations

import json
import re
import urllib.robotparser
from dataclasses import dataclass, field

AGENT = "sayswhere"


@dataclass
class Rules:
    """What one site allows, learnt once in a session."""

    robots: urllib.robotparser.RobotFileParser | None  # None: nothing may be fetched
    crawl_delay: float = 0.0
    tdm: list[tuple[str, int]] = field(default_factory=list)  # (location pattern, reservation)
    robots_note: str = ""

    def allows(self, url: str) -> bool:
        return self.robots is not None and self.robots.can_fetch(AGENT, url)

    def tdm_reservation(self, path: str) -> int | None:
        """The well-known file's value for a path: the longest location that matches it wins, None when none does."""
        fit = [(len(pattern), -n, value) for n, (pattern, value) in enumerate(self.tdm) if _location_matches(pattern, path)]
        return max(fit)[2] if fit else None


def robots_from(status: int | None, body: bytes) -> tuple[urllib.robotparser.RobotFileParser | None, float, str]:
    """The rules, from the answer to /robots.txt: its HTTP status (None when it could not be reached) and body."""
    if status is None or status >= 500:
        return None, 0.0, "robots.txt unreachable: nothing may be fetched"
    parser = urllib.robotparser.RobotFileParser()
    if status >= 400:  # there is none, and everything may be fetched; or it is forbidden, and so is everything
        parser.disallow_all = status in (401, 403)
        parser.allow_all = not parser.disallow_all
        return parser, 0.0, f"robots.txt answered {status}"
    parser.parse(body.decode("utf-8", "replace").splitlines())
    delay = parser.crawl_delay(AGENT)
    return parser, float(delay or 0.0), "robots.txt read"


def tdm_from(status: int | None, body: bytes) -> list[tuple[str, int]]:
    """The rules of /.well-known/tdmrep.json: an array of objects with "location" and "tdm-reservation" (1 or 0); anything
    else is ignored."""
    try:
        data = json.loads(body.decode("utf-8", "replace")) if status == 200 else []
    except ValueError:
        data = []
    return [(item["location"], int(item["tdm-reservation"])) for item in (data if isinstance(data, list) else [])
            if isinstance(item, dict) and isinstance(item.get("location"), str) and item.get("tdm-reservation") in (0, 1, "0", "1")]


def _location_matches(pattern: str, path: str) -> bool:
    """"*" matches any characters, a final "$" ends the match; otherwise a location matches the start of a path."""
    regex = re.escape(pattern.removesuffix("$")).replace(r"\*", ".*") + ("$" if pattern.endswith("$") else "")
    return re.match(regex, path) is not None
