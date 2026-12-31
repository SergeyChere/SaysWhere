# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The sources of a manuscript, read ahead: each of them brought to the work it is, its text fetched if it is open, and the
places in it that are closest to a phrase.

    reader.want(key, source, order)     # it will be read in its turn: the order of the manuscript
    reader.first(key)                   # the person has just asked for it
    reader.known(key)                   # what is known of it so far
    places(phrase, sentences)           # the likeliest places, the closest first
    find(words, sentences)              # every place that has these words

A source is read in the background, each in a thread of its own; every service and every site is asked one request at a
time, and there the sources go by their order (fetch.Gate). The places say what the source says, word for word; whether
that confirms the phrase is for the person to decide."""

from __future__ import annotations

import contextlib
import hashlib
import re
import threading
import time
from urllib.parse import quote, urlsplit

from . import citations, documents
from .fetch import RANK, Web, clean
from .page import decoded, is_html, parse_html
from .sentences import (
    GAP,
    QUOTED,
    REF,
    TOKEN,
    in_parts,
    key_of,
    keys,
    marks,
    nearness,
    on_the_line,
    plainly,
    relays,
    sentence_spans,
)
from .works import Works, sent, words

PLACES, MOST = 10, 50  # shown for a phrase at first, and at most
# of 100 phrases, so many have the right sentence among the first ten and the first twenty; and of those that have the
# source wrong, among the first ten (corpus.py)
LIKELY = {10: 77, 20: 85, "wrong": 63}
# the way a source is looked for and cut into sentences: what an older SaysWhere has kept of it, a text or none, is
# asked for anew
CUT = 9
AT_ONCE = 64  # sources in work at once; most of them wait for their turn at a service or a site
WORDS = (5, 8)  # the words by which the browser finds a place on a page
MARKS = "\"'\u201c\u201d\u2018\u2019(),;:."
# a word that is on the page as it is here
PLAIN = re.compile(r"[(\"'\u201c\u2018]*[^\W\d_](?:[\w'\u2019-]*[^\W\d_])?[,;:.)\"'\u201d\u2019]*")
AGAIN = {"error", "site-busy"}  # what may go better at another try
TOMORROW = "allowance"  # and what may go better on another day
WHOLE = 8000  # characters: a page of a paper with less text than this is not the whole paper
# what a paper says of its licence, and not of its subject
LEGAL = re.compile(
    r"\bdistributed under the terms\b|\bunder the terms (?:and conditions )?of the creative commons\b"
    r"|\bthis is an open[- ]access article\b|\ball rights reserved\b|"
    r"\bprovided the original (?:work|author)|^\s*licen[cs]e\s*:|^\s*(?:\u00a9|copyright\b.{0,12}\b(?:19|20)\d\d)",
    re.I,
)
# told of a work
ABOUT = (
    "ids",
    "title",
    "people",
    "found",
    "why",
    "missed",
    "near",
    "also",
    "journal",
    "unheard",
    "there",
    "cited",
    "by",
    "other",
    "differs",
    "notices",
    "retracted",
    "link",
    "unreached",
    "openalex",
)
ARXIV = "https://arxiv.org"
# it signs the requests to the sites of papers: one may be the author's, who need not know who reads
HOMEPAGE = "https://github.com/SergeyChere/sayswhere"
# an address, also one that leaves out how it begins: "oeis.org/A000045"; small letters only, so that "J.Org.Chem." is
# none
ADDRESS = re.compile(
    r"[hH]ttps?://[^\s<>\"\u201c\u201d]+|(?<![\w@./-])(?:(?:www\.(?:[a-z\d-]+\.)+[a-z]{2,}"
    r"|(?:[a-z\d-]{2,}\.)+[a-z]{2,}(?=/[\w~]))(?:/[^\s<>\"\u201c\u201d]*)?|(?:[a-z\d-]{3,}\.)+(?:org|com|net|edu"
    r"|gov|int|io)(?![\w./]))"
)


# ---- places ----------------------------------------------------------------------------------------------------------


def cut(
    text: str, pages: list[int] | None = None, skip: frozenset | set = frozenset(), marked: bool = False
) -> list[dict]:
    """The sentences of a source, each with the page it stands on if the source has pages, and "relays" if it carries a
    reference of its own (`marked`: the source is known to mark them): a paragraph is a line. The lines `skip` are left
    out."""
    out, at, marked = [], 0, marked or marks(text)
    for n, line in enumerate(text.split("\n")):
        for a, b in [part for span in sentence_spans(line) for part in in_parts(line, *span)] if n not in skip else ():
            whole = " ".join(line[a:b].split())
            text = whole.replace(REF, GAP)
            if QUOTED[0] <= len(text.replace(GAP, "")) <= QUOTED[1] and not LEGAL.search(text):
                page = next((p for p in pages[at + a : at + b] if p >= 0), -1) if pages else -1
                out.append(
                    {
                        "text": text,
                        **({"page": page} if page >= 0 else {}),
                        **({"relays": True} if relays(whole, marked) else {}),
                    }
                )
        at += len(line) + 1
    return out


def entries(reading: documents.Reading) -> set[int]:
    """The lines of a source that are its own list of references: they have the words of its subject and say nothing."""
    parsed, out = citations.parse(reading), set()
    for one in parsed["sources"] if parsed["list"] else ():
        if one["listed"]:
            first = reading.text.count("\n", 0, one["at"][0])
            out.update(range(first, first + reading.text.count("\n", *one["at"]) + 1))
    return out


def places(
    phrase: str,
    sentences: list[dict],
    count: int = PLACES,
    on: set[int] | frozenset = frozenset(),
    common: dict[str, float] | None = None,
) -> list[dict]:
    """The sentences of a source closest to a phrase, the closest first, those on the pages `on`, which the author
    names, before the others: "n" the number of the sentence, "text" as it is read, "words" where its words are the
    phrase's, "page" from 0, and "named" on the author's page. `common`: which share of the other sources has each word
    (`sentences.scores`)."""
    want, sets = keys(phrase), [keys(one["text"]) for one in sentences]
    score = [found and found * (not drawn(one["text"])) for found, one in zip(nearness(want, sets, common), sentences)]

    def named(i):
        return sentences[i].get("page", -1) in on

    few = len(sentences) <= 2 * count  # of an abstract every sentence is worth a look
    order = [
        i for i in sorted(range(len(sentences)), key=lambda i: (not named(i), -score[i], i)) if score[i] > 0 or few
    ]
    return [
        {**shown(sentences, i, want), "named": True} if named(i) else shown(sentences, i, want) for i in order[:count]
    ]


def drawn(text: str) -> bool:
    """Whether this is no sentence, but what a picture made of letters leaves in the text of a PDF: a chess board, "8
    0Z0Z0Z0Z 7 Z0Z0Z0Z0 ...". The numbers of its rows are found in many a phrase."""
    words = re.findall(r"\w+", text)
    squares = [
        word
        for word in words
        if len(runs := re.findall(r"\d+|\D+", word)) > 4 and len({run for run in runs if run.isdecimal()}) == 1
    ]
    return len(squares) > max(2, sum(word.isalpha() and len(word) > 2 for word in words))


