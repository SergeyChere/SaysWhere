# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The citations of a manuscript."""

from __future__ import annotations

import re
from itertools import takewhile

from ..files import AUTHOR, BARE, CELLS, ENTRY, HEADING, LABELLED, LEGEND, Reading, bare
from ..references import identifiers
from ..text import CITED, plainly, sentence_spans
from .names import in_words, names_before, names_that_are_words
from .patterns import (
    A_WORK,
    AND,
    DASH,
    DATED,
    ET_AL,
    FIRST_PRINT,
    GLUED,
    GROUP,
    IBID,
    IN_NUMBERS,
    INTERVAL,
    LABEL,
    LEADS,
    MIN_WORDS,
    MONTHS,
    NO_SOURCE,
    NOTES,
    NUMBER,
    NUMBERED,
    OWN,
    PART,
    PARTICLES,
    PERIOD,
    PIECES,
    PLACE,
    PROSE,
    QUOTED,
    ROUND,
    SHORT,
    SQUARE,
    UNDATED,
    UP,
    URL,
    YEAR,
)
from .source import Source, describes, with_names


class Parser:
    def __init__(self, reading: Reading):
        self.reading, self.text = reading, reading.text
        self.sources: list[dict] = []
        self.known: list[Source] = []  # the entries of the list, as many as `listed`
        # "12" or "smi20" -> the number of its source, in the list of this part of the text
        self.labels: dict[str, int] = {}
        self.parts: list[tuple[int, dict, range]] = []  # of each list: where it ends, its labels, its sources
        self.near: range = range(0)  # the sources of the list of this part of the text
        self.cites: list[dict] = []
        self.phrases: list[dict] = []
        self.theirs: list[tuple[int, int]] = []  # the lines of the list of references and of the notes: no phrases
        self.ends: dict[str, tuple[int, int]] = {}  # the notes at the end of the text: label -> where the note stands
        self.of_note: dict = {}  # a note -> what it cites
        self.listed = 0  # so many of the sources are the entries of the list
        self.last: list[int] = []  # the source cited last, for "ibid."
        self.found_list = False
        self.style = "square"
        # "He", "Will": the names of the list that are words of the language as well
        self.words_and_names: set[str] = set()
        # where the text begins, after its title, its authors and their addresses: at the first paragraph that speaks in
        # sentences
        self.begins = next(
            (
                start
                for start, line in self.lines()
                if line.rstrip()[-1:] in tuple(".:?!") and sum(word[0].islower() for word in line.split()) >= 15
            ),
            reading.end,
        )

    def parse(self) -> dict:
        self.lists()
        self.listed = len(self.sources)
        self.words_and_names = {name for one in self.known for name in names_that_are_words(one.text)}
        self.headings = [
            place
            for start, line in self.lines()
            if HEADING.match(line)
            for place in [
                next((self.reading.places[i] for i in self.reading.at[start : start + len(line)] if i >= 0), None)
            ]
            if place
        ]
        self.links = [
            (a, b, self.led_to(what))
            for a, b, what in self.reading.links
            if isinstance(what, tuple) and a < self.reading.end
        ]
        self.links = [link for link in self.links if link[2] is not None]
        self.labels = {label: n for _, labels, _ in reversed(self.parts) for label, n in labels.items()}
        self.style = self.how_numbered()
        for start, line in self.lines():
            if not any(a <= start < b for a, b in self.theirs):
                self.at_part(start)
                self.paragraph(start, line)
        self.second_look()
        return {"phrases": self.phrases, "cites": self.cites, "sources": self.sources, "list": self.found_list}

    def names_before(self, stop: int, start: int = 0) -> list[tuple[str, int, int]]:
        return names_before(self.text, stop, start, self.words_and_names)

    def second_look(self) -> None:
        """The entries of the list that no citation was tied to: their author's name with their year near by is a
        citation that the first reading did not see, or a question to the person. Of an entry that has not even that,
        where its author's name stands is told."""
        tied = {n for one in self.cites for n in one["found"]}
        for n, entry in enumerate(self.known):
            if n in tied:
                continue
            for name in entry.called():
                # "He" alone says nothing; "He et al.", "He and Li", "He, Li, and" and "He (" do
                word = name in self.words_and_names
                after = (
                    r"(?=\s+(?:" + ET_AL + r"|and\b|&)|,\s+[" + UP + r"][\w'\u2019-]+,|\s*\()" if word else r"(?!\w)"
                )
                said = re.compile(r"(?<!\w)" + re.escape(name).replace(r"\ ", r"\s+") + after)
                places = [
                    m
                    for m in said.finditer(self.text, 0, self.reading.end)
                    if not any(a <= m.start() < b for a, b in self.theirs)
                ]
                if places and "named" not in self.sources[n]:
                    self.sources[n]["named"] = places[0].start()
                dated = r"(?<!\d)(?:" + (entry.year or "|".join(y for y, _ in entry.years) or "(?!)") + r")[a-z]?(?!\d)"
                for m in places:
                    near = re.compile(
                        r"(?:\[[^\[\]\d]+\]|(?![)\];]|[.!?]\s+[" + UP + r"])[\s\S]){0,80}?" + dated
                    ).match(self.text, m.end())
                    if near:
                        end = near.end()
                        if self.text.count("(", m.start(), end) > self.text.count(")", m.start(), end):
                            # "Nagle (Riddle of the Month, March 2004, a puzzle)"
                            end = max(end, self.text.find(")", end, end + 60) + 1)
                        self.asked(n, m.start(), end)
        if self.style == "raised":
            self.raised_in_doubt(tied)

    def raised_in_doubt(self, tied: set[int]) -> None:
        """Where sources are cited by raised numbers, one that was read as a power may be a source's all the same:
        behind a name with a digit in it or of one capital letter, "H1N1", "p53", "vitamin D"; and, if no citation was
        tied to its entry, behind anything but a ten or a unit, there where the numbers, counted in the order of the
        text, have their gap."""
        alone: dict[int, list[tuple[int, int]]] = {}
        for m in re.finditer(
            r"([^\s()\[\]/=^]+|\((?:[^()\n]|\([^()\n]*\)){1,80}\))\^(\d{1,3})(?!\d)", self.text[: self.reading.end]
        ):
            self.at_part(m.start())
            n = self.labels.get(m[2])
            if n is None or "\\" in m[1] or any(a <= m.start() < b for a, b in self.theirs):
                continue
            named = (
                m[1][0] != "("
                and re.search(r"\d", m[1])
                and re.search(r"[^\W\d_]", m[1])
                or re.fullmatch(r"[A-Z]", m[1])
            )
            # R^2 and x1^2 are squares
            if named and not (m[2] in "23" and re.fullmatch(r"[^\W\d_]\d?|\d+[^\W\d_]", m[1])):
                self.asked(n, *m.span(), m.end(1))
            elif n not in tied and not re.search(r"(?:^|\D)10$|(?:^|\W|\d)(?:[cdkmn\u00b5μ]?m|s)$", m[1]):
                alone.setdefault(n, []).append((*m.span(), m.end(1)))
        first = {n: min(one["at"][0] for one in self.cites if n in one["found"]) for n in tied}
        for n, places in alone.items():
            after, before = (
                first.get(next((k for k in side if k in first), -1))
                for side in (range(n - 1, -1, -1), range(n + 1, self.listed))
            )
            fit = [place for place in places if (after or 0) <= place[0] < (before or self.reading.end)]
            if fit or len(places) == 1:
                self.asked(n, *(fit or places)[0])

    def asked(self, n: int, a: int, b: int, mark: int = 0) -> None:
        """A question whether a piece of the text cites an entry, unless a citation there has its source, or, of a
        raised number, where it stands (`mark`): the word before it may be a link to an address."""
        there = [one for one in self.cites if one["at"][0] < b and max(a, mark) < one["at"][1]]
        for one in there:
            if not one["found"]:
                one.update(found=[n], unsure=True)
        k = next((k for k, phrase in enumerate(self.phrases) if phrase["at"][0] <= a < phrase["at"][1]), None)
        if not there and k is not None:
            self.phrases[k]["cites"].append(len(self.cites))
            self.cites.append(
                {
                    "span": [a, b],
                    "written": " ".join(self.text[a:b].split()),
                    "how": "second look",
                    "phrase": k,
                    "page": "",
                    "found": [n],
                    "unsure": True,
                    "at": [a, b],
                }
            )

    def at_part(self, start: int) -> None:
        """The list that this place of the text goes by: a list stands after its text, so it is the next one; a number
        or a name that it does not have is looked for in the others."""
        if self.parts:
            part = next((p for p in self.parts if p[0] > start), self.parts[-1])
            self.near = part[2]
            self.labels = {
                **{label: n for _, labels, _ in reversed(self.parts) for label, n in labels.items()},
                **part[1],
            }

    def lines(self) -> list[tuple[int, str]]:
        out, at = [], 0
        for line in self.text[: self.reading.end].split("\n"):
            out.append((at, line))
            at += len(line) + 1
        return out

    # ---- the list of references --------------------------------------------------------------------------------

    def source(self, text: str, **more) -> int:
        """A source that no list holds, by its number; one described before in the same words is the same source."""
        text = " ".join(text.split())
        for n, one in enumerate(self.sources[self.listed :], self.listed):
            if one["text"] == text:
                one.update(more)
                return n
        self.sources.append({"text": text, "label": "", "listed": False, "ids": identifiers(text), **more})
        return len(self.sources) - 1

    def lists(self) -> None:
        """The entries of the list of references: what follows its heading, what a reference manager marked as its list,
        or, without either, a run of numbered entries at the end of the text. A manuscript that was put together with
        its supplement, or a thesis, has several lists. Notes at the end are found as well."""
        lines = self.lines()
        firsts = self.first_lines_of_lists(lines)
        for first in firsts:
            self.one_list(lines, first, len(firsts) == 1)
        if firsts and not self.parts:
            self.one_list(lines, firsts[-1], True)
        first = firsts[0] if firsts else None

        def near(i):
            return takewhile(lambda one: not HEADING.match(one[1]), lines[i + 1 : i + 4])

        notes = next(
            (i for i, (_, line) in enumerate(lines) if NOTES.match(line) and any(ENTRY.match(l) for _, l in near(i))),
            None,
        )
        if notes is not None:
            stop = next(
                (
                    i
                    for i in range(notes + 1, len(lines))
                    if HEADING.match(lines[i][1]) or (first is not None and i >= first)
                ),
                len(lines),
            )
            label = ""
            for start, line in lines[notes + 1 : stop]:
                entry = ENTRY.match(line)
                if entry:
                    label = entry[1] or entry[2]
                    self.ends[label] = (start + entry.start(3), start + len(line))
            self.theirs.append((lines[notes][0], lines[stop][0] if stop < len(lines) else self.reading.end + 1))

    def one_list(self, lines: list[tuple[int, str]], first: int, only: bool) -> None:
        """The entries from a line on, up to the next heading, a figure or the text again. One of several lists has to
        look like one, or its heading was a line of the contents, or the name of a section."""
        sources: list[dict] = []
        labels: dict[str, int] = {}
        current: dict | None = None  # the entry that the next line may go on with
        following, numbered, empty, last = 1, 0, True, first
        for i in range(first, len(lines)):
            start, line = lines[i]
            entry, label, unmarked = ENTRY.match(line), LABELLED.match(line), bare(line, following)
            if not line.strip():
                current, empty = None, True
                continue
            if entry or unmarked or label:
                name, body = (entry[1] or entry[2], entry[3]) if entry else (unmarked or label).groups()
                following = following + 1 if unmarked else 0 if following == 1 else following
                numbered += 1
            elif (
                HEADING.match(line)
                or sources
                and LEGEND.match(line)
                or empty
                and len(sources) >= 3
                and (numbered >= 3 or not (AUTHOR.match(line) or DATED.match(line) or YEAR.search(line[:120])))
            ):
                break  # figures, tables and appendices after the list are the text again
            elif DATED.match(line) or (
                not numbered
                and not (current and line[:1].isspace())
                and any(says.search(line) for says in (YEAR, URL, NUMBERED, UNDATED))
            ):
                name, body = "", re.sub(r"^\s*[-*\u2022]\s+", "", line)
            else:
                if current:
                    current["text"] += " " + line.strip()
                    current["at"][1], last = start + len(line), i
                continue
            empty, last = False, i
            current = {
                "text": body.strip(),
                "label": name,
                "at": [start + line.index(body), start + len(line)],
                "listed": True,
                "ids": {},
            }
            if name and name.lower() not in labels:  # what begins again with [1] is no part of the list
                labels[name.lower()] = len(self.sources) + len(sources)
            sources.append(current)
        for before, one in zip(sources, sources[1:]):
            one["text"] = with_names(one["text"], before["text"])
        good = sum(
            bool(one["label"] or AUTHOR.match(one["text"]))
            and any(says.search(one["text"]) for says in (YEAR, URL, NUMBERED, UNDATED))
            for one in sources
        )
        if not sources or not only and good < max(3, 0.6 * len(sources)):
            return
        self.parts.append((lines[last][0] + 1, labels, range(len(self.sources), len(self.sources) + len(sources))))
        self.sources += sources
        self.found_list = True
        end = lines[last][0] + len(lines[last][1])
        heading = lines[first - 1][0] if first and HEADING.match(lines[first - 1][1]) else lines[first][0]
        self.theirs.append((heading, end + 1))
        addresses = [link for link in self.reading.links if isinstance(link[2], str) and heading <= link[0] <= end]
        for one in sources:
            a, b = one["at"]
            hidden = [what for s, e, what in addresses if s < b and a < e]  # an address behind the words of an entry
            said, behind = identifiers(one["text"]), next(filter(None, map(identifiers, hidden)), {})
            # the text may have cut it
            one["ids"] = {
                **behind,
                **{kind: number for kind, number in said.items() if not behind.get(kind, "").startswith(number)},
            }
            if not one["ids"] and not URL.search(one["text"]) and hidden and "scholar.google" not in hidden[0]:
                one["address"] = hidden[0]
            self.known.append(Source(one["text"]))

    def first_lines_of_lists(self, lines: list[tuple[int, str]]) -> list[int]:
        if self.reading.listed:
            return [i for i, (start, line) in enumerate(lines) if start + len(line) > self.reading.listed[0]][:1]
        headings = [
            i + 1
            for i, (_, line) in enumerate(lines)
            if HEADING.match(line) and any(l.strip() for _, l in lines[i + 1 :])
        ]
        if headings:
            return headings
        best, run, last, other = None, [], 0, 0  # a list without a heading: [1], [2], [3], most of them with a year
        for i, (_, line) in enumerate(lines):
            entry = ENTRY.match(line) or BARE.match(line)
            number = int(next(g for g in entry.groups() if g and g.isdecimal())) if entry else 0
            if number == 1:
                run, last, other = [i], 1, 0
            elif run and 0 < number - last <= 1 + 2 * (len(run) >= 5):  # a number may be read badly
                run, last, other = [*run, i], number, 0
            elif line.strip() and run and not line[:1].isspace():
                other += 1
                run = run if len(run) >= 5 and other <= 2 else []
            if len(run) >= 3 and 2 * sum(bool(YEAR.search(lines[k][1]) or URL.search(lines[k][1])) for k in run) >= len(
                run
            ):
                best = run[0]
        return [] if best is None else [best]

    def led_to(self, what: tuple) -> int | None:
        """The entry to which a link of a PDF leads: the nearest one under the place, in its column. A line of the
        contents leads to the heading of the list, and to no entry."""
        page, x, y = what
        best = None
        for heading in self.headings:
            if (
                heading[0] == page
                and y is not None
                and 0 <= heading[4] - 0.22 * (heading[4] - heading[2]) - y < 1.6 * (heading[4] - heading[2])
            ):
                return None
        for n, one in enumerate(self.sources):
            place = (
                next((self.reading.places[i] for i in self.reading.at[one["at"][0] : one["at"][1]] if i >= 0), None)
                if one.get("at")
                else None
            )
            # its number stands to the left of it
            if place and place[0] == page and (x is None or abs(place[1] - x) < 0.2):
                high = place[4] - place[2]
                # its line's foot, without the tails of letters
                under = place[4] - 0.22 * high - (y if y is not None else 0.0)
                if under > 0.25 * high and (best is None or under < best[0]):
                    best = (under, n)
        return best[1] if best and best[0] < 0.08 else None

    def how_numbered(self) -> str:
        """How the text writes the numbers of its sources: in square brackets, in round ones, raised, or raised once and
        glued to the word since; the form with the most marks that name entries of the list. Raised ones that count
        through half of the list, each new one a step further, go before square ones that do not: those are arrays,
        "[[3, 3], [3, 2]]"."""

        def named(digits):
            return all(str(n) in self.labels for n in numbers_of(digits))

        body = "".join(line + "\n" for start, line in self.lines() if not any(a <= start < b for a, b in self.theirs))
        raised = {a for a, _ in self.reading.raised}
        marks = [
            m
            for m in re.finditer(
                r"\[(" + NUMBER + r"(?:(?:" + DASH + r"|\s*[,;]\s*)" + NUMBER + r")*)\]", self.text[: self.reading.end]
            )
            if not any(a <= m.start() < b for a, b in self.theirs)
        ]
        above, square = ([m[1] for m in marks if (m.start() in raised) is up and named(m[1])] for up in (True, False))
        if counted(above) >= max(3, 0.5 * len(self.labels)) and counted(square) < 3:
            square = []
        counts = {
            "square": len(square),
            "raised": len(above),
            "round": sum(
                named(m[1])
                for m in ROUND.finditer(body)
                if not m[1].isdecimal() or re.match(r"\s*(?:[.,;:]|$)", body[m.end() : m.end() + 9])
            ),
            "glued": 0 if self.reading.at or raised else sum(named(m[1] or m[2]) for m in GLUED.finditer(body)),
        }
        apart = re.findall(r"(?<![\w)\]])\[(\d[\d,;\s\u2013-]*)\]", body)  # and not glued to a word, as in a program
        # sources are counted from one
        self.squares = len(apart) if {1, 2} <= {n for one in apart for n in numbers_of(one)} else 0
        best = max(counts, key=counts.get)
        return best if counts[best] else "square"

    # ---- a paragraph ---------------------------------------------------------------------------------------------

    def paragraph(self, start: int, line: str) -> None:
        """The citations of a paragraph, and its sentences with the citations of each."""
        found = self.citations(start, start + len(line))
        masked = list(line)
        for one in found:
            a, b = one["span"][0] - start, one["span"][1] - start
            masked[a:b] = ("N" if one["how"] in ("named", "address", "title") and not one.get("closed") else CITED) * (
                b - a
            )
        first = len(self.phrases)
        row = self.reading.rows.get(start)
        for a, b in [(0, len(line))] if row and line.strip() else sentence_spans("".join(masked)):
            if len(re.findall(r"[^\W\d_]+", line[a:b])) >= MIN_WORDS or any(
                start + a <= one["span"][0] < start + b for one in found
            ):
                self.phrases.append({"at": [start + a, start + b], "cites": [], **({"head": row[1]} if row else {})})
        for one in found:
            n = next(
                (
                    n
                    for n in range(first, len(self.phrases))
                    if self.phrases[n]["at"][0] <= one["span"][0] < self.phrases[n]["at"][1]
                ),
                len(self.phrases) - 1,
            )
            if n < 0:
                continue
            phrase = self.phrases[n]
            for item in one["items"]:
                if len(item["found"]) == 1 and any(self.cites[c]["found"] == item["found"] for c in phrase["cites"]):
                    continue  # the same source, named twice in one phrase
                phrase["cites"].append(len(self.cites))
                self.cites.append(
                    {
                        "span": list(one["span"]),
                        "written": " ".join(self.text[slice(*one["span"])].split()),
                        "how": one["how"],
                        "phrase": n,
                        "page": "",
                        **item,
                        "at": list(item.get("at") or one["span"]),
                    }
                )

    def citations(self, start: int, end: int, note: bool = False) -> list[dict]:
        """The citations between two places of the text, in their order: {"span", "how", "items"}, an item for each
        source meant: {"found": numbers of sources, "at", "page"}."""
        out: list[dict] = []

        def free(a, b):
            return not any(a < o["span"][1] and o["span"][0] < b for o in out)

        def add(a: int, b: int, how: str, items: list[dict], **more) -> None:
            if items:
                out.append({"span": (a, b), "how": how, "items": items, **more})

        for a, b, what in self.reading.links:  # what a reference manager wrote
            if start <= a < end and isinstance(what, list) and free(a, b):
                add(
                    a,
                    b,
                    "field",
                    [{"found": [self.of_field(one)], "page": one.get("page", "")} for one in what],
                    closed=True,
                )
        if not note:
            for a, b, k in self.reading.marks:
                # in a PDF a raised number may be the list's as well as a footnote's; in a DOCX the file itself tells
                # them apart
                if (
                    start <= a < end
                    and free(a, b)
                    and not (self.reading.pages and self.style == "raised" and self.text[a + 1 : b - 1] in self.labels)
                ):
                    s, e, *_ = self.reading.notes[k]
                    add(
                        a,
                        b,
                        "note",
                        [{**item, "at": (a, b), "note": [s, e]} for item in self.note(k, s, e)],
                        closed=True,
                    )
        for m in GROUP.finditer(self.text, start, end):
            if free(*m.span()):
                before = len(out)
                for one, sure in self.inside(m):
                    count = len(out)
                    self.group(one, start, note, add)
                    for item in [item for more in out[count:] for item in more["items"] if not sure]:
                        item["unsure"] = True
                if len(out) == before:
                    self.group(m, start, note, add)
        if self.style == "glued":
            for m in GLUED.finditer(self.text, start, end):
                digits = m[1] or m[2]
                if free(*m.span()) and all(str(n) in self.labels for n in numbers_of(digits)):
                    at = m.span(1 if m[1] else 2)
                    add(*at, "number", self.numbers(digits, at[0]), closed=True)
        for m in PROSE.finditer(self.text, start, end):
            if free(*m.span()) and (self.labels or self.found_list):
                add(*m.span(), "number", self.numbers(m[1], m.start(1)), closed=True)
        for m in sorted(
            [*URL.finditer(self.text, start, end), *NUMBERED.finditer(self.text, start, end)], key=lambda m: m.start()
        ):
            address = trimmed(m.group())
            if free(m.start(), m.start() + len(address)) and not self.is_no_source(address, m.start()):
                add(m.start(), m.start() + len(address), "address", [{"found": [self.at_address(address)]}])
        for a, b, what in self.reading.links:  # an address behind the words
            if (
                start <= a < end
                and isinstance(what, str)
                and free(a, b)
                and self.text[a:b].strip()
                and not self.is_no_source(what, a)
            ):
                add(a, b, "address", [{"found": [self.at_address(what)]}])
        # "Smith and Lee 2018", "Smith's 2020 trial": only what the list has
        for m in YEAR.finditer(self.text, start, end):
            names = self.names_before(m.start(), start) if free(*m.span()) else []
            if (
                len(names) == 1
                and names[0][0] in self.words_and_names
                and not re.search(ET_AL, self.text[names[0][2] : m.start()])
            ):
                continue  # "Will 2018 be better", "In May 2016"
            if names and not re.search(r"[(\[]", self.text[names[-1][2] : m.start()]):
                item = self.by_name(names, m[1], m[2] or "")
                if item["found"] and free(item["from"], m.end()):
                    add(item["from"], m.end(), "named", [item])
        for m in QUOTED.finditer(self.text, start, end):
            if free(*m.span()):
                found = self.by_title(m, start)
                near = [o for o in out if o["span"][0] - m.end() < 60 and m.start() - o["span"][1] < 60]
                if found is not None and not any(item["found"] == [found] for o in near for item in o["items"]):
                    add(*m.span(), "title", [{"found": [found]}])
        for a, b, n in self.links:  # a link to an entry where the text was not seen to cite
            if start <= a < end and free(a, b):
                before, after = self.text.rfind("[", max(start, a - 40), a), self.text.find("]", b, min(end, b + 40))
                if before < 0 or after < 0 or "]" in self.text[before:a] or not free(before, after + 1):
                    before, after = a, b - 1
                add(before, after + 1, "link", [{"found": [n], "at": (a, b)}], closed=before != a)
        out.sort(key=lambda one: one["span"])
        for one, two in reversed(list(zip(out, out[1:]))):  # "[7]-[9]" is a range as well
            if one["how"] == two["how"] == "number" and re.fullmatch(DASH, self.text[one["span"][1] : two["span"][0]]):
                first, last = (
                    int(re.findall(r"\d+", self.text[slice(*it["span"])])[k]) for it, k in ((one, -1), (two, 0))
                )
                if 0 < last - first <= 60:
                    between = [
                        {
                            "found": [self.labels[str(n)]] if str(n) in self.labels else [],
                            "at": (one["span"][0], two["span"][1]),
                        }
                        for n in range(first + 1, last)
                    ]
                    one.update(items=[*one["items"], *between, *two["items"]], span=(one["span"][0], two["span"][1]))
                    out.remove(two)
        for one in out:  # in the order of the text, for "ibid."
            for item in one["items"]:
                if item["found"] == "ibid":
                    item["found"] = self.last or []
                if len(item["found"]) == 1:
                    self.last = item["found"]
        return out

    # ---- what stands in brackets -----------------------------------------------------------------------------------

    def inside(self, m: re.Match) -> list[tuple[re.Match, bool]]:
        """The square brackets inside a pair of brackets that may hold numbers of sources, "(see, e.g., [3])", "[e.g.
        [3], [4]]", and whether they surely do. The brackets of a call or of an array hold none, "f(x, pts[1])", "[[1,
        2], [3, 4]]"; nor does an index in a text whose numbers stand apart from the word before them, "(x[1])", though
        of "(a tiller[1])" the person is asked."""

        def glued(at):
            return at > 0 and re.match(r"[\w)\]]", self.text[at - 1])

        beside = re.sub(r"\[.*?\]", " ", m[1] or m[2])
        prose = bool(LEADS.match(beside) or re.search(ET_AL, beside))
        if not self.labels or not prose and (glued(m.start()) or m[1] and not re.search(r"[^\W\d_]{3}", beside)):
            return []
        found = [
            (one, self.style == "raised" or not self.squares or prose or not glued(one.start()))
            for one in SQUARE.finditer(self.text, *m.span(1 if m[1] else 2))
        ]
        return [
            (one, sure)
            for one, sure in found
            if sure or re.search(r"[^\W\d_]{4}$", self.text[max(0, one.start() - 9) : one.start()])
        ]

    def group(self, m: re.Match, start: int, note: bool, add) -> None:
        """A pair of brackets: numbers, labels, authors and years, a source described, or nothing of the kind."""
        square = m[1] is not None
        inner, at = (m[1], m.start(1)) if square else (m[2], m.start(2))
        raised = any(a == m.start() for a, _ in self.reading.raised)
        lead = LEADS.match(inner)
        said = inner[lead.end() :] if lead else inner
        said, shift = FIRST_PRINT.sub(lambda year: " " * len(year[0]), said), at + (lead.end() if lead else 0)
        if re.fullmatch(r"[\s?]*\?[\s?]*|(?:author|citation|ref(?:erence)?)\?", inner.strip(), re.I):
            add(*m.span(), "unknown", [{"found": []}], closed=True)  # LaTeX writes "[?]" for a source it does not know
            return
        if inner.strip().lower() in self.labels and not inner.strip().isdecimal():
            add(
                *m.span(),
                "label",
                [{"found": self.checked([self.labels[inner.strip().lower()]], *m.span())}],
                closed=True,
            )
            return
        items = self.numbers(said, shift)
        first = (
            re.match("(" + NUMBER + r")\s*[,;(]\D*[^\W\d_]{3}\D*$", said)
            if items is None and square and self.style == "square"
            else None
        )
        if first and first[1] in self.labels:
            items = [{"found": [self.labels[first[1]]], "unsure": True}]  # "[3, which nobody has read since]"
        if items is not None and (
            raised and self.is_label(*m.span(), start) or square and not raised and not self.meant(said, m.start())
        ):
            return
        if items is not None:
            label = inner.strip()
            if (
                raised
                and not note
                and any(a == m.start() for a, *_ in self.reading.marks)
                and not (self.style == "raised" and label in self.labels)
            ):
                return  # the mark of a footnote that cites nothing
            if (
                (raised or square)
                and not note
                and not (self.style == "raised" and self.labels)
                and (raised or not self.labels)
                and label in self.ends
            ):
                add(
                    *m.span(),
                    "note",
                    [
                        {**item, "at": m.span(), "note": list(self.ends[label])}
                        for item in self.note(label, *self.ends[label])
                    ],
                    closed=True,
                )
            # the mark of a note that is not there, or of an address
            elif raised and (self.style != "raised" or not self.labels):
                if not self.labels and (self.reading.notes or self.ends or self.found_list):
                    add(*m.span(), "number", items, closed=True)
            elif square and not self.labels and self.found_list and self.squares < 5:
                return  # an interval, in a text that cites by author and year
            elif (
                square
                or (lead and re.search("ref", lead.group(), re.I))
                or (
                    self.style == "round"
                    and any(item["found"] for item in items)
                    and m.start() not in self.counting(start)
                )
            ):
                add(*m.span(), "number", items, closed=True)
            return
        if square:
            parts = [(p.group().strip(), shift + p.start()) for p in re.finditer(r"[^,;]+", said)]
            lettered = any(not label.isdecimal() for label in self.labels)
            named = [
                (self.labels.get(p.lower()), p, a)
                for p, a in parts
                if lettered and (p.lower() in self.labels or LABEL.fullmatch(p))
            ]
            if named and named[0][1] == parts[0][0]:
                places = [re.search(PLACE, p, re.I) for p, _ in parts]
                page = next((f["page"] or "" for f in places if f), "")
                add(
                    *m.span(),
                    "label",
                    [
                        {
                            "found": self.checked([n] if n is not None else [], a, a + len(p)),
                            "at": (a, a + len(p)),
                            "page": page,
                        }
                        for n, p, a in named
                    ],
                    closed=True,
                )
                return
        if IBID.match(inner):
            place = re.search(PLACE, inner, re.I)
            add(*m.span(), "ibid", [{"found": "ibid", "page": (place["page"] or "") if place else ""}], closed=True)
            return
        if URL.fullmatch(said.strip()) or NUMBERED.fullmatch(said.strip()):
            return  # read as an address
        if YEAR.match(said.lstrip()) and not lead:  # "Smith et al. (2020, p. 15)"
            names, year = self.names_before(m.start(), start), YEAR.match(said.lstrip())
            if not names and PART.match(said.lstrip(), year.end()):  # "(2017, Section 5.2)", the name a sentence back
                fit = [
                    n
                    for n, one in enumerate(self.known)
                    if (one.year == year[1] if one.year else any(y == year[1] for y, _ in one.years))
                ]
                add(*m.span(), "named", [{"found": fit if len(fit) < 9 else [], "unsure": True}], closed=True)
            if names and not re.search(
                r"[^\s'\u2019s]", SHORT.sub("", re.sub(ET_AL, "", self.text[names[-1][2] : m.start()]).rstrip())
            ):
                first, *others = PIECES.finditer(said)
                items = self.years(names, first.group(), shift)
                if any(item["found"] for item in items) or (
                    re.fullmatch(r"[\s\w,.\u2013:-]*", first.group())
                    and not PERIOD.match(said.lstrip(), year.end())
                    and self.by_authors(self.text[names[0][1] : m.start()])
                ):
                    # "Smith (2018; see also Lee, 2020)"
                    items += [item for one in others for item in self.part(one.group(), shift + one.start())]
                    add(items[0].get("from", names[0][1]), m.end(), "named", items)
            return
        if (
            (mark := UNDATED.match(inner.lstrip()))
            and (names := self.names_before(m.start(), start))
            and not self.text[names[-1][2] : m.start()].strip()
        ):
            items = self.undated(names, mark[0], "", (names[0][1], m.end()))  # "Smith (in press)", "Inc. (n.d.-a)"
            if items[0]["found"]:
                add(names[0][1], m.end(), "named", items)
                return
        items = []
        for part in PIECES.finditer(said):
            items += self.part(part.group(), shift + part.start())
        add(*m.span(), "named", items, closed=True)

    def is_label(self, a: int, b: int, start: int) -> bool:
        """Whether a raised number is no source's: it stands before its text, as the number of an address does, or
        behind a name in the line of the authors, which may hold no more than the last one's family name. Where the text
        has begun, such a line is a cell of a table or a point of a list, "Deep Policy Gradient [9]", unless it names
        three people or more."""
        before, line = self.text[start:a], self.text[start:].split("\n", 1)[0]
        if not before.strip() or before[-1].isspace() and self.text[b : b + 1].isalpha():
            return True
        if (
            start in self.reading.rows
            or start > self.begins
            and sum(start <= s < start + len(line) for s, _ in self.reading.raised) < 3
        ):
            return False
        words = re.findall(r"[^\W\d_][\w'\u2019-]*", re.sub(r"\[[^\]]*\]", " ", line))
        return len(words) > (start > self.begins) and sum(
            w[0].islower() and w not in AND | PARTICLES for w in words
        ) < 0.1 * len(words)

    def meant(self, said: str, start: int) -> bool:
        """Whether a number in square brackets may be a source's, and not a piece of a program, of a formula or of a
        finding: "state[748]", "C[, 2]", "[0, 1]", "95% CI [2, 9]"."""
        most = max((int(label) for label in self.labels if label.isdecimal()), default=0)
        glued = start > 0 and (self.text[start - 1].isalnum() or self.text[start - 1] in "_)]")
        return (
            said.strip()[:1].isdecimal()
            and not INTERVAL.search(self.text[max(0, start - 40) : start])
            and (bool(most) or not (glued and self.found_list))
            and (not most or all(int(n) <= 3 * most + 50 for n in re.findall(r"\d+", said)[:1]))
        )

    def counting(self, start: int) -> set[int]:
        """Where the paragraph that begins at `start` counts things in round brackets: "(1) to ask and (2) to tell"
        cites nothing. Numbers inside a clause, from one on, each one more than the last."""
        line = self.text[start:].split("\n", 1)[0]
        inside = [m for m in re.finditer(r"\((\d{1,2})\)(?!\s*(?:[.,;:]|$))", line)]
        return (
            {start + m.start() for m in inside}
            if len(inside) > 1 and [int(m[1]) for m in inside] == list(range(1, len(inside) + 1))
            else set()
        )

    def by_authors(self, names: str) -> bool:
        """Whether names with a year that fit no entry are a citation all the same: in a text that cites by author and
        year, or where the names say so ("et al.", "and")."""
        return bool(re.search(ET_AL + r"|&|\band\b|\sи\s", names)) if self.labels else True

    def part(self, part: str, at: int) -> list[dict]:
        """One of the sources in a pair of brackets: "Smith and Lee, 2018, 2020a", "Smith, in press", "Inc., n.d.-a", or
        a source described in full. There may be more: "the store (Smith, n.d.) or the shop (Lee, 2018)"."""
        marks = sorted([*YEAR.finditer(part), *UNDATED.finditer(part)], key=lambda m: m.start())
        out, looks, stop, last = [], False, 0, []
        for i, year in enumerate(marks):
            if year.start() < stop:
                continue
            between = part[stop : year.start()]
            # "Smith, n.d., 2018"
            names = names_before(part, year.start(), stop, self.words_and_names) or (
                [] if between.strip(" ,") else last
            )
            if year.re is UNDATED:
                # "Smith, submitted, 2018" has its year
                if year[0][:2] == "n." or not YEAR.match(part[year.end() :].lstrip(" ,")):
                    out += self.undated(
                        names, year[0], between, (at + (names[0][1] if names else stop), at + year.end())
                    )
                    looks = looks or bool(out)
                stop, last = year.end(), names
                continue
            # "(May 2016)" is a date
            if not names or names[-1][0].lower() in MONTHS and not re.search(",", part[names[-1][2] : year.start()]):
                continue
            said = part[names[0][1] : year.start()]
            looks = looks or bool(re.search(r",|&|\band\b|\sи\s|" + ET_AL, said)) or bool(year[2])
            until = next(
                (
                    found[0][1]
                    for y in marks[i + 1 :]
                    if (found := names_before(part, y.start(), year.end(), self.words_and_names))
                ),
                len(part),
            )
            items = self.years(
                [(name, at + a, at + b) for name, a, b in names], part[year.start() : until], at + year.start()
            )
            items[0]["at"] = (items[0].get("from", at + names[0][1]), items[0]["at"][1])
            out += items
            stop = until
        years = [m for m in marks if m.re is YEAR]
        if any(item["found"] for item in out):
            return out
        # "The tables development team, 2019, 2020"; "Riddle of 2004, 2005"
        for said in {part[: year.start()]: 0 for year in years[:1] + years[-1:]}:
            if fits := [
                (fit, year)
                for year in years
                if year.start() >= len(said) and (fit := self.word_for_word(said, year[1], year[2] or ""))
            ]:
                return [
                    {"found": fit, "at": (at + (n and year.start()), at + year.end())}
                    for n, (fit, year) in enumerate(fits)
                ]
        if describes(part):
            return [{"found": [self.source(part)], "at": (at, at + len(part))}]
        return out if looks or self.names_without_commas() else []

    def undated(self, names: list[tuple], mark: str, said: str, at: tuple[int, int]) -> list[dict]:
        """A work without a year, "Smith, in press", "Inc., n.d.-a": the entries without one of these names, or that
        begin with these words, and of several the one with this mark. "n.d." with no name before it means "not
        determined"."""
        fit = [
            n for n, one in enumerate(self.known) if names and UNDATED.search(one.text) and one.begins_with(names[0][0])
        ] or self.word_for_word(said.rsplit("(", 1)[-1])
        fit = [n for n in fit if mark in self.known[n].text] or fit
        return (
            [{"found": fit, "at": at}]
            if fit or names or mark[:2] == "n." and re.search("[" + UP + r"].*,\s*$", said)
            else []
        )

    def word_for_word(self, said: str, year: str = "", letter: str = "") -> list[int]:
        """The entries that begin with these very words and have this year, or none: "The pandas development team,
        2020", "pysam, 2018b"."""
        said = in_words(said)
        fit = [
            n
            for n, one in enumerate(self.known)
            if len(said) > (3 if year else 2)
            and f"{one.said} ".startswith(f"{said} ")
            and (any(y == year for y, _ in one.years) if year else UNDATED.search(one.text))
        ]
        return [n for n in fit if (year, letter) in self.known[n].years] or fit

    def names_without_commas(self) -> bool:
        """Whether this text has cited "(Smith 2020)" before, a name and a year with nothing between: then another such
        pair that fits no entry is a citation as well, not "(Windows 2010)"."""
        return (
            sum(
                1
                for c in self.cites
                if c["how"] == "named" and c["found"] and re.search(r"\([^,;]*\w \d{4}[a-z]?\)$", c["written"])
            )
            >= 2
        )

    def years(self, names: list[tuple], said: str, at: int) -> list[dict]:
        """What follows the names: "2020", "2018, 2020a", "2018; 2020a", "2020a, b", "2020a-c", "2020, p. 15", "2020:
        15"."""
        first = next(YEAR.finditer(said))
        year, stop = first[1], first.end()
        out = [{**self.by_name(names, year, first[2] or ""), "at": (at + first.start(), at + first.end())}]
        last = first[2]
        while True:
            letter = (
                re.compile(
                    r"(?:\s*,\s*(?:and\s+|&\s*)?|\s+(?:and|&|и)\s+|(?P<to>\s?[\u2013-]\s?))(?P<one>[a-h])(?![\w.])"
                ).match(said, stop)
                if last
                else None
            )
            other = re.compile(r"[\s,;/]+(?:and\s+|&\s*|и\s+)?((?:1[6-9]|20)\d\d)([a-z](?![a-z]))?(?![\d/])").match(
                said, stop
            )
            if letter and letter["one"] > last:
                for one in map(chr, range(ord(last) + 1, ord(letter["one"]) + 1)) if letter["to"] else letter["one"]:
                    out.append({**self.by_name(names, year, one), "at": (at + letter.start("one"), at + letter.end())})
                last, stop = letter["one"], letter.end()
            elif other:
                year, last, stop = other[1], other[2], other.end()
                out.append({**self.by_name(names, year, last or ""), "at": (at + other.start(1), at + stop)})
            else:
                break
        place = re.search(PLACE + r"|^\s*,\s*(?P<plain>\d{1,4}(?:" + DASH + r"\d{1,4})?)(?!\w)", said[stop:], re.I)
        if place:
            out[-1]["page"] = place["page"] or place["plain"] or ""
        for item in out:  # a link in the file says which of two entries it is
            sure = self.checked([] if item.get("unsure") else item["found"], *item["at"])
            if len(sure) == 1:
                item["found"] = sure
                item.pop("unsure", None)
        return out

    def checked(self, found: list[int], a: int, b: int) -> list[int]:
        """What was found by the text, made exact by a link of the file that stands on it: where the text leaves a
        choice or found nothing, the link decides; where the text is plain, it stands."""
        to = {n for s, e, n in self.links if s < b and a < e}
        if len(found) != 1 and len(to) == 1:
            return list(to)
        return found

    def numbers(self, said: str, at: int) -> list[dict] | None:
        """The numbered sources of "12", "1, 3", "7-9", "12, p. 45", "3, Theorem 2.1" or "1, see also 2"; None for
        anything else."""
        out: list[dict] = []
        for m in IN_NUMBERS.finditer(said):
            if m["other"]:
                return None
            if m["place"]:
                if not out:
                    return None
                out[-1]["page"] = m["page"] or ""
            elif m["number"] or m["range"]:
                ends = [int(n) for n in re.findall(r"\d+", m.group())]
                span = (at + m.start(), at + m.end())
                if (len(ends) == 2 and not 0 < ends[1] - ends[0] <= 60) or (0 in ends and "0" not in self.labels):
                    return None  # an interval
                for n in range(ends[0], ends[-1] + 1):
                    listed = self.labels.get(str(n))
                    out.append(
                        {
                            "found": self.checked([listed] if listed is not None else [], *span)
                            if len(ends) == 1
                            else [listed]
                            if listed is not None
                            else [],
                            "at": span,
                        }
                    )
        return out or None

    # ---- which source --------------------------------------------------------------------------------------------

    def by_name(self, names: list[tuple], year: str, letter: str) -> dict:
        """The entries that names and a year may mean, all that fit, and where the names begin. The first name begins
        the entry and the others stand in it; a letter after the year must be the entry's own, or the person looks.
        Words that only led into the names go one by one."""
        for skip in range(len(names)):
            want = [name for name, _, _ in names[skip:]]
            fit = [
                n
                for n, one in enumerate(self.known)
                if any(y == year for y, _ in one.years)
                and one.begins_with(want[0])
                and all(one.holds(name) for name in want[1:4])
            ]
            if len(fit) > 1:
                fit = [n for n in fit if self.known[n].year in ("", year)] or fit
                # "Status of Cases in Oslo", and not "Oslo in 2020"
                fit = [n for n in fit if " " in want[0] and self.known[n].text.startswith(want[0])] or fit
            fit = [n for n in fit if n in self.near] or fit  # its own list goes before the others
            exact = [n for n in fit if (year, letter) in self.known[n].years]
            if fit:
                return {
                    "found": exact or fit,
                    "from": names[skip][1],
                    **({"unsure": True} if letter and not exact else {}),
                }
        return {"found": []}

    def by_title(self, m: re.Match, start: int) -> int | None:
        """A title in quotation marks: of an entry of the list, or of a source that the text calls a paper, a book and
        the like; anything else in quotation marks is the manuscript's own and is left alone."""
        title = " ".join(re.findall(r"\w+", plainly(m[1])))
        if len(title.split()) < 3:
            return None
        for n, one in enumerate(self.known):
            if f" {title} " in " " + " ".join(re.findall(r"\w+", plainly(one.text))) + " ":
                return n
        if (
            len(title.split()) >= 4
            and m[1][:1].isupper()
            and A_WORK.search(self.text[max(start, m.start() - 60) : m.start()])
        ):
            return self.source(m[1].rstrip(",."), titled=True)
        return None

    def is_no_source(self, address: str, at: int) -> bool:
        """Whether an address is that of a person, of a licence or of nothing yet, or that of the manuscript itself:
        journals print it on the first page, behind the title, on a line of its own, beside the copyright, or after how
        the paper is to be cited."""
        if NO_SOURCE.search(address):
            return True
        if not self.reading.pages or self.reading.page_of(at):
            return False
        begin, title = (
            self.text.rfind("\n", 0, at) + 1,
            set(re.findall(r"[^\W\d_]{4,}", self.text.lstrip().split("\n", 1)[0].lower())),
        )
        line = self.text[begin : (self.text.find("\n", at) + 1 or len(self.text) + 1) - 1]
        said = re.findall(r"[^\W\d_]{2,}", line.replace(address, " "))
        return (
            not self.text[:begin].strip()
            or bool(identifiers(address))
            and self.text[at - 1 : at] not in ("(", "[")
            and (len(said) < 8 or bool(OWN.search(line)) or len(title) > 2 and title <= {word.lower() for word in said})
        )

    def at_address(self, address: str) -> int:
        """The entry with an address or a number, that of a preprint in any of its versions; a source of its own where
        none has it."""
        ids, plain = identifiers(address), lambda text: re.sub(r"(xiv:)\s+", r"\1", text, flags=re.I).lower()
        said = (
            re.compile(re.escape(re.sub(r"(?<=\d)v\d+$", "", plain(address.rstrip("/")))) + r"(?!\d)")
            if NUMBERED.fullmatch(address)
            else None
        )
        for n, one in enumerate(self.sources):
            if (
                any(one["ids"].get(k) == v for k, v in ids.items())
                if ids
                else said.search(plain(one["text"]))
                if said
                else address.rstrip("/") in one["text"]
            ):
                return n
        return self.source(address)

    def of_field(self, one: dict) -> int:
        """A source of a reference manager: the entry of the list with its DOI or its title, or the source as it is."""
        title = " ".join(re.findall(r"\w+", plainly(one["title"])))
        for n, entry in enumerate(self.known):
            if one["doi"] and self.sources[n]["ids"].get("doi") == one["doi"]:
                return n
            if len(title) > 12 and title in " ".join(re.findall(r"\w+", plainly(entry.text))):
                return n
        return self.source(one["text"], managed=True)

    # ---- notes ---------------------------------------------------------------------------------------------------

    def note(self, k, start: int, end: int) -> list[dict]:
        """What a footnote or a note at the end cites; nothing for a remark. "Ibid." means the source of the note
        before."""
        if k in self.of_note:
            return self.of_note[k]
        text = self.text[start:end]
        ibid = IBID.match(text)
        if ibid:
            place = re.search(PLACE + r"|^\s*,\s*(?P<plain>\d{1,4})\b", text[ibid.end() :], re.I)
            found = [{"found": self.last, "page": (place["page"] or place["plain"] or "") if place else ""}]
        else:
            found = [item for one in self.citations(start, end, note=True) for item in one["items"]]
            if not any(item["found"] and item["found"][0] < self.listed for item in found):
                pieces = [p.strip() for p in re.split(r";\s+(?=[" + UP + r"])", text)]
                pieces = pieces if len(pieces) > 1 and all(YEAR.search(p) for p in pieces) else [text.strip()]
                described = [{"found": [self.source(p)]} for p in pieces if describes(p, whole=True)]
                found = described or [item for item in found if item["found"]] or self.shortened(text) or found
        self.of_note[k] = [{key: item[key] for key in ("found", "page", "unsure") if key in item} for item in found]
        if found and len(found[-1]["found"]) == 1:
            self.last = found[-1]["found"]
        return self.of_note[k]

    def shortened(self, text: str) -> list[dict]:
        """A note that names a source of an earlier note again: "Smith, op. cit., p. 5", "Smith, Aspirin, 15"."""
        first = re.match(
            r"\s*(?:see\s+|см\.\s+)?((?:["
            + UP
            + r"]\.\s?){0,3}(?:(?:van|von|de|der|den|di|la)\s+){0,3}["
            + UP
            + r"][\w'\u2019-]+)\s*[,.(]",
            text,
        )
        if not first or len(text) > 150 or YEAR.search(text):
            return []
        before = [
            n
            for n in dict.fromkeys(
                n for items in self.of_note.values() for item in items for n in item["found"] if len(item["found"]) == 1
            )
            if Source(self.sources[n]["text"]).begins_with(first[1])
        ]
        words = {plainly(w) for w in re.findall(r"[^\W\d_]{4,}", text[first.end() :])} - {"cit.", "supra", "note"}
        named = [
            n
            for n in before
            if words and words <= {plainly(w) for w in re.findall(r"[^\W\d_]{4,}", self.sources[n]["text"])}
        ]
        place = re.search(
            PLACE + r"|,\s*(?P<plain>\d{1,4}(?:" + DASH + r"\d{1,4})?)\s*\.?\s*$", text[first.end() - 1 :], re.I
        )
        return (
            [{"found": named or before, "page": (place["page"] or place["plain"] or "") if place else ""}]
            if before
            else []
        )


