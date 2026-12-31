# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The lines of all pages as one text."""

from __future__ import annotations

import re
from collections import Counter

from ..listing import AUTHOR, DRAWN, ENTRY, FAMILY, HEADING, LABELLED, LEGEND, SAME, bare
from ..reading import ABOVE, NOWHERE, ROW, Reading
from .entries import Setting, addresses, goes_on, list_without_heading, moved_right, number_of, right_edges, setting_of
from .joining import HYPHENS, joined, settled
from .lines import Line, closes
from .links import covered, led_to, onto_lines
from .margins import CAPTION
from .notes import ENDS, footnotes
from .tables import tables_as_rows, word_width

# "A PROOFS": so small capitals are written, in the heading of an appendix
APPENDED = re.compile(r"[A-Z](?:\.\d{1,2})*\.?\s+[A-Z][A-Z\s&:-]{5,}$")
BULLET = re.compile(r"[\u2022\u25e6\u25aa\u2023\u25cf\u25a0]\s")  # what begins a point of a list


def assembled(pages: list[list[Line]], body: float, reading: Reading, links: list) -> Reading:
    """The lines of a PDF's pages as paragraphs, entries and footnotes; and the file's links, on the text they cover."""
    out: list[tuple[str, list]] = []
    notes: list[tuple[str, tuple, int]] = []
    empty = ("", [])
    # whether the list has begun, the next number of one whose numbers stand bare, and whether it has none
    references, following, plain = False, 1, False
    title = 0.0  # the size of the letters of its heading
    before = None  # the line before: (left, whether it ran to the right edge of its column, size, right)
    # a paragraph of the text that a figure or a table interrupted; and the one that goes on after it
    unfinished = on = None
    held, aside, number = None, [], 0  # a list interrupted so, its lines; what stood inside it; its last number

    def whole():
        return [*held, empty, *aside, *out] if held is not None else [*out, empty, *aside] if aside else out

    edges, bare_list = right_edges(pages, body), list_without_heading(pages)
    first = next(
        (
            (n, i)
            for n, lines in enumerate(pages)
            for i, l in enumerate(lines)
            if HEADING.match(l.text) or (n, i) == bare_list
        ),
        None,
    )
    how = setting_of(pages, *first) if first else Setting("", None, False, 0.0, 0.0, (0.0, 0.0))
    onto_lines(pages, reading, links, first or (len(pages), 0), how.begin)
    for n, lines in enumerate(pages):
        heading = (
            0
            if references
            else next((i for i, l in enumerate(lines) if HEADING.match(l.text) or (n, i) == bare_list), len(lines))
        )
        kept, found = footnotes(lines[:heading], body)
        kept = tables_as_rows(kept, reading, n)
        listed, later = footnotes(
            lines[heading:], body, max((int(label) for label, *_ in [*notes, *found] if label.isdecimal()), default=0)
        )
        begins = len(kept) if (n, heading) == bare_list else -1
        lines = kept + listed
        notes += [(label, text, n) for label, text in found + later]
        linked = led_to(
            lines,
            [(x, y) for _, _, (to, x, y) in (k for k in links if isinstance(k[2], tuple)) if to == n and y is not None],
            reading.pages[n],
        )
        above, signed = None, addresses(lines)  # the height of the line before, if it is on this page
        for i, l in enumerate(lines):
            # this line's column, by the lines of its size that begin near it; a title may run across columns
            column = [
                (o.left, o.right)
                for o in lines
                if abs(o.left - l.left) < 40
                and abs(o.size - l.size) < 0.1 * l.size
                and ("row" not in o.apart or o is l)
            ]
            longest = sorted(r for _, r in column)[-max(1, len(column) // 3) :]
            edge, margin = longest[len(longest) // 2], min(left for left, _ in column)
            full = len(column) >= 3 and 0.8 * (edge - l.left) < l.right - l.left < 1.1 * (edge - l.left)
            own = next((e for e in edges if e > l.left + 0.1 * reading.pages[n][0]), None)
            # in a justified text only the last line of a paragraph ends short
            if own is not None and l.right < own + 3:
                full = l.right > own - 3
            near = before is not None and abs(l.left - before[0]) < 60  # the same column as the line before
            if (
                near
                and before[1]
                and before[3] + word_width(l, reading, n) + 0.4 * l.size < max(r for _, r in column)
                and before[3] > l.left
            ):
                # the first word of this line had room on the line before: that one was the last
                before = (before[0], False, *before[2:])
            line = (l.text, l.at)
            if references and i == 0 and l.size < 0.9 * title and HEADING.match(re.sub(r"^\d+\s+|\s+\d+$", "", l.text)):
                continue  # "74 References", at the top of the list's second page
            top = i == 0 or l.base > lines[i - 1].base + 0.1  # of a page, or of a column
            gap = above - l.base if above is not None and near else 0.0
            if (
                references
                and out[-1][0]
                and (
                    i in signed
                    or (
                        l.size > 1.08 * how.sizes[1]
                        or LEGEND.match(l.text)
                        or APPENDED.match(l.text)
                        and l.left - margin < 5
                        or how.far
                        and gap > how.far
                    )
                    and (before is None or not before[1] or top)
                    and not number < number_of(l, how.numbered) <= number + 3
                    or top
                    and l.size < 0.8 * how.sizes[0]
                )
                and not (
                    how.sizes[0] <= l.size <= how.sizes[1]
                    and not LEGEND.match(l.text)
                    and goes_on(lines, i, number, following, how)
                )
            ):
                # a figure, or the text again
                held, out, references, before, unfinished, on = out, [], False, None, None, None
            elif held is not None and goes_on(lines, i, number, following, how):
                if (
                    before is not None
                    and 0.95 * how.sizes[0] < before[2] < 1.05 * how.sizes[1]
                    and out
                    and out[-1][0]
                    and not LEGEND.match(out[-1][0])
                ):
                    held[-1] = joined(held[-1], out.pop())  # the end of an entry that was parted
                aside, out, held, references, before, unfinished, on = aside + out, held, None, True, None, None, None
            if HEADING.match(l.text) or i == begins:
                title, how = (
                    l.size,
                    setting_of(
                        pages, n, next((k for k, other in enumerate(pages[n]) if other is l), i) - (i == begins)
                    ),
                )
                out, held, aside, references, following, number, before, unfinished, on = (
                    whole(),
                    None,
                    [],
                    True,
                    1,
                    0,
                    None,
                    None,
                    None,
                )
                out += [empty, line, empty] if i != begins else [empty]
                if i != begins:
                    continue
            last = on if on is not None else next((i for i in range(len(out) - 1, -1, -1) if out[i][0]), None)
            # it goes with nothing before it or after it; the paragraph that the table interrupts goes on below
            if "row" in l.apart:
                if (
                    last is not None
                    and before is not None
                    and abs(before[2] - body) < 0.05 * body
                    and out[last][0][-1] not in ENDS
                    and (before[1] or unfinished is None and not CAPTION.match(out[last][0]))
                ):
                    unfinished = last
                mark = ROW + l.apart["row"] + ROW
                out += [empty, (mark + l.text, [NOWHERE] * len(mark) + l.at), empty]
                before = on = None
                continue
            # an entry begins with its number or its label; or where the others begin; or under a wider space; or at
            if references:
                # the left edge after a line that ended short or stood further right, or with an author after a full
                # stop. A line
                # moved right from the edge goes on with its entry, and so does one after a dash
                dash = out[-1][0][-1:] in "-\u2013" and bool(out[-1][0])
                entry, unmarked = ENTRY.match(l.text) or LABELLED.match(l.text), bare(l.text, following)
                plain = not (ENTRY.match(l.text) or unmarked) if before is None and not number else plain
                if plain and entry and ENTRY.match(l.text) and (entry[1] or entry[2]) != "1":
                    entry = None  # "239. doi:10.1000/a": the page on which the work stands
                following = following + 1 if unmarked else 0 if entry and following == 1 else following
                moved = moved_right(l, lines)
                if how.numbered == "a":
                    starts = before is None or bool(LABELLED.match(l.text))
                elif how.numbered:  # and one without a number after them, at their edge
                    starts = (
                        before is None
                        and not number
                        or number < number_of(l, how.numbered) <= number + 3
                        or (
                            before is not None
                            and l.left - margin < 5
                            and out[-1][0][-1:] == "."
                            and bool(AUTHOR.match(l.text))
                            and (not before[1] or bool(FAMILY.match(l.text)))
                        )
                    )
                # a line may be drawn for the authors of the one before
                elif how.surely and following == 1 and moved is not None and before is not None:
                    starts = (
                        moved is how.begin
                        and not dash
                        or bool(SAME.match(l.text))
                        or bool(DRAWN.match(l.text))
                        and gap > how.parted > 0
                    )
                elif how.parted and gap > 0 and following == 1 and i not in linked:
                    starts = gap > how.parted
                else:
                    starts = (
                        before is None
                        or i in linked
                        or ((entry or unmarked) and not dash)
                        or bool(SAME.match(l.text))
                        or (how.begin is not None and following == 1 and not dash and moved is how.begin)
                        or (
                            how.begin is not True
                            and l.left - margin < 5
                            and not dash
                            and (
                                not before[1]
                                or (near and l.left < before[0] - 5)
                                or (out[-1][0][-1:] == "." and AUTHOR.match(l.text))
                            )
                        )
                    )
                if starts:
                    out.append(line)
                    number = int(entry[1] or entry[2]) if entry and ENTRY.match(l.text) else number
                else:
                    out[-1] = joined(out[-1], line)
            elif (
                last is not None
                and before is not None
                and abs(l.size - before[2]) < 0.1 * l.size
                and not CAPTION.match(l.text)
                and not BULLET.match(l.text)
                and (
                    before[1]
                    or (
                        out[last][0][-1] not in ENDS
                        and (l.text[:1].islower() or out[last][0][-1] in HYPHENS and out[last][0][-2:-1].isalpha())
                    )
                )
            ):
                out[last] = joined(out[last], line)  # the paragraph goes on, here or in the next column or page;
                # a line of another size, such as a heading, is no part of it
            elif (
                unfinished is not None
                and (l.text[:1].islower() or closes(out[unfinished][0], l.text))
                and abs(l.size - body) < 0.05 * body
            ):
                out[unfinished], on, unfinished = joined(out[unfinished], line), unfinished, None
            else:
                if (
                    last is not None
                    and before is not None
                    and before[1]
                    and abs(before[2] - body) < 0.05 * body
                    and out[last][0][-1] not in ENDS
                ):
                    unfinished = last
                out, on = [*out, empty, line], None
            before, above = (l.left, full, l.size, l.right), l.base
    out = whole()
    while out and not out[0][0]:
        out.pop(0)
    while out and not out[-1][0]:
        out.pop()
    inside = " ".join(l.text for lines in pages for l in lines).lower()
    said = Counter(re.findall(r"[^\W\d_]+-[^\W\d_]+", inside)), Counter(re.findall(r"[^\W\d_]+", inside))
    text, at = [], []
    for paragraph, where in out:
        paragraph, where = settled(paragraph, where, *said)
        if paragraph[:1] == ROW:
            _, head, paragraph = paragraph.split(ROW, 2)
            where = where[len(where) - len(paragraph) :]
            reading.rows[len(at)] = (len(at) + len(paragraph), head)
        text.append(paragraph)
        at += where + [NOWHERE]
    reading.text = "\n".join(text).replace("\x02", "-")
    reading.end = len(reading.text)
    for label, (paragraph, where), page in notes:
        paragraph, where = settled(paragraph, where, *said)
        start = len(reading.text) + 1
        reading.notes.append((start, start + len(paragraph), label, page))
        reading.text += "\n" + paragraph
        at += where + [NOWHERE]
    reading.at = at[: len(reading.text)]
    reading.raised = [
        (m.start(), m.end()) for m in re.finditer(r"\[[^\]\n]*\]", reading.text) if reading.at[m.start()] == ABOVE
    ]
    by_page: dict[tuple[int, str], int] = {(page, label): k for k, (_, _, label, page) in enumerate(reading.notes)}
    reading.marks = [
        (a, b, by_page[reading.page_of(a), reading.text[a + 1 : b - 1]])
        for a, b in reading.raised
        if a < reading.end and (reading.page_of(a), reading.text[a + 1 : b - 1]) in by_page
    ]
    reading.links = covered(reading, links)
    return reading
