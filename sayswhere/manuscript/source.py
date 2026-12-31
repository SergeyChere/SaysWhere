# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""An entry of the list of references."""

from __future__ import annotations

import re

from ..files import DRAWN, SAME
from ..references import is_paper, people_in, title_at
from .names import acronym, in_words, same_name
from .patterns import (
    AMONG_NAMES,
    AND,
    DATED,
    ENDED,
    INITIALS,
    NUMBERED,
    PARTICLES,
    PLACED,
    QUOTED,
    SIGNED,
    SMALL,
    SPEAKS,
    UNDATED,
    UP,
    URL,
    VOLUME,
    WHEN,
    YEAR,
)


class Source:
    """An entry of the list of references, as a citation by author and year looks for it."""

    def __init__(self, text: str):
        self.text = text
        self.words = [
            (m.group(), text[m.end() : m.end() + 1]) for m in re.finditer(r"[^\W_]['\u2019\w.-]*", text[:600])
        ]
        self.years = {(m[1], m[2] or "") for m in YEAR.finditer(text)}
        self.said = in_words(text[:300])
        first = re.search(r"\(((?:1[6-9]|20)\d\d)[a-z]?\)|[,.;]\s*((?:1[6-9]|20)\d\d)[a-z]?\s*(?:[;.,:)]|$)", text)
        self.year = (first[1] or first[2]) if first else ""

    def called(self) -> list[str]:
        """What a text may call this entry by: its first author's family name, or the whole name of an organisation, a
        site or a book without an author."""
        out: list[str] = []
        for m in re.finditer(r"[^\W\d_][\w'\u2019-]*", self.text[:120]):
            word, after = m.group(), self.text[m.end() : m.end() + 1]
            initial = len(word) == 1 or word.isupper() and len(word) < 3
            if initial and out:
                break
            if not initial and (word[0].isupper() or word.lower() in SMALL):
                out.append(word)
            elif not initial:
                break
            if after in tuple(",;:(") or after == "." and not initial:
                break
        # "Anna B. Smith, Carl Roe": the given name goes first
        until = re.match(r"[^,;:(\"\u201c]{3,60}?(?=[,;(]|\s+(?:and|&)\s)", self.text)
        last = (
            re.findall(r"[" + UP + r"][\w'\u2019-]{2,}", until.group())
            if until and re.search(r"\b[" + UP + r"]\.", until.group())
            else []
        )
        capitals = [word for word in out if word.isupper() and len(word) > 2]
        while len(out) > 1 and out[-1].lower() in SMALL:  # but "Das, S." and "Van, T." are names
            out.pop()
        return list(
            dict.fromkeys(
                name
                for name in (" ".join(out), *last[-1:], *capitals[:1])
                if len(name) > 1 and name.lower() not in ("the", "a", "an", "in")
            )
        )

    def begins_with(self, name: str) -> bool:
        """Whether this name stands first in the entry, or after the given names or their initials."""
        want = [
            w.strip(":;")
            for w in name.split()
            if len(w.strip(".")) > 1 and not re.fullmatch(r"(?:[" + UP + r"]\.?){1,3}", w)
        ] or name.split()
        if name.isupper() and 1 < len(name) < 9 and " " not in name:
            capitals = acronym([w for w, _ in self.words[:12]])
            if capitals.startswith(name.lower()) or f"({name})" in self.text[:300]:
                return True
        for tail in (want, want[-1:], want[:1]):
            for i in range(min(5, len(self.words) - len(tail) + 1)):
                if all(same_name(w, self.words[i + k][0]) for k, w in enumerate(tail)):
                    return True
                word, after = self.words[i]
                if after == "," or not (word[0].isupper() or word.lower() in PARTICLES):
                    break  # the first author's names are over
        return (
            len(want) > 2
            and bool(self.words)
            and self.words[0][0].isupper()
            and self.words[0][0].lower() == acronym(want)
        )

    def holds(self, name: str) -> bool:
        words = [w for w in name.split() if len(w.strip(".")) > 2] or name.split()
        return any(same_name(words[-1], w) or same_name(words[0], w) for w, _ in self.words)


def with_names(entry: str, before: str) -> str:
    """An entry with the names for which a long dash at its beginning stands: those of the entry before, or the first of
    them alone where other names follow it, or where they do not end at a year or a title in quotes. The dash may be a
    line that is drawn, and then the entry begins with the comma behind it, or with "and"."""
    if drawn := DRAWN.match(entry):
        return drawn_names(entry, before, drawn)
    dash = SAME.match(entry)
    end = re.search(YEAR.pattern + r"|(?<![" + UP + r"])\.\s|\(|[\"\u201c]", before[:400]) if dash else None
    if not dash or not end:
        return entry
    names, rest = before[: end.start()].rstrip(" ,;:"), entry[dash.end() :]
    if re.match(r"\s*(?:[,;]\s*(?!\(?\d)|and\b|&)", rest) or set(
        re.findall(r"(?<![\w'\u2019-])[a-z]\w*", names)
    ) - AND - SMALL - {"others", "al", "ed", "eds", "editor", "editors"}:
        names = next(iter(Source(before).called()), "")
    return (names.removesuffix(".") if rest[:1] == "." else names) + rest if names else entry


