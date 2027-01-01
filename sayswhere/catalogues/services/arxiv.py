# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 SergeyChere
"""arXiv, and DataCite, which has the DOIs of all its papers and is asked when arXiv does not answer; and for what else
has a DOI of DataCite."""

from __future__ import annotations

import itertools
import re
import xml.etree.ElementTree as ElementTree
from urllib.parse import quote, urlencode

from ...text import Worded
from ..questions import Question, long_words, phrases
from .addresses import Manners
from .catalogue import Record
from .service import Client, Service
from .titles import in_words, without_tags

ATOM = "{http://www.w3.org/2005/Atom}"
FEW, MANY = 5, 50  # papers in an answer: to a search, and to a loose one
WORDS = 8  # of a title that are asked for beside its people, the longest
NOTHING = {"title": "", "abstract": ""}
WRITTEN = frozenset(  # of the kinds of things that DataCite knows
    "Text Preprint JournalArticle ConferencePaper Book BookChapter Dissertation Report DataPaper".split()
)


class Arxiv(Client):
    name = "arXiv"

    def __init__(self, address: str, datacite: DataCite, manners: Manners):
        # it asks for three seconds between requests, one at a time
        self.service = Service(self.name, manners, pauses=25)
        self.address, self.datacite = address, datacite
        self.services = self.service, datacite.service

    def can_be_asked(self, question: Question) -> bool:
        return question.has_title

    def candidates(self, question: Question) -> list[Record]:
        return self.titled(question.title)

    def titled(self, title: str) -> list[Record]:
        said, same = (" OR ".join(f'{field}:"{one}"' for one in phrases(title)) for field in ("ti", "titles.title"))
        return self._search(said, same)

    def of_people(self, question: Question) -> list[Record]:
        """The papers that two of these people have signed, or the only one, those first whose titles have the most of
        this one's words."""
        said = sorted(long_words(question.title), key=lambda word: (-len(word), word))[:WORDS]
        if not said:
            return []
        signed = _any_two([f'au:"{name}"' for name in question.people])
        made = _any_two(["creators.name:(" + " AND ".join(name.split()) + ")" for name in question.people])
        return self._search(
            f"({signed}) AND ({' OR '.join(f'ti:{word}' for word in said)})",
            f"({made}) AND titles.title:({' OR '.join(said)})",
        )

    def with_words(self, question: Question) -> list[Record]:
        """The papers whose titles have the most of the words of this one."""
        said = long_words(question.title)
        if len(said) < 2:
            return []
        return self._search(" OR ".join(f"ti:{word}" for word in said), f"titles.title:({' OR '.join(said)})", MANY)

    def numbered(self, number: str) -> Record | None:
        """A paper by its number; without an abstract if there is none with it; None if nobody answers, for that
        DataCite has no such number says nothing: the paper may be of today."""
        found = self._feed({"id_list": number}).find(f"{ATOM}entry")
        if self.trouble:
            return self.datacite.numbered(number)
        return NOTHING if found is None else record_of(found)

    def _search(self, said: str, same: str, most: int = FEW) -> list[Record]:
        """What arXiv has for a question. Now and then it answers nobody, for too many ask; then DataCite is asked the
        `same`, more slowly."""
        entries = self._feed({"search_query": said, "max_results": str(most)}).iterfind(f"{ATOM}entry")
        found = [one for entry in entries if (one := record_of(entry))["title"] not in ("", "Error")]
        if self.trouble:
            found = self.datacite.search(same, most)
            self.service.trouble = self.datacite.trouble and self.trouble
        return found

    def _feed(self, query: dict) -> ElementTree.Element:
        """An answer of arXiv; an empty one where there is none."""
        status, body = self.service.get(f"{self.address}?{urlencode(query)}", "application/atom+xml", none=(400, 404))
        try:
            return ElementTree.fromstring(body) if status == 200 else ElementTree.Element("none")
        except ElementTree.ParseError:
            self.service.trouble = Worded("{0} gave an answer that cannot be read", self.service.name)
            return ElementTree.Element("none")


class DataCite(Client):
    name = "DataCite"

    def __init__(self, address: str, manners: Manners):
        self.service = Service(self.name, manners, at_once=3, timeout=60.0)  # it takes its time over a title
        self.services = (self.service,)
        self.address = address

    def search(self, query: str, most: int) -> list[Record]:
        params = {
            "query": query,
            "client-id": "arxiv.content",
            "sort": "relevance",
            "page[size]": str(most),
            "fields[dois]": "doi,titles,creators,publicationYear,descriptions",
        }
        _, data = self.service.json(f"{self.address}/dois?{urlencode(params)}", "data")
        return [one for item in data.get("data") or [] if (one := of_datacite(item))["title"]]

    def numbered(self, number: str) -> Record | None:
        return self.registered(f"10.48550/arXiv.{number}")

    def registered(self, doi: str) -> Record | None:
        """What has a DOI that DataCite has given out; None where there is none such, or no answer."""
        _, data = self.service.json(f"{self.address}/dois/{quote(doi, safe='/')}", "data")
        return of_datacite(data["data"]) if data else None


def _any_two(who: list[str]) -> str:
    return " OR ".join([f"({one} AND {other})" for one, other in itertools.combinations(who, 2)] or who)


def record_of(entry: ElementTree.Element) -> Record:
    def text(name: str) -> str:
        return " ".join((entry.findtext(f"{ATOM}{name}") or "").split())

    people = [" ".join((one.findtext(f"{ATOM}name") or "").split()) for one in entry.iterfind(f"{ATOM}author")]
    return {
        "title": in_words(text("title")),
        "author": people[0].split()[-1] if people and people[0] else "",
        "people": people,
        "year": int(text("published")[:4]) if text("published")[:4].isdecimal() else None,
        "kind": "preprint",
        "ids": {"arxiv": re.sub(r"v\d+$", "", text("id").rsplit("/abs/", 1)[-1])},
        "abstract": text("summary"),
    }


def of_datacite(item: dict) -> Record:
    """What DataCite says of a paper of arXiv, or of another work; "data" is the kind of what is no text."""
    said = item.get("attributes") or {}
    people = [_name_of(one) for one in said.get("creators") or []]
    year, doi = str(said.get("publicationYear") or ""), str(said.get("doi") or "").lower()
    abstracts = [one for one in said.get("descriptions") or [] if one.get("descriptionType") == "Abstract"]
    at_arxiv, kind = doi.partition("/arxiv.")[2], (said.get("types") or {}).get("resourceTypeGeneral")
    return {
        "title": in_words(str((said.get("titles") or [{}])[0].get("title") or "")),
        "author": people[0].split(",")[0] if people else "",
        "people": people,
        "year": int(year) if year.isdecimal() else None,
        "kind": "preprint" if at_arxiv else "article" if kind in WRITTEN else "data",
        "ids": {"arxiv": at_arxiv} if at_arxiv else {"doi": doi},
        "abstract": without_tags(str(abstracts[0].get("description") or "")) if abstracts else "",
    }


def _name_of(creator: dict) -> str:
    if creator.get("familyName"):
        return f"{creator['familyName']}, {creator.get('givenName') or ''}".strip()
    return str(creator.get("name") or "")
