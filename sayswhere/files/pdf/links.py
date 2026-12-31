# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The links of a file, and the text under them."""

from __future__ import annotations

import ctypes
import re

from ..reading import Reading
from .entries import moved_right
from .lines import Line


def page_links(pdf, page, raw, frame) -> list[tuple]:
    """The links of a page: the rectangle of each, in shares of the page, and where it leads: (page, x, y) in the file,
    x or y None where the file does not say, or an address."""
    out, position, link = [], ctypes.c_int(0), raw.FPDF_LINK()
    has = [ctypes.c_int() for _ in range(3)]
    x, y, zoom = (ctypes.c_float() for _ in range(3))
    while raw.FPDFLink_Enumerate(page, ctypes.byref(position), ctypes.byref(link)):
        box = raw.FS_RECTF()
        if not raw.FPDFLink_GetAnnotRect(link, ctypes.byref(box)):
            continue
        where = frame(box.left, box.top, box.right, box.bottom)
        target = raw.FPDFLink_GetDest(pdf, link)
        action = raw.FPDFLink_GetAction(link)
        if not target and action:
            size = raw.FPDFAction_GetURIPath(pdf, action, None, 0)
            if size > 1:
                buffer = ctypes.create_string_buffer(size)
                raw.FPDFAction_GetURIPath(pdf, action, buffer, size)
                address = buffer.value.decode("utf-8", "replace").strip()
                if address.startswith(("http://", "https://")):
                    out.append((where, address))
                continue
            target = raw.FPDFAction_GetDest(pdf, action)
        to = raw.FPDFDest_GetDestPageIndex(pdf, target) if target else -1
        if to >= 0:
            known = raw.FPDFDest_GetLocationInPage(target, *map(ctypes.byref, (*has, x, y, zoom)))
            out.append(
                (where, (to, x.value if known and has[0].value else None, y.value if known and has[1].value else None))
            )
    return out


def onto_lines(
    pages: list[list[Line]], reading: Reading, links: list, first: tuple[int, int], begin: bool | None
) -> None:
    """Most files name a place above the line to which a link leads. Others, such as those that pandoc makes, name the
    foot of this line itself, and the one under it would be taken for it. Which of the two a file does its links into
    the list of references tell, whose heading is `first`, a page and a line: "Smith et al., 2018" leads to the entry
    that begins with Smith, "[12]" to the one with this number; where the words do not tell it, the way does in which
    the entries begin. The places at the foot of a line are moved up, onto it."""
    votes, at_foot = 0, {}
    for k, (n, where, what) in enumerate(links):
        if not isinstance(what, tuple) or what[2] is None:
            continue
        to, x, y = what
        width, height = reading.pages[to]
        near = [
            ((1 - line.base - y) * height / line.size, i)
            for i, line in enumerate(pages[to])
            if (to, i) > first and (x is None or abs(line.left / width - x) < 0.12)
        ]
        foot, under = (
            [i for by, i in near if abs(by) <= 0.25],
            min(((by, i) for by, i in near if by > 0.25), default=None),
        )
        if not foot:
            continue
        lines = [pages[to][i] for i in (foot[0], under[1] if under else foot[0])]
        at_foot[k] = 0.5 * lines[0].size / height
        said = covered_by(where, pages[n], reading)
        fits = [begins_with(line.text, said) for line in lines]
        if fits[0] == fits[1] and begin is not None:
            fits = [moved_right(line, pages[to]) is begin for line in lines]
        votes += fits[0] - fits[1]
    for k, up in at_foot.items() if votes > 0 else ():
        n, where, (to, x, y) = links[k]
        links[k] = (n, where, (to, x, y - up))


def covered_by(where: tuple, lines: list[Line], reading: Reading) -> str:
    """The words that a link covers; if they are a year alone, as in "Smith et al. (2018)", with those before them."""
    top, bottom = where[1], where[3]
    near = [line for line in lines if top - 0.02 < 1 - line.base < bottom + 0.02]
    return "".join(" " + _said(line, on) for line in near if (on := _covered(line, where, reading)))


def _covered(line: Line, where: tuple, reading: Reading) -> list[int]:
    """The letters of a line whose middle lies within a place of the page."""
    left, top, right, bottom = where

    def is_inside(place: tuple) -> bool:
        return left <= (place[1] + place[3]) / 2 <= right and top <= (place[2] + place[4]) / 2 <= bottom

    return [p for p, i in enumerate(line.at) if i >= 0 and is_inside(reading.places[i])]


def _said(line: Line, on: list[int]) -> str:
    said = line.text[on[0] : on[-1] + 1]
    is_year = re.fullmatch(r"\W*(?:19|20)\d\d[a-z]?\W*", said)
    return (line.text[max(0, on[0] - 60) : on[0]] if is_year else "") + said


def begins_with(line: str, said: str) -> bool:
    """Whether an entry that begins with this line may be meant by a citation: by its number, or by its first author."""
    number, name = re.match(r"\W*(\d{1,3})\b", line), re.search(r"[^\W\d_]{3,}", line)
    return bool(number and number[1] == said.strip(" ()[],.;") or name and name.group() in said)


def led_to(lines: list[Line], targets: list[tuple], size: tuple[float, float]) -> set[int]:
    """The lines of a page to which links lead, by their numbers: of the lines under the place where a link leads, the
    nearest one, in its column if the link says how far to the right."""
    out = set()
    for x, y in targets:
        under = [
            (1 - line.base - y, i)
            for i, line in enumerate(lines)
            if 1 - line.base - y > 0.25 * line.size / size[1] and (x is None or abs(line.left / size[0] - x) < 0.12)
        ]
        if under and min(under)[0] < 0.06:
            out.add(min(under)[1])
    return out


def covered(reading: Reading, links: list) -> list[tuple]:
    """The links as pieces of the text: the characters whose middle is inside a link's rectangle, or close to one with
    none."""
    standing: dict[int, list[tuple]] = {}  # of each page with links, its characters
    pages = {page for page, _, _ in links}
    for position, i in enumerate(reading.at):
        if i >= 0 and reading.places[i][0] in pages:
            _, left, top, right, bottom = reading.places[i]
            standing.setdefault(reading.places[i][0], []).append(((left + right) / 2, (top + bottom) / 2, position))
    out = []
    for page, (left, top, right, bottom), what in links:
        beside = [
            (v, p) for u, v, p in standing.get(page, ()) if left <= u <= right and top - 0.002 <= v <= bottom + 0.002
        ]
        # not the lowered 1 of "T1", a line above
        inside = sorted(p for v, p in beside if top <= v <= bottom) or sorted(p for _, p in beside)
        for piece in runs(inside):
            out.append((piece[0], piece[-1] + 1, what))
    return sorted(out, key=lambda one: one[:2])


def runs(positions: list[int]) -> list[list[int]]:
    """Positions in the text that follow one another, spaces between them allowed."""
    out: list[list[int]] = []
    for p in positions:
        if out and p - out[-1][-1] <= 2:
            out[-1].append(p)
        else:
            out.append([p])
    return out