def shown(sentences: list[dict], i: int, want: set[str]) -> dict:
    text = sentences[i]["text"].replace(GAP, "")
    return {
        "n": i,
        "text": text,
        "words": [[m.start(), m.end()] for m in TOKEN.finditer(text) if key_of(m.group()) in want],
        **{key: value for key, value in sentences[i].items() if key != "text"},
    }


def find(said: str, sentences: list[dict], count: int = MOST) -> list[dict]:
    """The sentences of a source that hold every one of the words that the person typed, each the beginning of a word
    there, in the order of the source, as `places` gives them."""
    want, out = [plainly(word) for word in re.findall(r"[\w.]*\w", on_the_line(said))], []
    for i in range(len(sentences)) if want else ():
        one = shown(sentences, i, set())
        text = on_the_line(one["text"])
        spans = [
            [m.start(), m.end()]
            for m in re.finditer(r"\w+(?:\.\w+)*", text)
            if plainly(m.group()).startswith(tuple(want))
        ]
        if all(any(plainly(text[a:b]).startswith(word) for a, b in spans) for word in want):
            out.append({**one, "words": spans})
    return out[:count]


def jump(sentences: list[dict], i: int, want: set[str]) -> str:
    """The words by which the browser finds a sentence on its page, written as the end of an address (":~:text=..."): 5
    to 8 in a row from a piece of it where nothing was left out, that stand once in the source, with the fewest quotes
    and hyphens, which pages write in several ways, and the most of the phrase's words; "" if it has no such piece."""
    whole = "\n".join(one["text"].lower() for one in sentences)
    best: tuple = ()
    pieces = sentences[i]["text"].split(GAP)
    for n, piece in enumerate(pieces):
        words = piece.split()
        if words and n and piece[0].isalnum():  # what was left out may touch the word: "years" and the "1" of a source
            words = words[1:]
        if words and n < len(pieces) - 1 and piece[-1].isalnum():
            words = words[:-1]
        runs, run = [], []
        for word in words + [""]:
            if PLAIN.fullmatch(word):
                run.append(word)
            else:
                runs.append(run)
                run = []
        for run in runs:
            for size in range(min(WORDS[1], len(run)), 2, -1):
                for at in range(len(run) - size + 1):
                    said = " ".join(run[at : at + size]).strip(MARKS)
                    rank = (
                        min(size, WORDS[0]),
                        whole.count(said.lower()) == 1,
                        -len(re.findall(r"[^\w\s,]", said)),
                        sum(key_of(re.sub(r"\W", "", word)) in want for word in run[at : at + size]),
                        -abs(size - 7),
                    )
                    if not best or rank > best[0]:
                        best = (rank, said)
    if not best:
        return ""
    return ":~:text=" + quote(best[1], safe="").replace("-", "%2D")


