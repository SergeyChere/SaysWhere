# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Cited works, looked for in all catalogues."""

from __future__ import annotations

import html
import itertools
import re
import time
import xml.etree.ElementTree as ElementTree
import zlib
from urllib.parse import quote, urlencode

from ..files import listed, paper_text
from ..references import (
    ABBREVIATED,
    NO_DOI,
    compare,
    differs,
    else_meant,
    elsewhere,
    families,
    heavy,
    is_bare,
    is_misspelt,
    is_paper,
    journal_in,
    link_of,
    mended,
    never_listed,
    of_physics,
    place_alone,
    place_in,
    same_hands,
    same_signers,
    same_year,
    signer,
    signers,
    title_at,
    title_in,
    unspoilt,
    whole,
    year_in,
)
from ..text import REF, plainly
from .agreement import same_place
from .matching import in_latin, is_it, is_its_title, is_other, nearness, same_hand
from .placing import another, in_its_place, in_that_place, is_in_another_journal, is_unlike, on_that_page, stands_there
from .questions import MANY, MOST, NO_PAPER, PRINTS, SELECT, WORD, phrases, sent, words
from .records import ATOM, about, as_work, of_arxiv, of_datacite, of_openalex, of_openlibrary, of_pmc, without_tags
from .service import MAX_ANSWER, Service

RETRACTS = {"retraction", "withdrawal", "removal"}


