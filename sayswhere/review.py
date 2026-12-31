# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""A manuscript under review: its phrases and what each of them cites, the sources read ahead, and what the person
answered and chose.

    home = Home()
    paper = home.add("manuscript.pdf", data)
    paper.view(12, key)                                    # one check: a phrase and one source of it, with the places
    paper.answer({"phrase": 12, "source": key, "answer": CONFIRMS, "place": 3})

A check is a phrase and one of its sources; three sources make three checks. A manuscript is a folder in the person's own
folder, named by the fingerprint of its file: the file (original), what was read of each source (sources/), the files of
sources that the person gave (given/), and what the person chose and put off (mine.json). Removing the manuscript removes
the folder. The answers are lines of answers.jsonl, beside the folders, and stay.

What the person says a citation means is remembered for every citation written the same way in this manuscript, and what
they say an entry of the list is, for the entry. All of it, and the answers, is kept under the fingerprints of phrases and
entries; where a newer SaysWhere reads some of them a little otherwise, it goes over to the closest text (Document._moved)."""

from __future__ import annotations

import bisect
import difflib
import hashlib
import json
import random
import re
import shutil
import statistics
import threading
import time
from collections import Counter
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

from . import citations, documents, home
from .doubts import CARE, clue, mixed_up, near, offered, slips, unanswered, unfound, wrong_with
from .entries import title_in
from .fetch import Web
from .reader import (
    AGAIN,
    CUT,
    LIKELY,
    MOST,
    PLACES,
    TOMORROW,
    Reader,
    find,
    from_file,
    is_it,
    jump,
    pages_named,
    places,
)
from .sentences import GAP, keys, language, plainly, scores, shares, short
from .works import Works, identifiers, link_of, words

CONFIRMS, DENIES, NOWHERE = ANSWERS = ("confirms", "does not confirm", "place not found")
MEASURED = 20  # checks in a measurement, half of them with the places shown
PACE = 600  # seconds of work that the counter looks back
# A source may be about something else when two thirds of the others share more words with the phrase, by the beginnings
# of the
# texts and by the whole; for an abstract, nine tenths by the beginnings. corpus.py measures how often that is right.
APART, FEW, BEGINNING = (2 / 3, 0.9), 10, 2000  # fewer sources than ten tell nothing
SAME = 0.75  # how alike two readings of one phrase are at least, or of one entry (difflib): less may be another phrase
# of a source
TOLD = (
    "state",
    "outcome",
    "note",
    "query",
    "title",
    "notices",
    "part",
    "where",
    "without",
    "barred",
    "pdf",
    "file",
    "doubt",
    "sha256",
)
# of an entry, "[Roe 2001] ", which an older SaysWhere left in the entry's text
LABEL = re.compile(r"^\[[^\]\n]{2,80}\]\s+(?=\S)")
# PubMed Central checks the browser in each new tab, loads the page once more, and the words by which the browser finds
# a place are
# lost. These publishers' pages keep them (tried by hand on 29 December 2026): PLOS, Frontiers, The BMJ, eLife and
# Wiley. MDPI's
# does not; Elsevier's and Oxford's may ask first whether one is a robot, and Springer Nature's about cookies.
AT_PMC, KEEPS = (
    "https://pmc.ncbi.nlm.nih.gov/",
    re.compile(r"https://doi\.org/10\.(?:1371|3389|1136/bmj\.|7554|1002|1111)\b", re.I),
)
CONSENT = ("address", "unasked")  # what waits for the person's word: an address to open, words of the text to look up


def fingerprint(*parts) -> str:
    return hashlib.sha256(json.dumps(parts, ensure_ascii=False).encode("utf-8")).hexdigest()[:12]


def now() -> str:
    return datetime.now().astimezone().isoformat(timespec="milliseconds")


def closest(text: str, texts: dict[str, str]) -> str:
    """The key of the text that is most like this one; "" if none is like enough. What was torn apart before, or was two
    in one, goes to the only text in which it stands whole, or with which it begins, or which has all its words in their
    order, with others between them."""
    text = LABEL.sub("", text)
    said = text.rstrip("-\u2010\u00ad ")
    whole = [
        key
        for key, other in texts.items()
        if min(len(said), len(other)) > 25 and (said in other or said.startswith(other))
    ]
    if len(whole) == 1:
        return whole[0]
    said, among = re.findall(r"\w+", text), []
    for key, other in texts.items() if len(said) > 5 else ():
        rest = iter(re.findall(r"\w+", other))
        among += [key] * all(word in rest for word in said)
    if len(among) == 1:
        return among[0]
    want, best = keys(text), (SAME, "")
    for key in sorted(texts, key=lambda key: -len(want & keys(texts[key])))[:5]:
        best = max(best, (difflib.SequenceMatcher(None, text[:2000], texts[key][:2000], autojunk=False).ratio(), key))
    return best[1]


def far(want: set[str], read: dict, key) -> list[int]:
    """Whether the words of a phrase are further from one source than from most of the others: how many share more with
    it, and of how many; [] if that says nothing. `read`: the words of each source, of its beginning and of the whole.
    """
    out: list[list[int]] = []
    for part in (0, 1):
        some = {one: words[part] for one, words in read.items() if words[part]}
        if key in some and len(some) >= FEW:
            near = dict(zip(some, scores(want, list(some.values()))))
            out.append([sum(score > near[key] for score in near.values()), len(some) - 1])
    return out[-1] if out and all(above >= APART[len(out) == 1] * of for above, of in out) else []


class Answers:
    """Every answer, a line of JSON each, kept when a manuscript is removed. An answer that was undone is followed by a
    line that says so."""

    def __init__(self, path: Path):
        self.path, self.lock, self.lines = path, threading.RLock(), []
        if path.is_file():
            for line in path.read_text(encoding="utf-8").splitlines():
                try:
                    self.lines.append(json.loads(line))
                except ValueError:  # a line cut off when the computer was switched off
                    self.lines.append({})

    def add(self, line: dict) -> dict:
        with self.lock:
            self.lines.append(line)
            with open(self.path, "a", encoding="utf-8") as out:
                out.write(json.dumps(line, ensure_ascii=False) + "\n")
            return line

    def _standing(self) -> list[dict]:
        undone = {line.get("undoes") for line in self.lines}
        return [line for line in self.lines if line.get("answer") and line.get("id") not in undone]

    def of(self, document: str) -> dict[tuple, dict]:
        """The answers that stand for a manuscript: (phrase, source) -> the last one."""
        with self.lock:
            return {
                (line["phrase_id"], line["source_id"]): line
                for line in self._standing()
                if line["document"] == document
            }

    def undo(self, document: str, worked: float) -> dict | None:
        """The last answer given in a manuscript, undone; None if there is none."""
        with self.lock:
            last = next((line for line in reversed(self._standing()) if line["document"] == document), None)
            if last:
                self.add({"undoes": last["id"], "document": document, "answered": now(), "worked": worked})
            return last

    def run(self, document: str, run: str) -> list[dict]:
        """The answers that stand of a measurement."""
        with self.lock:
            return [line for line in self._standing() if line["document"] == document and line.get("run") == run]

    def hinted(self) -> list[int]:
        """Of the sources that SaysWhere said may be about something else, how many the person confirmed, and of how
        many."""
        with self.lock:
            last = {(line["document"], line["phrase_id"], line["source_id"]): line for line in self._standing()}
            said = [line["answer"] for line in last.values() if line.get("apart") and line["answer"] != NOWHERE]
            return [said.count(CONFIRMS), len(said)]

    def pace(self) -> dict:
        """How many checks were answered in the last ten minutes of work, pauses of more than three minutes left out
        (the page counts the time worked), and how many seconds that was, if fewer than ten minutes were worked yet."""
        with self.lock:
            stand = {
                line["id"]
                for line in {(x["document"], x["phrase_id"], x["source_id"]): x for x in self._standing()}.values()
            }
            count, seconds = 0, 0.0
            for line in reversed(self.lines):
                if seconds >= PACE:
                    break
                count += line.get("id") in stand  # a check answered twice is one check
                seconds += line.get("worked") or 0.0
            return {"answers": count, "seconds": round(min(seconds, PACE))}


class Document:
    def __init__(self, folder: Path, owner: "Home", reading: documents.Reading | None = None):
        self.folder, self.id, self.owner = folder, folder.name, owner
        self.meta = home.load(folder / "meta.json", {})
        self.data = (folder / "original").read_bytes()
        self.reading = reading or documents.read(self.meta["name"], self.data)
        self.parsed = citations.parse(self.reading)
        self.mine = {
            "cites": {},
            "phrases": {},
            "sources": {},
            "works": {},
            "agreed": [],
            "later": [],
            "measure": None,
            "texts": {},
            **home.load(folder / "mine.json", {}),
        }
        self.phrases = self.parsed["phrases"]
        self.claims = [citations.claim_of(self.reading.text, self.parsed, phrase) for phrase in self.phrases]
        self.ids = [fingerprint(claim) for claim in self.claims]
        # numbers alone, as in a table without a head: nothing to check
        self.mute = [not re.search(r"[^\W\d_]{2}", claim) for claim in self.claims]
        self.entries = [fingerprint(one["text"]) for one in self.parsed["sources"]]
        self.sources = {**self.mine["sources"], **dict(zip(self.entries, self.parsed["sources"]))}
        self.given: dict[str, dict] = {}
        # a source -> the fingerprint of its text, the words it begins with, all its words
        self.words: dict[str, tuple] = {}
        self.language = language(self.reading.text[:20000])
        self.lock = threading.RLock()
        self.version = self.layout = 1  # of what the page shows, and of which phrase cites what
        self.moved = self._moved()
        for file in (folder / "given").glob("*.json"):
            kept = home.load(file, {})
            self.given[file.stem] = (
                kept
                if kept.get("cut") == CUT
                else {**kept, **from_file(kept["file"], file.with_suffix(".file").read_bytes())}
            )

    # ---- what a newer SaysWhere reads otherwise
    # ----------------------------------------------------------------------------

    def _moved(self) -> dict[str, str]:
        """The phrases and the entries by which something is kept, and which are not here under that name: the
        fingerprint that each had -> the one that the same phrase or entry has now. What the person chose goes over to
        the new ones, and the files that they gave; the answers stay as they were written, and are read by this."""

        # an older SaysWhere knew no rows
        def cells(claim, head):
            return claim.removeprefix(f"{head}{documents.CELLS}").replace(documents.CELLS, " ")

        now_, entries = (
            {
                key: cells(claim, phrase.get("head", ""))
                for key, claim, phrase in zip(self.ids, self.claims, self.phrases)
            },
            {key: one["text"] for key, one in self.sources.items()},
        )
        # and one that knew them kept a row with its head
        rows = {key: claim for key, claim, phrase in zip(self.ids, self.claims, self.phrases) if phrase.get("head")}
        was, out = [dict(self.mine["texts"]), dict(self.mine["texts"])], {}
        for line in self.owner.answers.of(self.id).values():
            was[0][line["phrase_id"]], was[1][line["source_id"]] = line["phrase"], line["source"]
        for kept, here in zip(was, (now_, entries)):
            for key, text in kept.items():
                if (
                    key not in now_
                    and key not in entries
                    and (
                        found := documents.CELLS in text and here is now_ and closest(text, rows) or closest(text, here)
                    )
                ):
                    out.setdefault(key, found)
        if out:

            def at(key):
                return out.get(key, key)

            def check(one):
                return "-".join(map(at, one.split("-")))

            run = self.mine["measure"]
            self.mine.update(
                cites={said: at(key) for said, key in self.mine["cites"].items()},
                works={at(key): one for key, one in self.mine["works"].items()},
                phrases={at(key): [at(one) for one in chosen] for key, chosen in self.mine["phrases"].items()},
                agreed=[at(key) for key in self.mine["agreed"]],
                later=[check(one) for one in self.mine["later"]],
                measure=run and {**run, "checks": {check(one): shown for one, shown in run["checks"].items()}},
            )
            for file in (self.folder / "given").glob("*"):
                if file.stem in out:
                    file.replace(file.with_name(out[file.stem] + file.suffix))
        here = {one["id"] for i in range(len(self.phrases)) for one in self.checks(i)}
        self.mine["later"] = [one for one in self.mine["later"] if one in here]
        if self.mine["measure"] and not here.issuperset(self.mine["measure"]["checks"]):
            self.mine["measure"] = None  # its checks are no more
        return out

    def answers(self) -> dict[tuple, dict]:
        """The answers that stand: (phrase, source) -> the last one, under the names that the two have now."""
        return {
            tuple(self.moved.get(key, key) for key in pair): line
            for pair, line in self.owner.answers.of(self.id).items()
        }

    def homeless(self) -> list[dict]:
        """The answers to a phrase or on an entry that the manuscript, as it is read now, does not have."""
        here = {(self.ids[i], one["source"]) for i in range(len(self.phrases)) for one in self.checks(i)}
        return [
            line
            for pair, line in self.answers().items()
            if pair not in here and (line["phrase_id"] not in self.ids or line["source_id"] not in self.sources)
        ]

    def wording(self, i: int) -> dict:
        """A phrase word for word as the manuscript has it, and, of a row of a table, what the table's head says."""
        phrase = self.phrases[i]
        return {"text": " ".join(self.reading.text[slice(*phrase["at"])].split()), "head": phrase.get("head", "")}

    # ---- what a phrase cites ---------------------------------------------------------------------------------------

    def _said(self, cite: dict) -> str:
        """A citation as it is written, by which what the person said of it is found again: its own words where they
        name somebody, or a number; otherwise with the brackets around it."""
        own = " ".join(self.reading.text[slice(*cite["at"])].split()).strip("[]()")
        return own if re.search(r"[^\W\d_]{2}", own) or own.isdecimal() else f"{cite['written']} {own}"

    def checks(self, i: int) -> list[dict]:
        """What is to be checked of a phrase, in the order of its citations: "source", the key of a source; or, where a
        citation is not resolved, "" and, in "choose", the entries that fit. "page" is the one that the author names."""
        out: list[dict] = []
        for n in self.phrases[i]["cites"]:
            cite = self.parsed["cites"][n]
            mine = self.mine["cites"].get(self._said(cite))
            found = [mine] if mine else [self.entries[k] for k in cite["found"]]
            sure = bool(mine) or citations.state_of(cite) == "found"
            if not sure:
                out.append(
                    {
                        "cite": n,
                        "source": "",
                        "page": cite.get("page") or "",
                        "mine": False,
                        "choose": found,
                        "written": cite["written"],
                    }
                )
            elif found[0] not in [one["source"] for one in out]:
                out.append({"cite": n, "source": found[0], "page": cite.get("page") or "", "mine": bool(mine)})
        for key in self.mine["phrases"].get(self.ids[i], []):
            if key not in [one["source"] for one in out]:
                out.append({"cite": None, "source": key, "page": "", "mine": True})
        for one in out:
            one["id"] = f"{self.ids[i]}-{one['source'] or one['cite']}"
        return out

    def ask(self) -> None:
        """All the sources, wanted in the order in which the manuscript cites them, then the rest of its list."""
        if not self.owner.reader:
            return
        order: dict[str, int] = {}
        for i in range(len(self.phrases)):
            for one in self.checks(i):
                for key in [one["source"]] if one["source"] else one["choose"]:
                    order.setdefault(key, len(order))
        for key in self.entries:
            order.setdefault(key, len(order))
        for key, place in order.items():
            name = f"{self.id}/{key}"
            new = self.owner.reader.known(name)["state"] == "none"
            kept = home.load(self.folder / "sources" / f"{key}.json", None) if new else None
            if kept and kept.get("cut") == CUT:
                self.owner.reader.take(name, kept)
            elif not self.sources[key].get("file"):
                source = self.mine["works"].get(key) or self.sources[key]
                self.owner.reader.want(
                    name, {**source, "agreed": source.get("agreed") or key in self.mine["agreed"]}, place
                )

    def item(self, key: str) -> dict:
        """What is known of a source: the work, and its text, from the file that the person gave if there is one."""
        found = self.owner.reader.known(f"{self.id}/{key}") if self.owner.reader else {"state": "none"}
        if key in self.given:
            about = {k: v for k, v in found.items() if k not in ("sentences", "note", "without")}
            return {**about, "state": "done", **self.given[key]}
        return found

    def kept(self, key: str, item: dict) -> None:
        """A source was read: what was read is kept, unless another try may go better."""
        try:
            if (
                item["outcome"] not in AGAIN
                and TOMORROW not in (item["outcome"], item.get("without"))
                and not item.get("unreached")
                and not item.get("missed")
            ):
                (self.folder / "sources").mkdir(exist_ok=True)
                home.save(self.folder / "sources" / f"{key}.json", {**item, "cut": CUT})
        finally:
            self.changed()

    def changed(self, layout: bool = False) -> None:
        with self.lock:
            self.version += 1
            self.layout += layout

    def _save(self, layout: bool = False) -> None:
        mine, run = self.mine, self.mine["measure"] or {"checks": {}}
        used = {
            *mine["cites"].values(),
            *mine["works"],
            *mine["agreed"],
            *self.given,
            *mine["phrases"],
            *(key for chosen in mine["phrases"].values() for key in chosen),
            *(key for check in (*mine["later"], *run["checks"]) for key in check.split("-")),
        }
        texts = {**dict(zip(self.ids, self.claims)), **{key: one["text"] for key, one in self.sources.items()}}
        mine["texts"] = {
            **{key: text for key, text in mine["texts"].items() if key in used},
            **{key: texts[key] for key in used if key in texts},
        }
        home.save(self.folder / "mine.json", self.mine)
        self.changed(layout)

    # ---- what the page shows
    # ------------------------------------------------------------------------------------------

    def shown(self) -> dict:
        """The manuscript for the page: its pages, or its text cut at its phrases, and where the citing ones stand."""
        cited = {
            i: {"checks": checks, **({"mute": True} if self.mute[i] else {})}
            for i in range(len(self.phrases))
            if (checks := self.checks(i))
        }
        open_cites = {one["cite"] for phrase in cited.values() for one in phrase["checks"] if not one["source"]}
        starts = [phrase["at"][0] for phrase in self.phrases]

        def named(at):
            return {"phrase": max(0, bisect.bisect_right(starts, at) - 1), "page": self.reading.page_of(at)}

        sources = {
            key: {
                "text": one["text"],
                "label": one.get("label") or "",
                "listed": bool(one.get("listed")),
                **({"named": named(one["named"])} if "named" in one and starts else {}),
            }
            for key, one in self.sources.items()
        }
        out = {
            "id": self.id,
            "name": self.meta["name"],
            "layout": self.layout,
            "list": self.parsed["list"],
            "pages": self.reading.pages,
            "sources": sources,
            "care": CARE,
            "phrases": cited,
            "citations": [len(self.parsed["cites"]) - len(open_cites), len(open_cites)],
        }
        if self.reading.pages:
            for i, phrase in cited.items():
                phrase["at"] = self.reading.rectangles(*self.phrases[i]["at"])
                marks = [self.parsed["cites"][one["cite"]]["at"] for one in phrase["checks"] if not one["source"]]
                phrase["open"] = [r for at in marks for r in self.reading.rectangles(*at)]
        else:
            out["text"] = self._blocks(open_cites)
        return out

    def _blocks(self, open_cites: set) -> list[list]:
        """The text of a file without pages: paragraphs of pieces, [words, the number of the phrase or -1, 1 for a
        citation that is not resolved]."""
        text, marks = self.reading.text, {}
        for i, phrase in enumerate(self.phrases):
            marks[phrase["at"][0]] = (i, 0)
            for n in phrase["cites"]:
                if n in open_cites:
                    a, b = self.parsed["cites"][n]["at"]
                    marks[a], marks[b] = (i, 1), (i, 0)
            marks.setdefault(phrase["at"][1], (-1, 0))
        blocks, at, state = [], 0, (-1, 0)
        cuts, notes = sorted(marks), {start: label for start, _, label, _ in self.reading.notes}
        for line in text.split("\n"):
            block, end = [[f"{notes[at]}. ", -1, 0]] if at in notes else [], at + len(line)
            for cut in [*cuts[bisect.bisect_left(cuts, at) : bisect.bisect_left(cuts, end)], end]:
                if cut > at:
                    block.append([text[at:cut], *state])
                state, at = marks.get(cut, state), cut
            blocks.append(block)
            at = end + 1
        return [block for block in blocks if block]

    def state(self, since: int = 0) -> dict:
        """What changes while the person works, for the page to ask again and again; only "v" if nothing did."""
        with self.lock:
            if since == self.version:
                return {"v": since}
            version = self.version
        sources = {}
        for key in self.sources:
            item, entry, (wrong, small) = self.item(key), self.entry(key), self.doubts(key)
            sources[key] = {
                "state": item["state"],
                **{name: item.get(name, "") for name in ("outcome", "part", "query")},
                "called": self.called(key),
                "wrong": wrong,
                "slips": small,
                "unfound": (by_hand := unfound(item, entry)),
                "clue": clue(item) if by_hand else "",
                "near": near(item),
                "unreached": unanswered(item),
            }
        entries = [sources[key]["state"] for key in dict.fromkeys(self.entries)]
        texts = Counter(
            sources[key]["part"] or "no text" for key in dict.fromkeys(self.entries) if sources[key]["state"] == "done"
        )
        run = self.measured()
        answers = {
            "-".join(pair): line["answer"]
            for pair, line in self.answers().items()
            if not run or "-".join(pair) not in run["hidden"]
        }
        return {
            "v": version,
            "layout": self.layout,
            "read": entries.count("done"),
            "of": len(entries),
            "texts": texts,
            "sources": sources,
            "answers": answers,
            "later": self.mine["later"],
            "pace": self.owner.answers.pace(),
            "measure": run,
        }

    def entry(self, key: str) -> str:
        """The words of a reference: what the person has said that it is, else what the manuscript has."""
        return self.mine["works"].get(key, self.sources[key]).get("text", "")

    def doubts(self, key: str) -> tuple[list[str], list[str]]:
        """What is wrong with a reference, and what it has a little otherwise; and with which other one of the list it
        may be mixed up."""
        item, entry = self.item(key), self.entry(key)
        wrong, small = wrong_with(item, entry), slips(item, entry)
        if wrong or small:
            others = [
                (
                    f"[{one['label']}]" if one.get("label") else f"\u201c{short(one['text'], 80)}\u201d",
                    self.item(other),
                    self.entry(other),
                )
                for other, one in self.sources.items()
                if other != key
            ]
            said = mixed_up(item, entry, others)
            (wrong or small).extend([said[0].upper() + said[1:] if wrong else said] if said else [])
        return wrong, small

    def called(self, key: str) -> str:
        """The title of a work whose entry does not give it, or what the person has typed in its place, a DOI, say: it
        may be mistyped. "" for one that stands there, and for one that is told as the title of another work."""
        item, said = self.item(key), self.entry(key)
        title = "" if key in self.given or item.get("other") else item.get("title") or ""
        return title if 2 * len(words(title) & words(said)) < len(words(title)) else ""

    def view(self, i: int, key: str, count: int = PLACES, said: str = "") -> dict:
        """One check: the phrase, the entry, what was read of the source, and the places closest to the phrase, so many
        as asked for, or, where the person has typed words, every place that has them. In the half of a measurement
        where the person searches alone, no more than the phrase, the entry and a link."""
        source, item, claim = self.sources[key], self.item(key), self.claims[i]
        if item["state"] in ("waiting", "reading"):
            self.owner.reader.first(f"{self.id}/{key}")
        check = f"{self.ids[i]}-{key}"
        out = {
            "id": check,
            "phrase": i,
            "source": key,
            **self.wording(i),
            "mute": self.mute[i],
            "entry": source["text"],
            "label": source.get("label") or "",
            "work": self.mine["works"].get(key, {}).get("text", ""),
            "given": key in self.given,
        }
        link = item.get("link") or link_of(source.get("ids") or {}) or source.get("address") or ""
        link = link if re.match("https?://", link) else ""  # a manuscript may hold any address, a script as well
        if key in self.given:
            link = f"/api/documents/{self.id}/files/{key}/{quote(self.given[key]['file'], safe='')}"
        if self._alone(check):
            return {**out, "link": link, "state": item["state"], "alone": True}
        entry, (wrong, small) = self.entry(key), self.doubts(key)
        out.update(
            {k: item[k] for k in TOLD if k in item},
            link=link,
            called=self.called(key),
            unreached=unanswered(item),
            wrong=wrong,
            slips=small,
            unfound=unfound(item, entry),
            words=title_in(entry) if item.get("outcome") == "not-found" else "",
            near=[{**one, "link": link_of(identifiers(one["take"]))} for one in offered(item)],
        )
        if item.get("sentences") and not self.mute[i]:
            page = next((one["page"] for one in self.checks(i) if one["source"] == key), "")
            on = pages_named(item.get("numbers") or [], page)
            out.update(page=page, on=bool(on), size=len(item["sentences"]), said=said, likely=LIKELY)
            count = max(1, min(count, MOST))
            found = (
                find(said, item["sentences"])
                if said
                else places(claim, item["sentences"], count + 1, on, self.common(i, key))
            )
            out["more"] = not said and len(found) > count < MOST  # whether further ones may be asked for
            out["places"] = [
                self._place(item, place, keys(said or claim), link if key in self.given else "")
                for place in (found if said else found[:count])
            ]
            out["apart"] = self.apart(i, key)
            if out["apart"]:
                out["hinted"] = self.owner.answers.hinted()
        return out

    def apart(self, i: int, key: str) -> list[int]:
        """Whether a source may be about something else than a phrase that cites it: how many of the other sources read
        share more words with the phrase, and of how many; [] if it need not be. The phrase's other sources are left
        out, and so is every source in another language than the manuscript's, which shares no words with it whatever it
        says."""
        return far(keys(self.claims[i]), self._read(i, key), key)

    def common(self, i: int, key: str) -> dict[str, float]:
        """Which share of the other sources that were read whole has each word of a phrase."""
        return shares(
            keys(self.claims[i]), [whole for one, (_, whole) in self._read(i, key).items() if whole and one != key]
        )

    def _read(self, i: int, key: str) -> dict[str, tuple]:
        """The words of a source and of all others that have been read, but for those that the phrase cites as well."""
        beside = {one["source"] for one in self.checks(i)}
        return {
            one: words
            for one in dict.fromkeys([key, *self.entries])
            if (one == key or one not in beside) and (words := self._words(one))
        }

    def _words(self, key: str) -> tuple:
        """The words of a source: of its beginning, which names its subject, and of the whole, if it was read whole;
        none of one in another language than the manuscript's."""
        item = self.item(key)
        if item.get("outcome") != "read":
            return ()
        if self.words.get(key, ("",))[0] != item["sha256"]:
            text = " ".join(one["text"] for one in item["sentences"])
            same = language(text[:20000]) == self.language
            self.words[key] = (
                item["sha256"],
                *((keys(text[:BEGINNING]), keys(text) if item["part"] == "full text" else set()) if same else ()),
            )
        return self.words[key][1:]

    @staticmethod
    def _place(item: dict, place: dict, want: set[str], file: str) -> dict:
        """A place with its neighbours, the number printed on its page, and the address that opens the source right
        there: of a paper read at PubMed Central, its publisher's page if that keeps the place."""
        n, sentences = place["n"], item["sentences"]
        around = [
            " ".join(one["text"].replace(GAP, "") for one in sentences[a:b])
            for a, b in ((max(0, n - 2), n), (n + 1, n + 3))
        ]
        words = jump(sentences, n, want)
        if file:  # a file that the person gave; a DOCX is opened by no browser
            opens = (
                f"{file}#page={place['page'] + 1}&{words}".rstrip("&")
                if "page" in place
                else f"{file}#{words}"
                if item["kind"] in ("text", "html")
                else ""
            )
        else:
            at = item["link"] if item["url"].startswith(AT_PMC) and KEEPS.match(item.get("link") or "") else item["url"]
            page = f"page={place['page'] + 1}&" if "page" in place else ""
            opens = f"{at.split('#')[0]}#{page}{words}".rstrip("#&")
        number = item["numbers"][place["page"]] if "page" in place and item.get("numbers") else ""
        return {**place, "around": around, "opens": opens, "number": number}

    def phrase_at(self, page: int, x: float, y: float) -> dict | None:
        """The phrase under a point of a page, whether it cites or not, and where it stands."""
        best = None
        for i, place in enumerate(self.reading.at):
            if place >= 0 and self.reading.places[place][0] == page:
                _, left, top, right, bottom = self.reading.places[place]
                off = max(left - x, x - right, 0) + 3 * max(top - y, y - bottom, 0)
                if off < 0.03 and (best is None or off < best[0]):
                    best = (off, i)
        n = bisect.bisect_right([phrase["at"][0] for phrase in self.phrases], best[1]) - 1 if best else -1
        if n < 0 or best[1] >= self.phrases[n]["at"][1]:
            return None
        return self.phrase(n)

    def phrase(self, i: int) -> dict:
        return {
            "phrase": i,
            **self.wording(i),
            "checks": self.checks(i),
            "at": self.reading.rectangles(*self.phrases[i]["at"]),
        }

    # ---- what the person says
    # -------------------------------------------------------------------------------------------

    def answer(self, said: dict) -> dict:
        """An answer to a check, written down with what it rested on: the place, the fingerprint of the source's text,
        when the check was shown and when it was answered."""
        i, key, answer = int(said["phrase"]), said["source"], said["answer"]
        if answer not in ANSWERS or key not in self.sources or not 0 <= i < len(self.phrases):
            raise ValueError("no such check, or no such answer")
        item, place, check = self.item(key), said.get("place"), f"{self.ids[i]}-{key}"
        if place is not None and said.get("sha256", "") != item.get("sha256", ""):
            raise ValueError("the source was read anew meanwhile: look at its places once more")
        quoted = item["sentences"][int(place)] if place is not None and answer != NOWHERE else {}
        spent, worked, paused = (max(0.0, float(said.get(name) or 0)) for name in ("spent", "worked", "paused"))
        shown = datetime.fromtimestamp(time.time() - spent).astimezone().isoformat(timespec="milliseconds")
        ids = item.get("ids") or self.sources[key].get("ids") or {}
        line = {
            "id": fingerprint(check, now(), random.random()),
            "document": self.id,
            "name": self.meta["name"],
            "phrase": self.claims[i],
            "phrase_id": self.ids[i],
            "text": self.wording(i)["text"],
            "source": self.sources[key]["text"],
            "source_id": key,
            "doi": ids.get("doi", ""),
            "answer": answer,
            "quote": quoted.get("text", "").replace(GAP, ""),
            "page": quoted["page"] + 1 if "page" in quoted else None,
            "read": item.get("part", ""),
            "sha256": item.get("sha256", ""),
            "relays": bool(quoted.get("relays")),
            "apart": bool(said.get("apart")),  # the hints that were shown
            # how it was looked for
            "seen": int(said.get("seen") or 0),
            "of": len(item.get("sentences") or ()),
            "searched": [str(words)[:200] for words in said.get("searched") or ()][:20],
            "shown": shown,
            "answered": now(),
            "worked": round(worked, 1),
        }
        run = self.mine["measure"]
        if run and check in run["checks"] and check not in self._run():
            line.update(run=run["id"], places=run["checks"][check], seconds=round(max(0.0, spent - paused), 1))
        elif run and check in run.get("second", ()) and check not in self._run(again=True):
            line.update(run=run["id"], again=True)
        self.owner.answers.add(line)
        with self.lock:
            if check in self.mine["later"]:
                self.mine["later"].remove(check)
                self._save()
        self.changed()
        return line

    def undo(self, worked: float = 0.0) -> dict | None:
        """The last answer, taken back: its check."""
        line = self.owner.answers.undo(self.id, worked)
        self.changed()
        phrase, source = (
            (self.moved.get(line[name], line[name]) for name in ("phrase_id", "source_id")) if line else ("", "")
        )
        return {"phrase": self.ids.index(phrase), "source": source} if phrase in self.ids else None

    def later(self, check: str, on: bool) -> None:
        with self.lock:
            rest = [one for one in self.mine["later"] if one != check]
            self.mine["later"] = [*rest, check] if on else rest
            self._save()

    def choose(self, i: int, key: str = "", cite: int | None = None, entry: str = "", said: str = "") -> dict:
        """What the person says of a check: that the citation, or a phrase without one, means an entry of the list
        (picked, or named by its number, its label, or its author and year); or, by a DOI, a number, an address or a
        title, what the entry is, or the source itself where there is no entry. "choose" holds several entries that fit.
        """
        said = " ".join(said.split())
        if not entry and said:
            fit = self._named(said)
            if len(fit) > 1:
                return {"choose": fit}
            entry = fit[0] if fit else ""
        if not entry:
            if not said:
                raise ValueError("a number or a name from the list, a DOI, an address or a title, please")
            address = said if re.match(r"https?://\S+$", said) else ""
            source = {"text": said, "ids": identifiers(said), "listed": False, "agreed": True}
            source.update({"address": address} if address else {} if source["ids"] else {"titled": True})
            if key:
                self._work(key, source)
                return {"source": key}
            entry = self._own(source)
        elif entry not in self.sources:
            raise ValueError("no such entry")
        with self.lock:
            if cite is not None:
                self.mine["cites"][self._said(self.parsed["cites"][cite])] = entry
            else:
                self.mine["phrases"].setdefault(self.ids[i], []).append(entry)
            self._save(layout=True)
        self.ask()
        return {"source": entry}

    def forget(self, i: int, key: str, cite: int | None = None) -> None:
        """What the person said of a check, taken back: what the entry is, else what the citation or the phrase cites."""
        with self.lock:
            given = self.given.pop(key, None)
            for file in (self.folder / "given").glob(f"{key}.*"):
                file.unlink()
            if given and not self.sources[key].get("file"):
                pass  # the entry is as it was before the file
            elif key in self.mine["works"]:
                self._work(key, None)
            elif cite is not None:
                self.mine["cites"].pop(self._said(self.parsed["cites"][cite]), None)
            else:
                self.mine["phrases"][self.ids[i]] = [
                    one for one in self.mine["phrases"].get(self.ids[i], []) if one != key
                ]
            self._save(layout=True)

    def _named(self, said: str) -> list[str]:
        """The entries of the list that a few words name: a number or a label, or an author, with the year or without."""
        listed = [(key, one) for key, one in zip(self.entries, self.parsed["sources"]) if one.get("listed")]
        plain = said.strip("[]() .").lower()
        found = [key for key, one in listed if plain and (one.get("label") or "").lower() == plain]
        if not found and len(said) < 60 and not identifiers(said) and "://" not in said:
            years = re.findall(r"\b(?:1[6-9]|20)\d\d[a-z]?\b", said)
            names = set(re.findall(r"[^\W\d_]{2,}", plainly(re.sub(r"\bet al\b|\band\b", "", said))))
            found = [
                key
                for key, one in listed
                if names
                and names <= set(re.findall(r"\w+", plainly(one["text"])[:80]))
                and all(year in one["text"] for year in years)
            ]
        return list(dict.fromkeys(found))

    def _own(self, source: dict, data: bytes = b"") -> str:
        """A source that the person named, or gave as a file, kept beside the entries of the list."""
        key = fingerprint("mine", source["text"], hashlib.sha256(data).hexdigest())
        with self.lock:
            self.sources[key] = self.mine["sources"][key] = source
        return key

    def _work(self, key: str, source: dict | None) -> None:
        """What an entry is, as the person says: it is looked up and read anew."""
        with self.lock:
            self.mine["works"] = {k: one for k, one in {**self.mine["works"], key: source}.items() if one}
            self._save()
        self.again(key)

    def again(self, key: str) -> None:
        """A source is looked up and read once more, before the others; an address of the manuscript, or a source that
        its text describes, with the person's consent."""
        if self.owner.reader:
            if self.item(key).get("outcome") in CONSENT:
                self.mine["agreed"].append(key)
                self._save()
            (self.folder / "sources" / f"{key}.json").unlink(missing_ok=True)
            self.owner.reader.forget(f"{self.id}/{key}")
            self.owner.reader.works.wake()
            self.ask()
            self.owner.reader.first(f"{self.id}/{key}")
            self.changed()

    def agree(self, keys: list[str]) -> None:
        """The person has seen the words of these sources, which stand in no list, and lets them go to Crossref."""
        for key in keys:
            if key in self.sources and self.item(key).get("outcome") == "unasked":
                self.again(key)

    def give(self, i: int, key: str, cite: int | None, name: str, data: bytes) -> dict:
        """A source as a file that the person has: it stays in the manuscript's folder, and its places are shown."""
        read = from_file(name, data)
        if not key:
            key = self.choose(
                i, "", cite, entry=self._own({"text": name, "ids": {}, "listed": False, "file": True}, data)
            )["source"]
        known = self.item(key)
        if not is_it(read, known.get("title") or ""):
            read["doubt"] = (
                f"Its beginning does not show the title of the cited work, \u201c{known['title']}\u201d: is it the right file?"
            )
        with self.lock:
            (self.folder / "given").mkdir(exist_ok=True)
            (self.folder / "given" / f"{key}.file").write_bytes(data)
            home.save(self.folder / "given" / f"{key}.json", read)
            self.given[key] = read
            self._save()
        return {"source": key}

    # ---- the measurement
    # -------------------------------------------------------------------------------------------------

    def measure(self) -> dict:
        """A measurement begins: twenty checks whose source was opened, not answered yet, picked at random and split at
        random; in one half the places are shown, in the other the person searches alone. The two kinds take turns."""
        answers, able = {"-".join(pair) for pair in self.answers()}, []
        for one in (one for i in range(len(self.phrases)) if not self.mute[i] for one in self.checks(i)):
            if (
                one["source"]
                and one["id"] not in answers
                and one["id"] not in able
                and self.item(one["source"]).get("outcome") == "read"
            ):
                able.append(one["id"])
        count = min(MEASURED, len(able)) // 2 * 2
        if count < 4:
            raise ValueError(
                "a measurement takes at least 4 checks that you have not answered and whose source was opened; "
                f"there are {len(able)}"
            )
        first, picked = random.random() < 0.5, random.sample(able, count)
        with self.lock:
            checks = {check: (n % 2 == 0) == first for n, check in enumerate(picked)}  # whether the places are shown
            self.mine["measure"] = {"id": fingerprint(now(), picked), "checks": checks}
            self._save()
        return self.measured()

    def second_look(self) -> dict:
        """Seconds say nothing of whether the answers are right. When all are given, some are asked for once more, now
        with the places and the whole text at hand in both halves: every "not found", and two others of each half,
        picked at random."""
        run, lines = self.mine["measure"] or {"checks": {}}, self._run()
        if not lines or len(lines) < len(run["checks"]) or run.get("second"):
            raise ValueError("a second look comes once, after the last answer of a measurement")
        halves = [
            [check for check, line in lines.items() if line["answer"] != NOWHERE and line["places"] is shown]
            for shown in (True, False)
        ]
        second = [check for check, line in lines.items() if line["answer"] == NOWHERE] + [
            check for half in halves for check in random.sample(half, min(2, len(half)))
        ]
        with self.lock:
            run["second"] = random.sample(second, len(second))
            self._save()
        return self.measured()

    def stop_measure(self) -> None:
        with self.lock:
            self.mine["measure"] = None
            self._save()

    def _run(self, again: bool = False) -> dict[str, dict]:
        """The answers of the measurement under way, the first ones or those of the second look: a check -> its answer."""
        run = self.mine["measure"]
        lines = (
            [line for line in self.owner.answers.run(self.id, run["id"]) if bool(line.get("again")) == again]
            if run
            else []
        )
        return {
            "-".join(self.moved.get(line[name], line[name]) for name in ("phrase_id", "source_id")): line
            for line in lines
        }

    def _alone(self, check: str) -> bool:
        """Whether the person is to answer this check without the places."""
        run = self.mine["measure"]
        return bool(run) and run["checks"].get(check) is False and check not in self._run()

    def measured(self) -> dict | None:
        """The measurement under way: its checks in their order, those of the second look, how many of each are done,
        and the next one, whose first answer is "hidden"; of each half the usual seconds of an answer, their geometric
        mean, which of so few answers errs least, and how many answers stayed the "same" of those looked at "again"; and
        "times", how many times faster it goes with the places."""
        run = self.mine["measure"]
        if not run:
            return None
        checks, second, lines, again = list(run["checks"]), run.get("second", []), self._run(), self._run(again=True)
        hidden = [check for check in second if check not in again]
        out: dict = {
            "checks": checks,
            "done": len(lines),
            "second": second,
            "looked": len(again),
            "hidden": hidden,
            "next": next((check for check in checks if check not in lines), "") or (hidden or [""])[0],
        }
        for name, shown in (("shown", True), ("alone", False)):
            half = {check: line for check, line in lines.items() if line["places"] is shown}
            both = [line["answer"] == again[check]["answer"] for check, line in half.items() if check in again]
            out[name] = {
                "answers": len(half),
                "seconds": round(statistics.geometric_mean(max(0.1, line["seconds"]) for line in half.values()), 1)
                if half
                else None,
                "not_found": sum(line["answer"] == NOWHERE for line in half.values()),
                "again": len(both),
                "same": sum(both),
            }
        if out["shown"]["seconds"] and out["alone"]["seconds"]:
            out["times"] = round(out["alone"]["seconds"] / out["shown"]["seconds"], 1)
        return out