def from_file(name: str, data: bytes) -> dict:
    """A source that the person gave as a file: its sentences, each of a PDF with its page, and the numbers printed on
    the pages. A gap stands where the reader of files changed something: a raised number, a word joined at a line's end.
    A page that the person saved is read as one of the web is."""
    given = {"where": "a file you gave", "file": name}
    if is_html(name, data):
        text = parse_html(decoded(data)).text
        if not text.strip():
            raise documents.DocumentError(f"{name}: no text in it")
        return {
            key: value
            for key, value in as_text({"outcome": "read", "text": text, "url": ""}, "full text").items()
            if key != "url"
        } | {**given, "kind": "html", "numbers": []}
    reading = documents.read(name, data)
    text, pages, last = [], [], None
    for i, letter in enumerate(reading.text if reading.at else ""):
        place = reading.at[i]
        inside = letter.isalnum() and i > 0 and (reading.text[i - 1].isalnum() or reading.text[i - 1] == "-")
        if last is not None and (place == documents.ABOVE != last or inside and apart(reading, last, place)):
            text.append(GAP)
            pages.append(-1)
        text.append(letter)
        pages.append(reading.places[place][0] if place >= 0 else -1)
        last = place
    kind = "pdf" if reading.pages else "docx" if data[:4] == b"PK\x03\x04" else "text"
    return {
        "outcome": "read",
        "cut": CUT,
        "part": "full text",
        **given,
        "kind": kind,
        "numbers": reading.numbers,
        "sentences": cut("".join(text) or reading.text, pages, entries(reading)),
        "sha256": hashlib.sha256(reading.text.encode("utf-8")).hexdigest(),
    }


def of_pdf(data: bytes) -> dict:
    """A PDF that a site has, read as one that the person gives is; {} where it cannot be, for it is a scan, say."""
    with contextlib.suppress(Exception):  # whatever is wrong with it, it is still a copy that the person can open
        return {
            key: value for key, value in from_file("copy.pdf", data).items() if key not in ("part", "where", "file")
        }
    return {}


def is_it(item: dict, title: str) -> bool:
    """Whether a file holds the work of this title, as far as its first sentences tell; True where that cannot be said."""
    want = words(title)
    return len(want) < 3 or len(want & words(" ".join(one["text"] for one in item["sentences"][:40]))) >= 0.6 * len(
        want
    )