def drawn_names(entry: str, before: str, drawn: re.Match) -> str:
    """The same for a dash that is no letter: where nobody else is named behind it, it stands for all the authors of the
    entry before, and else each of them for one, "<line>, <line>, and Rachel Goldman"."""
    at = title_at(before)
    people = [one.said for one in people_in(before[: at[0]])[0]] if at else []
    if not people:
        return entry
    alone = f"{people[0]}, {entry[drawn.end() :].lstrip()}"
    behind = title_at(alone)
    if drawn.group()[0] == "," and behind and behind[0] <= len(people[0]) + 2:
        return f"{before[: at[0]].rstrip(' ,;:.')}, {entry[drawn.end() :].lstrip()}"
    said, rest = [], entry
    while len(said) < len(people) and (found := re.match(r"\s*(,(?:\s*and\b)?|and\b)\s*", rest)):
        said.append(people[len(said)] + ("," if found[1][0] == "," else "") + " and" * found[1].endswith("and"))
        rest = rest[found.end() :]
    return " ".join([*said, rest])


def describes(text: str, whole: bool = False) -> bool:
    """Whether a piece of text describes a source well enough to look it up: a year, with a volume and pages, or with an
    author's initials and the words of a title. `whole`: a note, which holds nothing else."""
    if not YEAR.search(text) or len(text) > 600:
        return False
    if VOLUME.search(text) and re.search(r"[^\W\d_]{2,}", text) and names_or_journal(text):
        return True
    rest = INITIALS.sub(" ", text)
    return (
        bool(INITIALS.search(text) or QUOTED.search(text))
        and len(re.findall(r"[^\W\d_]{3,}", rest)) >= (3 if whole else 4)
        and "." in text
    )


def is_reference(text: str) -> bool:
    """Whether an entry may be sent out to look it up. A paragraph of the manuscript that was taken for an entry never
    is: it is long, it speaks in sentences (we, was, which), it cites others in its midst, or has neither a year nor a
    place. A title may speak as well, "Absence of evidence is not evidence of absence", and name a conference in
    brackets: more is let pass of an entry that is signed as entries are and says where it stands, or that begins with
    the names of people and a title."""
    said, signed, (people, title) = re.findall(r"\w+", text.lower()), SIGNED.match(text), beginning(text)
    formed = (
        signed
        and (signed["full"] or PLACED.search(text) or NUMBERED.search(text) or DATED.match(text))
        or people > 1
        or people
        and bool(is_paper(text) or ENDED.search(text))
    )
    inside = re.search(
        r"\((?!"
        + WHEN
        + r")(?:see |e\.g\.,? )?["
        + UP
        + r"][^()]{2,60},? (?:19|20)\d\d[a-z]?(?:[;,][^()]*)?\)(?=.{40})",
        text,
    )
    most = max(4, 0.2 * len(said)) if formed else max(1, 0.05 * len(said))
    return (
        len(text) <= 1200
        and sum(word in SPEAKS for word in said) <= most
        and not (inside and not formed)
        and (
            any(sign.search(text) for sign in (YEAR, UNDATED, VOLUME, URL, NUMBERED))
            or people > 1
            and len(text) <= 600
            and not SPEAKS.intersection(re.findall(r"\w+", title.lower()))
        )
    )


def beginning(text: str) -> tuple[int, str]:
    """How many people an entry names at its beginning, each with a first name or initials and with nothing else said
    there, and the title that stands behind them."""
    at = title_at(text)
    # "Shiny (Chang et al. 2016) is a package"
    names = text[: at[0]] if at and text[: at[0]].count("(") == text[: at[0]].count(")") else ""
    people, more = people_in(names)
    alone = (
        all(one.initials or len(one.words) > 1 for one in people)
        and {word for word in re.findall(r"[^\W\d_]+", names) if word[0].islower()} <= AMONG_NAMES
    )
    title = text[slice(*at)] if at else ""
    # "Lee et al. (2020) have shown that" is none
    return (len(people) + more) * (alone and not title[:1].islower()), title


def names_or_journal(text: str) -> bool:
    return bool(
        re.search(
            r"["
            + UP
            + r"][\w'\u2019.-]*(?:\s+["
            + UP
            + r"&][\w.]*)*[\s,.;(]*(?:1[6-9]|20)\d\d|["
            + UP
            + r"]\w*\.?\s+\d",
            text,
        )
    )
