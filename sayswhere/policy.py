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
from dataclasses import dataclass, field
from urllib.parse import quote, urlsplit

AGENT = "sayswhere"


@dataclass
class Robots:
    """A robots.txt as RFC 9309 reads it: the groups that name a program are one, or those for everybody if none does;
    of the rules that fit an address the longest decides, and the one that allows where two are as long. (Python's own
    reader does so in its newest versions alone: before, it took the first rule that fits, and "*" inside one for a
    star.)"""

    # (programs, (path, whether it is allowed), pauses)
    groups: list[tuple[set[str], list[tuple[str, bool]], list[float]]] = field(default_factory=list)

    def _of(self, agent: str) -> list[tuple]:
        return [group for group in self.groups if agent.lower() in group[0]] or [
            group for group in self.groups if "*" in group[0]
        ]

    def can_fetch(self, agent: str, url: str) -> bool:
        parts = urlsplit(url)
        path = _spelt((parts.path or "/") + ("?" + parts.query if parts.query else ""))
        fit = [
            (len(pattern), allowed)
            for _, rules, _ in self._of(agent)
            for pattern, allowed in rules
            if _location_matches(pattern, path)
        ]
        return path == "/robots.txt" or not fit or max(fit)[1]

    def crawl_delay(self, agent: str) -> float:
        """The seconds between two pages that the site asks for."""
        return max((pause for _, _, pauses in self._of(agent) for pause in pauses), default=0.0)


@dataclass
class Rules:
    """What one site allows, learnt once in a session."""

    robots: Robots | None  # None: nothing may be fetched
    crawl_delay: float = 0.0
    tdm: list[tuple[str, int]] = field(default_factory=list)  # (location pattern, reservation)
    robots_note: str = ""

    def allows(self, url: str) -> bool:
        return self.robots is not None and self.robots.can_fetch(AGENT, url)

    def tdm_reservation(self, path: str) -> int | None:
        """The well-known file's value for a path: the longest location that matches it wins, None when none does."""
        fit = [
            (len(pattern), -n, value) for n, (pattern, value) in enumerate(self.tdm) if _location_matches(pattern, path)
        ]
        return max(fit)[2] if fit else None


def robots_from(status: int | None, body: bytes) -> tuple[Robots | None, float, str]:
    """The rules, from the answer to /robots.txt: its HTTP status (None when it could not be reached) and body."""
    if status is None or status >= 500:
        return None, 0.0, "robots.txt unreachable: nothing may be fetched"
    if status >= 400:  # there is none, and everything may be fetched; or it is forbidden, and so is everything
        return (
            Robots([({"*"}, [("/", False)], [])] if status in (401, 403) else []),
            0.0,
            f"robots.txt answered {status}",
        )
    robots, named = Robots(), False  # and whether the line before named a program: several may, before their rules
    for line in body.decode("utf-8-sig", "replace").splitlines():
        name, _, value = (part.strip() for part in line.split("#", 1)[0].partition(":"))
        name = name.lower()
        if name == "user-agent":
            if not named:
                robots.groups.append((set(), [], []))
            robots.groups[-1][0].update(re.findall(r"^(?:\*|[a-z_-]+)", value.lower()))
            named = True
        elif name in ("allow", "disallow", "crawl-delay") and robots.groups:
            _, rules, pauses = robots.groups[-1]
            if name == "crawl-delay":
                pauses += [float(value)] if re.fullmatch(r"\d{1,6}(?:\.\d+)?", value) else []
            elif value:  # "Disallow:" forbids nothing
                rules.append((_spelt(value), name == "allow"))
            named = False
    return robots, robots.crawl_delay(AGENT), "robots.txt read"


def tdm_from(status: int | None, body: bytes) -> list[tuple[str, int]]:
    """The rules of /.well-known/tdmrep.json: an array of objects with "location" and "tdm-reservation" (1 or 0);
    anything else is ignored."""
    try:
        data = json.loads(body.decode("utf-8", "replace")) if status == 200 else []
    except ValueError:
        data = []
    return [
        (item["location"], int(item["tdm-reservation"]))
        for item in (data if isinstance(data, list) else [])
        if isinstance(item, dict)
        and isinstance(item.get("location"), str)
        and item.get("tdm-reservation") in (0, 1, "0", "1")
    ]


def _spelt(path: str) -> str:
    """A path in one spelling: a letter is itself, and what is no letter of ASCII is written with "%"."""
    path = quote(path, safe="!#$%&'()*+,/:;=?@[]~")
    return re.sub(
        r"%[0-9A-Fa-f]{2}",
        lambda m: said if re.fullmatch(r"[A-Za-z0-9._~-]", said := chr(int(m.group()[1:], 16))) else m.group().upper(),
        path,
    )


def _location_matches(pattern: str, path: str) -> bool:
    """ "*" matches any characters, a final "$" ends the match; otherwise a location matches the start of a path."""
    first, *others = pattern.removesuffix("$").split("*")
    if not path.startswith(first):
        return False
    at, last = len(first), others.pop() if pattern.endswith("$") and others else None
    for piece in others:
        at = path.find(piece, at)
        if at < 0:
            return False
        at += len(piece)
    if last is not None:
        return path.endswith(last) and at + len(last) <= len(path)
    return not pattern.endswith("$") or at == len(path)