class Works:
    """Cited works, by their identifiers or their references: what they are, their notices, and their text when it is
    open."""

    def __init__(
        self,
        contact: str,
        openalex_key: str = "",
        crossref: str = "https://api.crossref.org",
        europepmc: str = "https://www.ebi.ac.uk/europepmc/webservices/rest",
        arxiv: str = "https://export.arxiv.org/api/query",
        openalex: str = "https://api.openalex.org",
        handles: str = "https://doi.org/api/handles",
        content: str = "https://content.openalex.org",
        openlibrary: str = "https://openlibrary.org",
        datacite: str = "https://api.datacite.org",
        ncbi: str = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils",
        pause: float = 0.12,
        proxies: dict | None = None,
    ):
        self.crossref, self.europepmc, self.arxiv, self.openalex, self.handles, self.content = (
            crossref,
            europepmc,
            arxiv,
            openalex,
            handles,
            content,
        )
        self.openlibrary, self.datacite, self.ncbi = openlibrary, datacite, ncbi
        self.openalex_key, self.mail = openalex_key, contact if "@" in contact and "://" not in contact else ""
        # Crossref lets one who names an e-mail ask for ten works a second and three searches, three at once; arXiv asks
        # for
        # three seconds between requests, one at a time.
        self.at_crossref, self.at_europepmc, self.texts, self.at_openalex, self.at_doi, self.at_content = (
            Service(name, contact, pause, 3, proxies)
            for name in ("Crossref", "Europe PMC", "Europe PMC", "OpenAlex", "doi.org", "OpenAlex")
        )
        self.at_datacite = Service("DataCite", contact, pause, 3, proxies, 60.0)  # it takes its time over a title
        self.at_ncbi = Service("PubMed Central", contact, 3 * pause, 1, proxies)
        self.spent = 0.0  # until when the free allowance of texts is taken to be used up
        self.searches, self.at_arxiv, self.at_openlibrary = (
            Service(name, contact, times * pause, 1, proxies)
            for name, times in (("Crossref", 3), ("arXiv", 25), ("Open Library", 9))
        )

    # ---- what a work is ---------------------------------------------------------------------------------------------

    def wake(self, spent: bool = True) -> None:
        """Another try: a service that failed is asked again at once; and with `spent`, when the person wants it, also
        the one whose free allowance is used up."""
        self.spent = 0.0 if spent else self.spent
        for one in (
            self.at_crossref,
            self.searches,
            self.at_doi,
            self.at_europepmc,
            self.texts,
            self.at_arxiv,
            self.at_openalex,
            self.at_openlibrary,
            self.at_datacite,
            self.at_ncbi,
            self.at_content,
        ):
            one.failed = 0

    def resolve(self, ids: dict, entry: str = "", titled: bool = False) -> dict:
        """A work: its identifiers, its title, its notices and whether it was retracted. "found" is False for a
        reference that matched nothing, and for a DOI that does not exist ("why"); "other" says that the reference
        describes another work than its DOI; "unreached" which service did not answer. `titled`: the reference is a
        title and no more."""
        work = {
            "ids": dict(ids),
            "title": "",
            "notices": [],
            "retracted": False,
            "found": True,
            "open": False,
            "abstract": "",
            "unreached": "",
        }
        ids = work["ids"]
        if not ids:
            self._look_up(work, entry, titled)
        if ids.get("doi"):
            self._crossref(work, entry, titled)
            work["unreached"] = self.at_crossref.trouble
            if work.get("crossref") == 404:  # not at Crossref: at another agency (DataCite, say), or nowhere
                status, data = self.at_doi.json(f"{self.handles}/{quote(ids['doi'], safe='/')}", "responseCode")
                work["unreached"] = self.at_doi.trouble
                if status == 404 or data.get("responseCode") == 100:
                    work["found"], work["why"] = False, "no such DOI"
            longer = mended(entry, ids["doi"]) if not work["found"] or work.get("other") else ""
            # before anything is said against it
            for doi in [*([longer] if longer else []), *(else_meant(ids["doi"]) if not work["found"] else [])]:
                again = self.resolve({**ids, "doi": doi}, entry)
                if again["found"] and not again.get("other") and not again["unreached"]:
                    return again
        work["link"] = work.get("link") or link_of(ids)
        return work

    def known(self, ids: dict, entry: str = "", titled: bool = False) -> dict:
        """A work as `resolve` gives it, and what PubMed and arXiv say of their numbers: all that is told of a reference
        without its text."""
        entry = unspoilt(entry)
        work = self.resolve(ids, entry, titled)
        said = "" if work.get("by") else entry
        if not work["title"] and (work["ids"].get("pmid") or work["ids"].get("pmcid")):
            self.at_pmc(work, said)
        if work["ids"].get("arxiv") and not work["abstract"]:
            self.at_arxiv_api(work, said)
        return work

    def _look_up(self, work: dict, entry: str, titled: bool) -> None:
        """The work of a reference that gives no number: one with nearly all the words of its title in the reference,
        and its first author and year; or, at Crossref, one with the same author, journal, year, volume and first page.
        One service is asked after another until one has it, and has it signed as the reference has it. If none has it,
        there may be mistakes in it, and each is asked once more, in another way (`_look_closer`). What comes near and
        is not it is told ("near", and two more, "also"): one that is known by its letters alone, with mistakes of the
        pen in its title, is not taken for it before the person says so."""
        title, best, near, asked, like = entry if titled else title_in(entry), None, [], [], []

        def weigh(one: dict, at: str, of_many: bool = False) -> None:
            """Whether a record is the work, and the best of those that are: the one that stands where the reference
            says, then one that was printed elsewhere, for of a preprint nothing is known; or whether it is only near.
            `of_many`: one of a great number, so that one with a common name and with words that stand somewhere in the
            reference may be there by chance."""
            nonlocal best
            if is_it(one, entry, titled) and (not of_many or is_its_title(one["title"], entry)):
                best = min(
                    filter(None, (best, {**one, "by": "title"})),
                    key=lambda one: (
                        heavy(one["differs"]),
                        2 if (there := elsewhere(one, entry)) is None else bool(there),
                        not on_that_page(one, entry),
                        differs(one["differs"]),
                    ),
                )
            elif not titled:
                near.append((nearness(one, entry), -len(near), {**one, "at": at}))

        for name, service, ask in (
            ("Crossref", self.searches, lambda: self.has_crossref(entry)),
            ("arXiv", self.at_arxiv, lambda: self.has_arxiv(title)),
            ("OpenAlex", self.at_openalex, lambda: self.has_openalex(title)),
            ("Europe PMC", self.at_europepmc, lambda: self.has_pmc(title)),
            (
                "Open Library",
                self.at_openlibrary,
                lambda: self.has_openlibrary(title, "" if titled else signer(entry, title)),
            ),
        ):
            service.state.trouble = ""
            if name == "OpenAlex" and not self.openalex_key or len(words(entry if name == "Crossref" else title)) < 2:
                asked += [name] * (name == "Crossref")
                continue
            records = ask()
            if service.trouble and name == "Crossref":
                work["unreached"] = service.trouble
                return
            if service.trouble:
                work["missed"] = [*work.get("missed", ()), name]
                continue
            asked.append(name)
            for one in records:
                one["differs"] = {} if titled else compare(one, entry)
                weigh(one, name)
            if (
                name == "Crossref"
                and not titled
                and (there := another([one for one in records if stands_there(one, entry)], entry, is_other))
            ):
                work["there"] = there
            if name == "Crossref" and not best and not titled:
                best, like = in_that_place(records, entry, title), records
            if best and not heavy(best["differs"]):
                break
        if (
            not best
            and not titled
            and not (near and max(near)[0])
            and (people := families(entry, title))
            and "arXiv" in asked
        ):
            # another title of the same people, or this one, which the search has cut in another way: "133-Billion"
            for one in self.has_arxiv_of(people, title):
                one["differs"] = compare(one, entry)
                weigh(one, "arXiv")
        twin = not best and bool(near and max(near)[0]) and not max(near)[2]["differs"].get("title")
        if not (best or titled or twin or work.get("missed") or work.get("there")):
            self.at_crossref.state.trouble = self.searches.state.trouble = ""
            records = self.of_its_place(entry, title)
            best, like = in_that_place(records, entry, title), [*like, *records]
            there = (
                {} if best else another([one for one in records if title or stands_there(one, entry)], entry, is_unlike)
            )
            silent = ["Crossref"] * bool(self.at_crossref.trouble or self.searches.trouble)
            name, year, volume, page = ("", 0, "", 0) if title or best or there or silent else place_alone(entry)
            # of the papers of that journal and year, those of the volume: Crossref finds no page by where it begins,
            # "1073-89"
            if name and page > 1:
                _, records, silent = self.has_journal(name, year, f"{volume} {page}", MOST)
                best = in_that_place(records, entry, title)
                there = {} if best else another([one for one in records if stands_there(one, entry)], entry, is_unlike)
            work.update({"missed": silent} if silent else {"there": there} if there else {})
        if title and not (best or titled or twin or work.get("missed") or never_listed(entry)):
            for one in self._look_closer(work, entry, title):
                weigh(one, one["at"], of_many=True)
        if (
            best
            and heavy(best["differs"])
            and any(
                one["differs"].get("title") and not heavy(one["differs"]) and is_misspelt(one["title"], entry)
                for share, _, one in near
                if share
            )
        ):
            # another paper with a title like it, and other people; this one is meant, and has mistakes in it
            best = None
        # known as a preprint alone; but it was printed too, though not in the year that is given
        if best and elsewhere(best, entry) is None and not NO_DOI.search(journal_in(entry)[0]):

            def told(one):
                return "place" in one and "title" not in one and len(one.get("spelt", ())) < 2 and same_hands(one)

            best["differs"].update(
                next(({"place": one["differs"]["place"]} for *_, one in near if told(one["differs"])), {})
            )
        if not (best or title or titled) and (
            one := next((one for one in like if is_in_another_journal(one, entry)), None)
        ):
            near.append(
                (
                    1.0,
                    0,
                    {
                        **one,
                        "at": "Crossref",
                        "differs": {"place": [f"{one['journal'].split(' | ')[0]} {one['volume']}:{one['pages']}", ""]},
                    },
                )
            )
        if best:
            work.pop("journal", None)
            if elsewhere(best, entry) == []:
                work.pop("there", None)  # two notes stand on that page
            work["ids"].update({kind: number for kind, number in best["ids"].items() if number})
            work.update(
                {
                    key: best[key]
                    for key in ("title", "author", "people", "year", "by", "differs", "abstract", "openalex")
                    if key in best
                },
                link=link_of(work["ids"]) or best.get("link", ""),
            )
            return
        work.update(found=False, why="not at " + " or ".join(filter(None, (", ".join(asked[:-1]), asked[-1]))))
        # by their letters: a preprint and its print are one; a book and what is written of it are two
        told: dict[str, dict] = {}
        for share, *_, one in sorted(
            near,
            key=lambda one: (one[0], -abs(len(one[2]["people"]) - one[2]["differs"].get("of", 0)), one[1]),
            reverse=True,
        ):
            if (
                share
                and len(told) < 3
                and (letters := "".join(WORD.findall(plainly(one["title"] + one["author"])))) not in told
            ):
                number = (
                    one["ids"].get("doi")
                    or one["ids"].get("arxiv")
                    and f"arXiv:{one['ids']['arxiv']}"
                    or one["ids"].get("pmid")
                    and f"PMID: {one['ids']['pmid']}"
                )
                told[letters] = {
                    **{key: one[key] for key in ("at", "title", "year", "differs")},
                    "kind": one.get("kind", ""),
                    "take": number or "",
                    "people": one["people"][:3],
                    "more": max(0, len(one["people"]) - 3),
                    **({"signed": one["signed"]} if one.get("signed") else {}),
                    **({"misspelt": True} if one["differs"].get("title") and is_misspelt(one["title"], entry) else {}),
                }
        work.update(
            {
                name: said
                for name, said in (("near", next(iter(told.values()), None)), ("also", [*told.values()][1:]))
                if said
            }
        )
        one = work.get("near")
        if (
            not titled
            and "Europe PMC" in asked
            and (not one or one["differs"].get("title") and not one.get("misspelt"))
            and (cited := self.who_cites(entry, title))
        ):
            work["cited"] = cited

    def _look_closer(self, work: dict, entry: str, title: str) -> list[dict]:
        """What may be the work of a reference that nobody has as it is written, for there are mistakes in its title or
        in its names. Each service is asked in loose words, and for many works: Crossref for those of that year that are
        most like it, and for those of the same people, arXiv for any words of the title, Open Library for a title
        without its author; and the journal for all of that year. Which of them may be meant is seen by their letters
        (`compare.is_misspelt`). What the journal has in its place is told of the work."""
        papers, silent, year, paper = [], [], year_in(entry), is_paper(entry) or is_bare(entry)
        # a page of the web, or what an office has given out, is not there
        dated = bool(year and families(entry, title))
        for name, service, ask in (
            ("Crossref", self.searches, lambda: self.of_its_year(entry, title, year) if dated else []),
            ("Crossref", self.searches, lambda: self.of_these_people(entry, title, year) if dated else []),
            ("arXiv", self.at_arxiv, lambda: self.has_arxiv_words(title) if paper and year > 1990 else []),
            (
                "Open Library",
                self.at_openlibrary,
                lambda: self.has_openlibrary(title, "", 20) if not paper and signer(entry, title) else [],
            ),
        ):
            service.state.trouble = ""
            papers += [{**one, "at": name} for one in ask()]
            silent += [name] * bool(service.trouble)
        if not silent:
            name, dated = journal_in(entry)
            journal, printed, silent = self.has_journal(name, dated, " ".join([title, *families(entry, title)]))
            # a short name may be that of a journal which has a long one there
            if (
                name
                and not re.search(rf"\.|\b(?:{ABBREVIATED})\b", name)
                and place_in(entry)[0]
                and not journal
                and not silent
            ):
                work["unheard"] = name
            papers += [{**one, "at": journal["at"]} for one in printed]
            work.update(
                {"journal": {**journal, **(in_its_place(printed, entry) if journal["papers"] <= MOST else {})}}
                if journal
                else {}
            )
        work.update({"missed": silent} if silent else {})
        have = words(entry)

        def hands(one):
            return sum(
                bool(words(name.split(",")[0] if "," in name else name.split()[-1]) & have)
                for name in one["people"]
                if name.split()
            )

        out = [
            {**one, "differs": compare(one, entry)}
            for one in papers
            if 2 * len(have & words(one["title"])) >= len(words(one["title"]))
            or hands(one) > 1
            or is_misspelt(one["title"], entry)
        ]
        named = signers(entry, title)
        theirs = [
            {**one, "differs": {"title": [[one["title"], title]]}, "signed": share}
            for one in papers
            if one["title"] and hands(one) and same_year(one, entry) and (share := same_hand(one, entry, title, named))
        ]
        return out + [one for one in theirs if one["signed"] >= 0.7 * max(other["signed"] for other in theirs)]

    # ---- what each service has for a reference, in one form for all: title, people, year, ids
    # ----------------------------

    def has_crossref(self, entry: str) -> list[dict]:
        query = urlencode({"query.bibliographic": sent(entry), "rows": "5", "select": SELECT, **self._mail()})
        _, data = self.searches.json(f"{self.crossref}/works?{query}", "message")
        return [
            about(item)
            for item in (data.get("message") or {}).get("items") or []
            if item.get("DOI") and item.get("type") not in NO_PAPER
        ]

    def has_arxiv(self, title: str) -> list[dict]:
        return self._preprints(
            *(" OR ".join(f'{field}:"{one}"' for one in phrases(title)) for field in ("ti", "titles.title"))
        )

    def has_arxiv_of(self, people: list[str], title: str) -> list[dict]:
        """The papers at arXiv that two of these people have signed, or the only one, those first whose titles have the
        most of this one's words."""
        said = sorted(
            {word for word in WORD.findall(plainly(title)) if len(word) > 3}, key=lambda word: (-len(word), word)
        )[:8]
        if not said:
            return []

        def two(who):
            return " OR ".join([f"({one} AND {other})" for one, other in itertools.combinations(who, 2)] or who)

        signed, made = (
            [f'au:"{name}"' for name in people[:3]],
            ["creators.name:(" + " AND ".join(name.split()) + ")" for name in people[:3]],
        )
        return self._preprints(
            f"({two(signed)}) AND ({' OR '.join(f'ti:{word}' for word in said)})",
            f"({two(made)}) AND titles.title:({' OR '.join(said)})",
        )

    def has_arxiv_words(self, title: str) -> list[dict]:
        """The papers at arXiv whose titles have the most of the words of this one."""
        said = sorted({word for word in WORD.findall(plainly(title)) if len(word) > 3})
        return (
            self._preprints(" OR ".join(f"ti:{word}" for word in said), f"titles.title:({' OR '.join(said)})", 50)
            if len(said) > 1
            else []
        )

    def _preprints(self, said: str, same: str, most: int = 5) -> list[dict]:
        """What arXiv has for a question. Now and then it answers nobody, for too many ask; then DataCite is asked the
        `same`, more slowly: it keeps the DOIs of all the papers of arXiv."""
        query = urlencode({"search_query": said, "max_results": str(most)})
        found = [
            one
            for entry in self._feed(f"{self.arxiv}?{query}").iterfind(f"{ATOM}entry")
            if (one := of_arxiv(entry))["title"] not in ("", "Error")
        ]
        if self.at_arxiv.trouble:
            query = urlencode(
                {
                    "query": same,
                    "client-id": "arxiv.content",
                    "sort": "relevance",
                    "page[size]": str(most),
                    "fields[dois]": "doi,titles,creators,publicationYear,descriptions",
                }
            )
            _, data = self.at_datacite.json(f"{self.datacite}/dois?{query}", "data")
            found = [one for item in data.get("data") or [] if (one := of_datacite(item))["title"]]
            self.at_arxiv.state.trouble = self.at_datacite.trouble and self.at_arxiv.trouble
        return found

    def has_openalex(self, title: str) -> list[dict]:
        query = urlencode(
            {
                "search.title": " ".join(WORD.findall(title.lower())[:25]),
                "per_page": "5",
                "select": "id,doi,ids,type,title,authorships,publication_year,primary_location",
                "api_key": self.openalex_key,
            }
        )
        _, data = self.at_openalex.json(f"{self.openalex}/works?{query}", "results")
        return [one for item in data.get("results") or [] if (one := of_openalex(item))["title"]]

    def has_pmc(self, title: str) -> list[dict]:
        """It puts the newest first, not the likest, so its halves are asked for only where the whole title is nowhere."""
        said, *halves = phrases(title)
        for some in filter(None, ([said], halves)):
            params = urlencode(
                {
                    "query": " OR ".join(f'TITLE:"{one}"' for one in some),
                    "resultType": "lite",
                    "format": "json",
                    "pageSize": "5",
                    **({"email": self.mail} if self.mail else {}),
                }
            )
            _, data = self.at_europepmc.json(f"{self.europepmc}/search?{params}", "resultList")
            if found := (data.get("resultList") or {}).get("result"):
                return [of_pmc(item) for item in found]
        return []

    def who_cites(self, entry: str, title: str) -> dict:
        """The papers that cite a work which nobody has, as far as Europe PMC can search their lists of references: how
        many give its title, the oldest of them, and what the reference has otherwise than that one. They prove nothing,
        for a mistake is copied with a reference; but a paper that was printed before there were language models has it
        from somewhere."""
        said = phrases(title)[0]
        if len(said.split()) < 5:  # "Machine learning and law" is a part of many a title
            return {}
        params = urlencode(
            {
                "query": f'REF:"{said}" AND FIRST_PDATE:[1800-01-01 TO 2100-12-31]',
                "resultType": "lite",
                "format": "json",
                "pageSize": "5",
                "sort": "FIRST_PDATE_D asc",
                **({"email": self.mail} if self.mail else {}),
            }
        )
        _, data = self.at_europepmc.json(f"{self.europepmc}/search?{params}", "resultList")
        papers = (data.get("resultList") or {}).get("result") or []
        if not papers:
            return {}
        first = of_pmc(papers[0])
        out = {
            "at": "Europe PMC",
            "papers": int(data.get("hitCount") or len(papers)),
            "since": str(papers[0].get("firstPublicationDate") or ""),
            "title": first["title"].rstrip("."),
            "people": first["people"][:3],
            "more": max(0, len(first["people"]) - 3),
            "link": link_of(first["ids"]),
        }
        if len(signers(entry, title)) < 2:  # nobody to compare
            return out
        for number in [paper["pmcid"] for paper in papers if paper.get("pmcid")][:2]:
            if its := next(
                (record for record in map(as_work, self._list_of(number)) if whole(title, record["title"])), None
            ):
                told = {} if its["cut"] else compare(its, entry)
                return {
                    **out,
                    "said": its["said"][:300],
                    **({"differs": told, "signed": its["people"]} if heavy(told) else {}),
                }
        return out

    def _list_of(self, number: str) -> list[dict]:
        """The references of an open paper."""
        try:
            return listed(body) if (body := self._file_of(number)[1]) else []
        except ElementTree.ParseError:
            return []

    def has_openlibrary(self, title: str, author: str, most: int = 5) -> list[dict]:
        query = urlencode(
            {
                "title": " ".join(WORD.findall(title.split(": ")[0])),
                **({"author": author} if author else {}),
                "limit": str(most),
                "fields": "key,title,author_name,first_publish_year",
            }
        )
        _, data = self.at_openlibrary.json(f"{self.openlibrary}/search.json?{query}", "docs")
        return [of_openlibrary(item) for item in data.get("docs") or []]

    def of_its_year(self, entry: str, title: str, year: int) -> list[dict]:
        """The fifty works at Crossref that are most like a reference, of its year and of those beside it."""
        query = urlencode(
            {
                "query.bibliographic": " ".join([title, *families(entry, title)]),
                "filter": f"from-pub-date:{year - 1},until-pub-date:{year + 1}",
                "rows": "50",
                "select": SELECT,
                **self._mail(),
            }
        )
        _, data = self.searches.json(f"{self.crossref}/works?{query}", "message")
        return [
            about(item)
            for item in (data.get("message") or {}).get("items") or []
            if item.get("DOI") and item.get("type") not in NO_PAPER
        ]

    def of_these_people(self, entry: str, title: str, year: int) -> list[dict]:
        """What the people whom a reference names have published in its year, or in those beside it, at Crossref: by
        their whole names."""
        query = urlencode(
            {
                "query.author": " ".join(word for one in signers(entry, title)[:6] for word in one.words),
                "filter": f"from-pub-date:{year - 1},until-pub-date:{year + 1}",
                "rows": "20",
                "select": SELECT,
                **self._mail(),
            }
        )
        _, data = self.searches.json(f"{self.crossref}/works?{query}", "message")
        return [
            about(item)
            for item in (data.get("message") or {}).get("items") or []
            if item.get("DOI") and item.get("type") not in NO_PAPER
        ]

    def of_its_place(self, entry: str, title: str) -> list[dict]:
        """What stands in the place that a reference gives, whatever its title: asked for by the DOI, if the journal
        makes one of the place, else by the journal, the volume and the page alone, with the names of the people. A
        reference that has no title is that already: what is like it, and more of it than before."""
        if doi := of_physics(entry):
            _, data = self.at_crossref.json(
                f"{self.crossref}/works/{quote(doi, safe='/')}" + (f"?{urlencode(self._mail())}" if self.mail else ""),
                "message",
            )
            return [about(data["message"])] if isinstance(data.get("message"), dict) else []
        if title and place_in(entry)[1] < 2:
            return []
        behind = (
            re.split(r"\b(?:doi|https?|PMID|arXiv)\b", entry[title_at(entry)[1] :], maxsplit=1, flags=re.I)[0].strip(
                " .,;"
            )
            if title
            else ""
        )
        query = urlencode(
            {
                "query.bibliographic": " ".join([*families(entry, title), behind[:150]]) if title else sent(entry),
                "rows": "20",
                "select": SELECT,
                **self._mail(),
            }
        )
        _, data = self.searches.json(f"{self.crossref}/works?{query}", "message")
        records = [
            about(item)
            for item in (data.get("message") or {}).get("items") or []
            if item.get("DOI") and item.get("type") not in NO_PAPER
        ]
        return [one for one in records if not title or stands_there(one, entry)]

    def has_journal(self, name: str, year: int, like: str = "", rows: int = 100) -> tuple[dict, list[dict], list[str]]:
        """The journal that a reference names: how many papers of that year a service has, and whether it should have
        "all" of them; the papers themselves, or of a very great number so many (`rows`) that are most `like` the
        reference; and which service did not answer. Crossref knows journals by their full names, Europe PMC those of
        medicine by their short ones as well."""

        def said(text):
            return [word for word in WORD.findall(plainly(html.unescape(text))) if word not in ("the", "and")]

        if not said(name):
            return {}, [], []
        # each of its words has to stand in the title there
        query, known = (
            " ".join(word for word in name.replace("&", " ").split() if word.lower() not in ("the", "and")),
            {},
        )
        _, data = self.at_crossref.json(
            f"{self.crossref}/journals?{urlencode({'query': query, 'rows': '20', **self._mail()})}", "message"
        )
        for one in (data.get("message") or {}).get("items") or []:
            if said(str(one.get("title") or "")) != said(name):
                continue
            printed = dict((one.get("breakdowns") or {}).get("dois-by-issued-year") or [])
            here, beside = printed.get(year, 0), [printed[near] for near in (year - 1, year + 1) if printed.get(near)]
            # or the year was registered in part
            known = {
                "at": "Crossref",
                "name": " ".join(html.unescape(one["title"]).split()),
                "year": year,
                "papers": here,
                "all": here >= max(MANY, min(beside, default=0) / 2),
            }
            if known["all"]:
                papers, known["papers"] = self.printed(one.get("ISSN") or [], year, like, here, rows)
                return known, papers, ["Crossref"] * bool(self.at_crossref.trouble)
        if self.at_crossref.trouble:
            return {}, [], ["Crossref"]
        query = urlencode(
            {
                "query": f'JOURNAL:"{" ".join(WORD.findall(name))}" AND PUB_YEAR:{year}',
                "resultType": "lite",
                "format": "json",
                "pageSize": str(MOST),
                **({"email": self.mail} if self.mail else {}),
            }
        )
        _, data = self.at_europepmc.json(f"{self.europepmc}/search?{query}", "resultList")
        here, papers = int(data.get("hitCount") or 0), (data.get("resultList") or {}).get("result") or []
        if here >= 2 * MANY:
            return (
                {"at": "Europe PMC", "name": name, "year": year, "papers": here, "all": True},
                [of_pmc(item) for item in papers] if here <= MOST else [],
                [],
            )
        return known, [], ["Europe PMC"] * bool(self.at_europepmc.trouble)

    def printed(self, issns: list[str], year: int, like: str, many: int, most: int) -> tuple[list[dict], int]:
        """The papers of a journal and a year at Crossref, and how many there are, if it counts `many` works: with some
        journals each figure is one. Where they are too many for one answer, so many (`most`) that are most `like` a
        reference. A journal has a number for what is printed and one for what is not, and its papers may know but one
        of them."""

        def ask(issn: str, rows: int, **more) -> tuple[list[dict], int]:
            query = urlencode(
                {
                    **more,
                    "filter": f"from-pub-date:{year},until-pub-date:{year},{PRINTS}",
                    "select": SELECT,
                    "rows": str(rows),
                    **self._mail(),
                }
            )
            _, data = self.at_crossref.json(f"{self.crossref}/journals/{issn}/works?{query}", "message")
            answer = data.get("message") or {}
            return [about(item) for item in answer.get("items") or []], int(answer.get("total-results") or 0)

        for issn in issns:
            papers, count = ask(issn, MOST if many <= MOST else 0)
            if many > MOST and count:
                papers, _ = (
                    ask(issn, MOST)
                    if count <= MOST
                    else ask(issn, most, **{"query.bibliographic": like})
                    if like
                    else ([], 0)
                )
            if count or self.at_crossref.trouble:
                return papers, count or many
        return [], many

    def _feed(self, url: str):
        """An answer of arXiv, as XML; an empty one where there is none."""
        status, body = self.at_arxiv.get(url, "application/atom+xml", none=(400, 404))
        try:
            return ElementTree.fromstring(body) if status == 200 else ElementTree.Element("none")
        except ElementTree.ParseError:
            self.at_arxiv.state.trouble = "arXiv gave an answer that cannot be read"
            return ElementTree.Element("none")

    def _mail(self) -> dict:
        return {"mailto": self.mail} if self.mail else {}

    def _crossref(self, work: dict, entry: str, titled_only: bool = False) -> None:
        query = urlencode(self._mail())
        status, data = self.at_crossref.json(
            f"{self.crossref}/works/{quote(work['ids']['doi'], safe='/')}" + (f"?{query}" if query else ""), "message"
        )
        message = data.get("message")
        if not isinstance(message, dict):
            work["crossref"] = status  # not registered at Crossref, or Crossref not reached
            return
        one = about(message)
        work.update(
            title=one["title"],
            author=one["author"],
            people=one["people"],
            year=one["year"],
            abstract=without_tags(str(message.get("abstract") or "")),
        )
        # Where the journal, the volume and the page agree, only a title speaks against the work: one that the reference
        # gives
        # and that is not the work's own. A title in brackets is a translation, "[On the soils of Finland]", and does
        # not.
        # behind the place stands no title, but a table may, in a PDF
        before = (
            re.match(rf"(?s).*\b{re.escape(one['volume'])}\b", entry)
            if work.get("by") == "place" and one["volume"]
            else None
        )
        left = (
            words(before[0] if before else entry)
            - words(one["title"])
            - words(one["journal"])
            - words(" ".join(a.get("family") or a.get("name") or "" for a in message.get("author") or []))
        )
        titled = (
            sum(w.isalpha() and len(w) > 3 for w in left) >= 5
            and in_latin(entry) == in_latin(one["title"])
            and not re.search(r"\[[^\[\]]{15,}\]", entry)
            and not whole(one["title"], entry)
            and not is_misspelt(one["title"], entry)
        )
        work["other"] = (
            titled and ("title" if same_signers(one, signers(entry, title_in(entry))) else True)
            if work.get("by") == "place"
            else work.get("by") != "title"
            and is_other(one, entry)
            and (titled or not same_place(one, entry, known=True))
        )
        page = {key: said for key, said in (work.get("differs") or {}).items() if key == "page"}
        work["differs"] = {} if work["other"] or titled_only else {**compare(one, entry), **page}
        if work["other"] == "title" and self.was_called_so(entry):
            work["other"], work["differs"] = False, {"printed": one["title"]}
        elif work["other"] == "title" and self.at_arxiv.trouble:
            work["missed"] = ["arXiv"]
        for update in message.get("updated-by") or []:
            kind = str(update.get("type") or "").lower().replace("-", "_")
            date = ((update.get("updated") or {}).get("date-parts") or [[]])[0]
            work["notices"].append(
                {
                    "type": kind,
                    "label": update.get("label") or kind.replace("_", " ").capitalize(),
                    "date": "-".join(f"{int(part):02d}" for part in date if isinstance(part, int)),
                    "url": link_of({"doi": str(update["DOI"]).lower()}) if update.get("DOI") else "",
                }
            )
        work["notices"].sort(key=lambda notice: notice["date"])
        for notice in work["notices"]:  # in order of time: a work reinstated after its retraction stands again
            if notice["type"] in RETRACTS or notice["type"] == "reinstatement":
                work["retracted"] = notice["type"] in RETRACTS
        work["open"] = any(
            "creativecommons.org/" in str(licence.get("URL") or "") for licence in message.get("license") or []
        )

    def was_called_so(self, entry: str) -> bool:
        """Whether arXiv has a paper with the title that a reference gives, by the people whom it names: it was given
        another one in print."""
        records = self.has_arxiv(title_in(entry))
        return any(is_it({**one, "differs": compare(one, entry)}, entry, False) for one in records)

    # ---- its text, if it is open
    # --------------------------------------------------------------------------------------

    def at_pmc(self, work: dict, entry: str = "") -> dict | None:
        """The full text of a work that PubMed Central holds as open access; None when Europe PMC has none. On the way
        the work learns its other numbers, its title, a retraction that PubMed knows of, and its abstract."""
        ids = work["ids"]
        query = (
            f"PMCID:{ids['pmcid']}"
            if ids.get("pmcid")
            else f'DOI:"{ids["doi"]}"'
            if ids.get("doi")
            else f"EXT_ID:{ids['pmid']} AND SRC:MED"
            if ids.get("pmid")
            else ""
        )
        if not query:
            return None
        params = urlencode(
            {
                "query": query,
                "resultType": "core",
                "format": "json",
                "pageSize": "1",
                **({"email": self.mail} if self.mail else {}),
            }
        )
        _, data = self.at_europepmc.json(f"{self.europepmc}/search?{params}", "resultList")
        work["unreached"] = work.get("unreached") or self.at_europepmc.trouble
        found = next(iter((data.get("resultList") or {}).get("result") or []), None)
        if not found:
            if not self.at_europepmc.trouble and not ids.get("doi") and not ids.get("arxiv"):
                work.update(found=False, why="no such number at PubMed")
            return None
        for key in ("pmcid", "pmid", "doi"):
            if found.get(key) and not ids.get(key):
                ids[key] = str(found[key]).lower() if key == "doi" else str(found[key])
        if not work["title"]:
            one = of_pmc(found)
            work.update({key: one[key] for key in ("title", "author", "people", "year")}, other=is_other(one, entry))
            work["differs"] = {} if work["other"] else compare(one, entry)
        if "Retracted Publication" in ((found.get("pubTypeList") or {}).get("pubType") or []) and not work["retracted"]:
            work["notices"].append({"type": "retraction", "label": "Retracted publication", "date": "", "url": ""})
            work["retracted"] = True
        work["link"] = work["link"] or link_of(ids)
        work["abstract"] = work["abstract"] or without_tags(str(found.get("abstractText") or ""))
        if not ids.get("pmcid") or found.get("isOpenAccess") != "Y":
            return None
        status, body, trouble = self._file_of(ids["pmcid"])
        work["unreached"] = work.get("unreached") or trouble
        try:
            title, text = paper_text(body) if status == 200 and body else ("", "")
        except ElementTree.ParseError:
            return None
        return (
            {
                "title": title or work["title"],
                "text": text,
                "where": "PubMed Central",
                "part": "full text",
                "marked": REF in text,
                "url": f"https://pmc.ncbi.nlm.nih.gov/articles/{ids['pmcid']}/",
            }
            if len(text) > 400
            else None
        )

    def _file_of(self, number: str) -> tuple[int, bytes, str]:
        """An open paper in JATS, from Europe PMC or from PubMed Central itself; and why there is none, if neither has
        answered."""
        status, body = self.texts.get(f"{self.europepmc}/{number}/fullTextXML", accept="application/xml")
        if trouble := self.texts.trouble:  # its search may answer all the same
            status, body = self.from_ncbi(number)
            trouble = self.at_ncbi.trouble and trouble
        return status, body, trouble

    def from_ncbi(self, number: str) -> tuple[int, bytes]:
        """The same file of an open paper from PubMed Central itself, for the days on which Europe PMC gives none."""
        query = urlencode(
            {
                "db": "pmc",
                "id": number.removeprefix("PMC"),
                "tool": "SaysWhere",
                **({"email": self.mail} if self.mail else {}),
            }
        )
        return self.at_ncbi.get(f"{self.ncbi}/efetch.fcgi?{query}", accept="application/xml", none=(400, 404))

    def at_arxiv_api(self, work: dict, entry: str = "") -> None:
        """An arXiv paper's title, authors and abstract, from arXiv's own API, or from DataCite when that does not
        answer; a number that arXiv does not have."""
        number = work["ids"].get("arxiv")
        found = self._feed(f"{self.arxiv}?{urlencode({'id_list': number})}").find(f"{ATOM}entry")
        one = of_arxiv(found) if found is not None else {"title": "Error", "abstract": ""}
        if trouble := self.at_arxiv.trouble:
            _, data = self.at_datacite.json(f"{self.datacite}/dois/10.48550/arXiv.{quote(number, safe='/')}", "data")
            if not data:  # that DataCite has no such number says nothing: the paper may be of today
                work["unreached"] = work.get("unreached") or trouble
                return
            one = of_datacite(data["data"])
        if not one["abstract"] or one["title"] == "Error":
            if not work["ids"].get("doi"):
                work.update(found=False, why="no such number at arXiv")
            return
        if not work["title"]:
            work.update({key: one[key] for key in ("title", "author", "people", "year")}, other=is_other(one, entry))
            work["differs"] = {} if work["other"] else compare(one, entry)
        work["abstract"] = work["abstract"] or one["abstract"]

    def open_copies(self, work: dict) -> dict:
        """Where open copies of the work are, as far as OpenAlex knows: "pages" to read and "pdf", an address that is
        only shown; "access" is open, closed or unknown; "kept", under what number OpenAlex keeps the text of a PDF of
        it, and "free", whether the licence of that lets anybody read it with a program."""
        ids = work["ids"]
        doi = ids.get("doi") or (f"10.48550/arxiv.{ids['arxiv']}" if ids.get("arxiv") else "")
        name = f"https://doi.org/{quote(doi, safe='/')}" if doi else work.get("openalex")
        if not name:
            return {"access": "unknown", "pages": [], "pdf": ""}
        data: dict = {}
        # a field that it does not know spoils the whole request
        for more in (",id,has_content", "") if self.openalex_key else ("",):
            params = {
                "select": "open_access,best_oa_location,locations,abstract_inverted_index" + more,
                **({"api_key": self.openalex_key} if self.openalex_key else {"mailto": self.mail} if self.mail else {}),
            }
            status, data = self.at_openalex.json(f"{self.openalex}/works/{name}?{urlencode(params)}", "open_access")
            if status != 400:
                break
        if self.openalex_key:  # without a key it hardly ever answers
            work["unreached"] = work.get("unreached") or self.at_openalex.trouble
        pages, pdf, access, licences = [], "", "unknown", []
        if isinstance(data.get("open_access"), dict):
            access = "open" if data["open_access"].get("is_oa") else "closed"
            for one in [data.get("best_oa_location") or {}, *(data.get("locations") or [])]:
                if one.get("is_oa", True) and one:
                    pdf = pdf or one.get("pdf_url") or ""
                    licences.append(str(one.get("license") or ""))
                    page = one.get("landing_page_url") or ""
                    if page and page not in pages and not page.lower().split("?")[0].endswith(".pdf"):
                        pages.append(page)
            index = data.get("abstract_inverted_index")
            if index and not work["abstract"]:
                placed = sorted((at, word) for word, places in index.items() for at in places)
                work["abstract"] = " ".join(word for _, word in placed)
        elif work["open"]:  # OpenAlex did not answer, but Crossref names an open licence
            access, pages = "open", [link_of({"doi": doi})]
        kept = str(data.get("id") or "").rsplit("/", 1)[-1] if (data.get("has_content") or {}).get("grobid_xml") else ""
        return {
            "access": access,
            "pages": pages[:3],
            "pdf": pdf,
            "kept": kept,
            "free": any(one.startswith(("cc", "public-domain")) for one in licences),
        }

    def kept_text(self, number: str) -> dict:
        """The text of a paper as OpenAlex keeps it, read by GROBID out of an open PDF: with the person's key a hundred
        of them a day cost nothing. "outcome" is "read", "allowance" when that is used up, or "" for no text."""
        if time.monotonic() < self.spent:
            return {"outcome": "allowance"}
        status, body = self.at_content.get(
            f"{self.content}/works/{number}.grobid-xml?{urlencode({'api_key': self.openalex_key})}",
            "application/xml",
            none=(404, 429),
        )
        if status == 429:
            self.spent = time.monotonic() + 3600
            return {"outcome": "allowance"}
        try:
            if body[:2] == b"\x1f\x8b":
                body = zlib.decompressobj(31).decompress(body, MAX_ANSWER)
            title, text = paper_text(body) if status == 200 and body else ("", "")
        except (ElementTree.ParseError, zlib.error):
            title, text = "", ""
        return {"outcome": "read", "title": title, "text": text, "marked": REF in text} if text else {"outcome": ""}
