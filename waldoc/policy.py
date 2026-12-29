# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""What a site allows: robots.txt (RFC 9309), the TDM Reservation Protocol's
well-known file, and whether the site shuts out AI-training crawlers.

robots.txt that cannot be reached (a server error, a timeout) means that
nothing may be fetched, as RFC 9309 requires; a robots.txt that is missing
(another 4xx answer) means that everything may be, except that we treat 401 and
403 as "nothing", to be careful. A site whose robots.txt keeps out any of the
well-known AI-training crawlers is taken to reserve its pages against text and
data mining, though it names some other crawler: its owner has said what they
want."""

from __future__ import annotations

import json
import re
import urllib.robotparser
from dataclasses import dataclass, field

AGENT = "waldoc"

# Crawlers that collect pages for training AI models. A site that keeps any of
# them out has opted out of AI training, whoever asks.
AI_CRAWLERS = (
    "GPTBot", "CCBot", "Google-Extended", "anthropic-ai", "ClaudeBot", "Applebot-Extended", "Bytespider",
    "PerplexityBot", "meta-externalagent", "cohere-ai",
)


@dataclass
class Rules:
    """What one site allows, learnt once in a session."""

    robots: urllib.robotparser.RobotFileParser | None  # None: nothing may be fetched
    crawl_delay: float = 0.0
    tdm: list[tuple[str, int]] = field(default_factory=list)  # (location pattern, reservation)
    robots_note: str = ""

    def allows(self, url: str) -> bool:
        return self.robots is not None and self.robots.can_fetch(AGENT, url)

    def ai_opt_out(self, url: str) -> bool:
        """Some AI-training crawler is kept out of this URL, while crawlers in
        general are let in."""
        if self.robots is None:
            return False
        return any(not self.robots.can_fetch(agent, url) for agent in AI_CRAWLERS)

    def tdm_reservation(self, path: str) -> int | None:
        """The well-known file's value for a path: the most specific matching
        location wins; None when nothing matches."""
        best = None
        for pattern, value in self.tdm:
            if _location_matches(pattern, path):
                if best is None or len(pattern) > len(best[0]):
                    best = (pattern, value)
        return best[1] if best else None


def robots_from(status: int | None, body: bytes) -> tuple[urllib.robotparser.RobotFileParser | None, float, str]:
    """Builds the robots rules from the answer to /robots.txt: its HTTP status
    (None when it could not be reached) and body."""
    if status is None or status >= 500:
        return None, 0.0, "robots.txt unreachable: nothing may be fetched"
    parser = urllib.robotparser.RobotFileParser()
    if status in (401, 403):
        parser.disallow_all = True
        return parser, 0.0, f"robots.txt answered {status}: nothing may be fetched"
    if status >= 400:
        parser.allow_all = True
        return parser, 0.0, "no robots.txt: everything may be fetched"
    parser.parse(body.decode("utf-8", "replace").splitlines())
    delay = parser.crawl_delay(AGENT)
    return parser, float(delay or 0.0), "robots.txt read"


def tdm_from(status: int | None, body: bytes) -> list[tuple[str, int]]:
    """The rules of /.well-known/tdmrep.json: a JSON array of objects with
    "location" and "tdm-reservation" (1 or 0); anything else is ignored."""
    if status != 200:
        return []
    try:
        data = json.loads(body.decode("utf-8", "replace"))
    except ValueError:
        return []
    rules = []
    if isinstance(data, list):
        for item in data:
            if isinstance(item, dict) and isinstance(item.get("location"), str):
                value = item.get("tdm-reservation")
                if value in (0, 1, "0", "1"):
                    rules.append((item["location"], int(value)))
    return rules


def _location_matches(pattern: str, path: str) -> bool:
    """TDMRep locations: "*" matches any characters, a final "$" ends the match,
    and otherwise the pattern matches the start of the path; case counts."""
    anchored = pattern.endswith("$")
    body = pattern[:-1] if anchored else pattern
    regex = "".join(".*" if ch == "*" else re.escape(ch) for ch in body)
    return re.match(regex + ("$" if anchored else ""), path) is not None