class Home:
    """The person's folder: the settings, the manuscripts, the answers, and the one reader of sources, which asks
    nothing of anyone before an e-mail is given."""

    def __init__(self, works: Works | None = None, web: Web | None = None):
        self.folder = home.folder() / "documents"
        self.folder.mkdir(exist_ok=True)
        self.answers = Answers(home.folder() / "answers.jsonl")
        self.open: dict[str, Document] = {}
        self.lock = threading.RLock()
        self.works, self.web, self.reader = works, web, None
        self._begin()

    def _begin(self) -> None:
        settings = home.settings()
        if settings["email"]:
            self.reader = Reader(settings["email"], settings["openalex_key"], self.works, self.web, self._kept)

    def _kept(self, name: str, item: dict) -> None:
        document, _, key = name.partition("/")
        if document in self.open:
            self.open[document].kept(key, item)

    def set(self, email: str, key: str) -> None:
        """The e-mail that signs the requests, and the key of OpenAlex, "" to do without."""
        email, key = email.strip(), key.strip()
        if not re.fullmatch(r"[!-?A-~]+@[!-?A-~]+\.[!-?A-~]+", email) or not re.fullmatch(r"[\w.-]*", key, re.A):
            raise ValueError("an e-mail address, please, and the key as OpenAlex shows it, or nothing")
        home.save(home.folder() / "settings.json", {"email": email, "openalex_key": key})
        if self.reader:
            self.reader.stop()
        self._begin()
        for document in list(self.open.values()):
            document.ask()
            document.changed()

    def listed(self) -> list[dict]:
        out = [
            {"id": folder.name, **home.load(folder / "meta.json", {})}
            for folder in self.folder.iterdir()
            if (folder / "meta.json").is_file()
        ]
        return sorted(
            ({**one, "answers": len(self.answers.of(one["id"]))} for one in out),
            key=lambda one: one.get("added", ""),
            reverse=True,
        )

    def add(self, name: str, data: bytes) -> Document:
        """A manuscript, from its file; the same file again is the same manuscript."""
        key = hashlib.sha256(data).hexdigest()[:16]
        folder, reading = self.folder / key, None
        if not (folder / "meta.json").is_file():
            reading = documents.read(name, data)  # one that cannot be read is refused before anything is kept
            folder.mkdir(exist_ok=True)
            (folder / "original").write_bytes(data)
            home.save(folder / "meta.json", {"name": name, "added": now()})
        return self.document(key, reading)

    def document(self, key: str, reading: documents.Reading | None = None) -> Document | None:
        with self.lock:
            if (
                key not in self.open
                and re.fullmatch(r"[0-9a-f]{16}", key)
                and (self.folder / key / "meta.json").is_file()
            ):
                self.open[key] = Document(self.folder / key, self, reading)
                self.open[key].ask()  # what is read from now on finds the manuscript open
            return self.open.get(key)

    def remove(self, key: str) -> None:
        with self.lock:
            document = self.document(key)
            if document:
                del self.open[key]
                for one in document.sources if self.reader else ():
                    self.reader.forget(f"{key}/{one}")
                shutil.rmtree(document.folder)