def numbers_of(group: str) -> list[int]:
    """The numbers of "3, 5" or "7-9"."""
    out: list[int] = []
    for part in re.split(r"[,;]", group):
        ends = [int(n) for n in re.findall(r"\d+", part)]
        out += range(ends[0], ends[1] + 1) if len(ends) == 2 and 0 < ends[1] - ends[0] <= 60 else ends
    return out


def counted(marks: list[str]) -> int:
    """How far the numbers of these marks count from one on, in the order in which they come: 1, 2, 1, 3 to three."""
    last = 0
    for n in (n for mark in marks for n in numbers_of(mark)):
        last += n == last + 1
    return last


def trimmed(address: str) -> str:
    """An address without the punctuation of the sentence around it."""
    while True:
        before = address
        address = address.rstrip(".,;:!?'\"*_\\")
        for opening, closing in ("()", "[]"):
            if address.endswith(closing) and address.count(closing) > address.count(opening):
                address = address[:-1]
        if address == before:
            return address


def parse(reading: Reading) -> dict:
    return Parser(reading).parse()


def state_of(cite: dict) -> str:
    """ "found" for a citation with one source, "unsure" for one that may mean several, "unknown" for one that fits none."""
    return (
        "unknown" if not cite["found"] else "found" if len(cite["found"]) == 1 and not cite.get("unsure") else "unsure"
    )


def claim_of(text: str, parsed: dict, phrase: dict) -> str:
    """A phrase without its citations: the words that are looked for in the source. What the second look found is no
    more than a question, and may hold words of the phrase."""
    a, b = phrase["at"]
    out, at = [], a
    for start, end in sorted(
        {tuple(parsed["cites"][c]["span"]) for c in phrase["cites"] if parsed["cites"][c]["how"] != "second look"}
    ):
        out.append(text[at : max(at, start)])
        at = max(at, min(end, b))
    said = re.sub(r"\s+([.,;:!?])", r"\1", " ".join("".join([*out, text[at:b]]).split()))
    if "head" in phrase:  # of a row the cells that hold words or numbers, after what the head says of them
        return CELLS.join(
            filter(
                None, [phrase["head"], *(cell.strip() for cell in said.split(CELLS.strip()) if re.search(r"\w", cell))]
            )
        )
    return said
