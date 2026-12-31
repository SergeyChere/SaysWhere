# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The places of a source that are closest to a phrase."""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable

from ..text import GAP, earlier, key_of, keys, nearness, on_the_line, plainly, scores, words_in

PLACES, MOST = 10, 50  # shown for a phrase at first, and at most
# of 100 phrases, so many have the right sentence among the first ten and the first twenty; and of those that have the
# source wrong, among the first ten (commands/corpus.py)
LIKELY = {10: 77, 20: 85, "wrong": 63}
FLAT = 3  # where a thought is said in several ways: the first place of one counts twice as much as the fourth


def places(
    phrase: str,
    sentences: list[dict],
    count: int = PLACES,
    on: set[int] | frozenset = frozenset(),
    common: dict[str, float] | None = None,
) -> list[dict]:
    """The sentences of a source closest to a phrase, the closest first, those on the pages `on`, which the author
    names, before the others: "n" the number of the sentence, "text" as it is read, "words" where its words are the
    phrase's, "page" from 0, and "named" on the author's page. `common`: which share of the other sources has each
    word."""
    want = keys(phrase)
    score = _nearness(want, sentences, [keys(one["text"]) for one in sentences], common)
    named = [one.get("page", -1) in on for one in sentences]
    order = sorted(range(len(sentences)), key=lambda i: (not named[i], -score[i], i))
    if len(sentences) > 2 * count:  # of an abstract every sentence is worth a look
        order = [i for i in order if score[i] > 0]
    return [{**shown(sentences, i, want), **({"named": True} if named[i] else {})} for i in order[:count]]


def _nearness(want: set[str], sentences: list[dict], sets: list[set[str]], common: dict | None = None) -> list[float]:
    found = nearness(want, sets, common)
    return [near and near * (not drawn(one["text"])) for near, one in zip(found, sentences)]


def places_by_ways(ways: Iterable[str], sentences: list[dict], count: int = PLACES) -> list[dict]:
    """The sentences closest to a thought that is said in several ways, those first that stand high for most of
    them."""
    wanted, sets = [keys(way) for way in ways], [keys(one["text"]) for one in sentences]
    near: Counter[int] = Counter()
    for want in wanted:
        score = _nearness(want, sentences, sets)
        best = sorted((i for i, one in enumerate(score) if one > 0), key=lambda i: (-score[i], i))[:MOST]
        near.update({i: 1 / (FLAT + rank) for rank, i in enumerate(best)})
    order = sorted(near, key=lambda i: (-near[i], i))
    if wanted and len(sentences) <= 2 * count:  # of an abstract every sentence is worth a look
        order += [i for i in range(len(sentences)) if i not in near]
    return [shown(sentences, i, set().union(*wanted)) for i in order[:count]]


def places_of_all(phrase: str, sources: dict[str, list[dict]], count: int = PLACES) -> list[tuple[str, dict]]:
    """The sentences of many sources that are closest to a phrase, each with the name of its source. A word that few of
    all the sentences have counts the more, whichever source they stand in."""
    want = keys(phrase)
    where = [(name, i) for name, sentences in sources.items() for i in range(len(sentences))]
    found = scores(want, [keys(sources[name][i]["text"]) for name, i in where])
    score = {
        at: near * earlier(at[1]) for at, near in zip(where, found) if near and not drawn(sources[at[0]][at[1]]["text"])
    }
    best = sorted(score, key=lambda at: -score[at])[:count]
    return [(name, shown(sources[name], i, want)) for name, i in best]


def drawn(text: str) -> bool:
    """Whether this is no sentence, but what a picture made of letters leaves in the text of a PDF: a chess board, "8
    0Z0Z0Z0Z 7 Z0Z0Z0Z0 ...". The numbers of its rows are found in many a phrase."""
    words = re.findall(r"\w+", text)
    return sum(map(_is_row, words)) > max(2, sum(word.isalpha() and len(word) > 2 for word in words))


def _is_row(word: str) -> bool:
    """Whether one number and letters take turns in a word."""
    runs = re.findall(r"\d+|\D+", word)
    return len(runs) > 4 and len({run for run in runs if run.isdecimal()}) == 1


def shown(sentences: list[dict], i: int, want: set[str]) -> dict:
    text = sentences[i]["text"].replace(GAP, "")
    return {
        "n": i,
        "text": text,
        "words": _marked(text, want),
        **{key: value for key, value in sentences[i].items() if key != "text"},
    }


def _marked(text: str, want: set[str]) -> list[list[int]]:
    """Where the words of a text stand that are among those wanted. Of a Chinese text these are letters side by side,
    and what overlaps is marked as one."""
    out: list[list[int]] = []
    for start, end in words_in(text):
        if key_of(text[start:end]) not in want:
            continue
        if out and start < out[-1][1]:
            out[-1][1] = end
        else:
            out.append([start, end])
    return out


def find(said: str, sentences: list[dict], count: int = MOST) -> list[dict]:
    """The sentences of a source that hold every one of the words that the person typed, each the beginning of a word
    there, in the order of the source, as `places` gives them."""
    want, out = tuple(plainly(word) for word in re.findall(r"[\w.]*\w", on_the_line(said))), []
    for i in range(len(sentences)) if want else ():
        one = shown(sentences, i, set())
        words = [(m, plainly(m.group())) for m in re.finditer(r"\w+(?:\.\w+)*", on_the_line(one["text"]))]
        if all(any(word.startswith(beginning) for _, word in words) for beginning in want):
            out.append({**one, "words": [[m.start(), m.end()] for m, word in words if word.startswith(want)]})
    return out[:count]


def page_of(item: dict, sentence: dict) -> tuple[int | None, str]:
    """The page of the file on which a sentence of a source stands, from 0, and the number that is printed there. An
    EPUB has no pages, but it may say where those of the printed book begin."""
    page, numbers = sentence.get("page"), item.get("numbers") or []
    printed = numbers[page] if page is not None and page < len(numbers) else ""
    return None if item.get("kind") == "epub" else page, printed or ""


def pages_named(numbers: list[str], said: str) -> set[int]:
    """The pages, from 0, whose printed numbers are those that the author names, "45" or "45-47"; none if the source has
    no such pages."""
    found = [int(n) for n in re.findall(r"\d+", said or "")]
    if not found:
        return set()
    first, last = found[0], found[-1]
    if last < first:  # 1045-7
        last = int(str(first)[: -len(str(last))] + str(last))
    if last - first >= 100:
        return set()
    return {i for i, n in enumerate(numbers) if n.isdecimal() and first <= int(n) <= last}