def apart(reading: documents.Reading, one: int, other: int) -> bool:
    """Whether two letters of one word stand on different lines."""
    if one < 0 or other < 0:
        return False
    (page, _, top, _, bottom), after = reading.places[one], reading.places[other]
    return after[0] != page or after[2] >= bottom or after[4] <= top


def pages_named(numbers: list[str], said: str) -> set[int]:
    """The pages, from 0, whose printed numbers are those that the author names, "45" or "45-47"; none if the source has
    no such pages."""
    found = [int(n) for n in re.findall(r"\d+", said or "")]
    if not found:
        return set()
    first, last = found[0], found[-1]
    if last < first:  # 1045-7
        last = int(str(first)[: -len(str(last))] + str(last))
    return (
        {i for i, n in enumerate(numbers) if n.isdecimal() and first <= int(n) <= last} if last - first < 100 else set()
    )


# ---- the sources, in the background
# ------------------------------------------------------------------------------------


class Reader:
    """Reads sources ahead. `keep(key, item)` is called with each one that was read, from its thread. What a service or
    a site did not answer is asked again after `patience` seconds, three times at most."""

    def __init__(
        self,
        contact: str,
        openalex_key: str = "",
        works: Works | None = None,
        web: Web | None = None,
        keep=None,
        patience: float = 120.0,
    ):
        self.works, self.web = works or Works(contact, openalex_key), web or Web(HOMEPAGE)
        self.keep = keep or (lambda key, item: None)
        self.items: dict[str, dict] = {}
        self.order: dict[str, float] = {}
        self.waiting: dict[str, dict] = {}  # the sources whose turn has not come
        self.late: dict[str, tuple] = {}  # those to be asked again, and what is known of them so far
        self.tries: dict[str, int] = {}
        self.patience, self.stopped = patience, False
        self.lock = threading.RLock()
        self.asked = self.workers = 0

    def want(self, key: str, source: dict, order: float) -> None:
        """A source is to be read; one that is known, or on its way, is left as it is."""
        with self.lock:
            self.order[key] = min(order, self.order.get(key, order))
            if key in self.items:
                return
            self.items[key], self.waiting[key] = {"state": "waiting"}, source
            self._one_more()

    def take(self, key: str, item: dict) -> None:
        """A source that was read before, or given by the person."""
        with self.lock:
            self.items[key] = item
            self.waiting.pop(key, None)

    def first(self, key: str) -> None:
        """The person has just asked for it: it goes before all the others."""
        with self.lock:
            self.asked += 1
            self.order[key] = -float(self.asked)
            if key in self.waiting:  # everybody is busy: one more for it
                self._one_more(AT_ONCE + self.asked)

    def stop(self) -> None:
        """Nothing more is begun."""
        with self.lock:
            self.stopped = True
            self.waiting.clear()

    def forget(self, key: str) -> None:
        with self.lock:
            for known in (self.items, self.waiting, self.tries):
                known.pop(key, None)

    def known(self, key: str) -> dict:
        with self.lock:
            return self.items.get(key, {"state": "none"})

    def _one_more(self, most: int = 0) -> None:
        if self.workers < (most or AT_ONCE):
            self.workers += 1
            threading.Thread(target=self._work, daemon=True, name="source").start()

    def _work(self) -> None:
        while True:
            with self.lock:
                if not self.waiting:
                    self.workers -= 1
                    return
                key = min(self.waiting, key=lambda k: self.order[k])
                source, mine = self.waiting.pop(key), self.items[key]
                if mine["state"] != "done":  # what is asked again stays as it is until then
                    mine = self.items[key] = {"state": "reading"}
            RANK.of = lambda key=key: self.order.get(key, 0.0)
            started = time.monotonic()

            def tell(so_far: dict, key=key) -> None:
                nonlocal mine
                with self.lock:
                    if self.items.get(key) is mine and mine["state"] != "done":
                        mine = self.items[key] = {**so_far, "state": "reading"}

            try:
                item = self.look(source, tell)
            except Exception as error:  # one source that breaks the reading of it is that source's trouble alone
                item = {"outcome": "error", "note": f"{type(error).__name__}: {error}"[:200]}
            item.update(state="done", seconds=round(time.monotonic() - started, 1))
            with self.lock:
                if self.items.get(key) is not mine:  # removed, or given by hand meanwhile
                    continue
                if mine.get("sentences") and not item.get("sentences"):
                    item = mine
                self.items[key] = item
                if {item["outcome"], item.get("without")} & AGAIN or item.get("unreached") or item.get("missed"):
                    self._later(key, source, item)
            # the disk is full, say: what was read is known until SaysWhere stops, and the others go on
            with contextlib.suppress(Exception):
                self.keep(key, item)

    def _later(self, key: str, source: dict, item: dict) -> None:
        self.tries[key] = self.tries.get(key, 0) + 1
        if self.tries[key] <= 3 and not self.stopped:
            self.late[key] = source, item
            if len(self.late) == 1:
                threading.Thread(target=self._once_more, daemon=True).start()

    def _once_more(self) -> None:
        time.sleep(self.patience)
        with self.lock:
            late, self.late = self.late, {}
            self.works.wake(spent=False)  # or a try that comes while a silent service is left alone would ask nobody
            for key, (source, item) in late.items():
                if self.items.get(key) is item and not self.stopped:  # neither removed nor given by hand meanwhile
                    self.waiting[key] = source
                    self._one_more()

    def identify(self, source: dict) -> tuple[dict, dict, str]:
        """What a source is, before its text is looked for: what is told of it, with an "outcome" where the way ends
        here; the work; and an address of its own that may be read."""
        ids, entry, titled = dict(source.get("ids") or {}), source["text"], bool(source.get("titled"))
        address = source.get("address") or next(iter(ADDRESS.findall(entry)), "").rstrip(".,;)")
        address = clean(address if "://" in address or not address else f"https://{address}") or ""
        reads = titled or citations.is_reference(ADDRESS.sub(" ", entry))
        # The words of an entry of the list go out unasked, and of what a reference manager wrote. Whatever else reads
        # like a
        # reference is the manuscript's own text: the title of an unpublished paper, an interview in a footnote. The
        # person
        # sees it word for word and says whether it may be looked up; to agree to an address is to agree to that alone.
        described = reads and bool(
            source.get("listed") or source.get("managed") or source.get("agreed") and not address
        )
        if not ids and not address and not described:
            return {"outcome": "unasked", "query": sent(entry)} if reads else {"outcome": "not-asked"}, {}, ""
        work = self.works.known(ids, entry, titled) if ids or described else {"ids": {}}
        told, known = told_of(work), work["ids"] or work.get("by")
        if not known and address:  # its owner, who may be the author, would see who reads
            return (
                {**told, "found": True, "link": address, **({} if source.get("agreed") else {"outcome": "address"})},
                work,
                address,
            )
        if not known:
            return (
                {
                    **told,
                    **(
                        {"outcome": "error", "note": work["unreached"]}
                        if work["unreached"]
                        else {"outcome": "not-found"}
                    ),
                },
                work,
                "",
            )
        return {**told, **({} if work["found"] else {"outcome": "not-found"})}, work, ""

    def look(self, source: dict, tell=lambda so_far: None) -> dict:
        """What a source is, and its text: the work ("found", "why", "other", "notices", "retracted", "title", "link"),
        then "outcome": "read" with "sentences", "part" and "url", or why there is no text."""
        item, work, address = self.identify(source)
        if "outcome" in item:
            return item
        if address:
            page = self.web.read(address, of_pdf)
            return {
                **item,
                "title": page.get("title", ""),
                **as_text(page, "full text" if "sentences" in page else "web page"),
            }
        about, entry = lambda: told_of(work), source["text"]
        tell(item)
        full = self.works.at_pmc(work, "" if work.get("by") else entry)
        tell(about())
        if full:
            return {**about(), **as_text({**full, "outcome": "read"}, "full text"), "where": full["where"]}
        arxiv, copies = work["ids"].get("arxiv"), {"access": "open", "pages": [], "pdf": ""}
        page = self.web.read(f"{ARXIV}/html/{arxiv}") if arxiv else {"outcome": ""}
        refused, tried = page["outcome"].startswith("refused"), {"outcome": ""}
        if page["outcome"] != "read":
            copies = self.works.open_copies(work)
        for one in copies["pages"]:
            if page["outcome"] == "read":
                break
            at_arxiv = re.search(r"arxiv\.org/abs/([\w./-]+)", one)
            page = self.web.read(f"{ARXIV}/html/{at_arxiv[1]}" if at_arxiv else one, of_pdf)
            if "sentences" in page and not is_it(page, work["title"]):  # a cover, say, or an annex
                page, tried = {"outcome": "pdf"}, page
            refused = refused or page["outcome"].startswith("refused")
        text = as_text(page, "full text")

        def length(item):
            return sum(len(one["text"]) for one in item.get("sentences", ()))

        size = length(text)
        if size >= WHOLE:
            return {**about(), **text, "where": urlsplit(text["url"]).netloc, "pdf": copies["pdf"]}
        # What a site does not let programs read is not taken by another door either, unless its licence is open.
        kept = (
            self.works.kept_text(copies["kept"])
            if copies.get("kept") and (copies["free"] or not refused)
            else {"outcome": ""}
        )
        out_of_pdf = as_text({**kept, "url": copies["pdf"] or work.get("link") or ""}, "full text")
        if length(out_of_pdf) > max(size, len(work["abstract"])):
            return {**about(), **out_of_pdf, "where": "OpenAlex, out of its PDF", "pdf": copies["pdf"]}
        if pdf := copies["pdf"] or arxiv and f"{ARXIV}/pdf/{arxiv}":
            tried = self.web.read(pdf, of_pdf)
            own = as_text(tried, "full text")
            if length(own) > max(size, len(work["abstract"])) and is_it(own, work["title"]):
                return {**about(), **own, "where": f"a PDF at {urlsplit(own['url']).netloc}", "pdf": pdf}
        if kept["outcome"] == "allowance":
            why = "allowance"
        elif copies["access"] == "closed":
            why = "closed"
        elif copies["pdf"] or page["outcome"] == "pdf":
            why = tried["outcome"] if tried["outcome"] in AGAIN else "only-pdf"
        elif page["outcome"] in ("", "read"):
            why = "error" if work.get("unreached") else "no-copy"
        else:
            why = page["outcome"]
        note = (tried if why in (tried["outcome"], "only-pdf") else page).get("note") or (
            why == "error" and work.get("unreached")
        )
        out = {
            **about(),
            "pdf": copies["pdf"],
            "outcome": why,
            **({"note": note} if note else {}),
            **({"barred": tried["outcome"] or "pdf"} if why == "only-pdf" else {}),
        }
        if size > len(work["abstract"]):  # a page of the paper, which holds little more than its abstract
            out.update(text, part="web page", where=urlsplit(text["url"]).netloc, without=why)
        elif work["abstract"]:
            pmid = work["ids"].get("pmid")
            url = (
                f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/"
                if pmid
                else f"https://arxiv.org/abs/{arxiv}"
                if arxiv
                else work["link"]
            )
            out.update(as_text({"outcome": "read", "text": work["abstract"], "url": url}, "abstract"), without=why)
        return out


def told_of(work: dict) -> dict:
    return {key: work[key] for key in ABOUT if work.get(key)}


def as_text(page: dict, part: str) -> dict:
    """A text that was read, as its sentences; of one that was not, why."""
    if page["outcome"] != "read":
        return {key: page[key] for key in ("outcome", "note", "url") if key in page}
    if "sentences" in page:  # of a PDF, each with its page
        return {**{key: value for key, value in page.items() if key != "tried"}, "part": part}
    text = page["text"]
    # which hardly ever has any
    skip, marked = entries(documents.Reading(text, end=len(text))), page.get("marked", False) or part == "abstract"
    return {
        "outcome": "read",
        "cut": CUT,
        "part": part,
        "url": page["url"],
        "sentences": cut(text, skip=skip, marked=marked),
        "sha256": page.get("sha256") or hashlib.sha256(text.encode("utf-8")).hexdigest(),
    }
