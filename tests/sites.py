# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Web sites made up for the tests, on this computer: small pages, and stand-ins of Crossref, doi.org, Europe PMC, arXiv,
OpenAlex and Open Library, which know a few works."""

from __future__ import annotations

import gzip
import json
import re
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlsplit

from sayswhere.catalogues.works import Works
from sayswhere.net.fetch import Web
from sayswhere.sources import reader
from sayswhere.window.server import Server

CONTACT = "tests@example.org"
reader.ARXIV = "http://127.0.0.1:9"  # nothing listens there: no test reads at arXiv itself
HTML = {"Content-Type": "text/html; charset=utf-8"}
FILLER = "<p>" + "The Sun is the star at the centre of the Solar System. " * 12 + "</p>"


def html(title: str, head: str = "", body: str = FILLER) -> bytes:
    return (
        f"<!DOCTYPE html><html><head><title>{title}</title>{head}</head><body><nav>Menu Home About</nav>{body}"
        f"<script>var hidden = 1;</script><footer>Footer</footer></body></html>"
    ).encode()


class Site:
    """A web site on 127.0.0.1: routes map a path to (status, headers, body); `answer(path, query)` comes before them."""

    def __init__(self, routes: dict, answer=None):
        self.routes, self.hits = routes, []
        site = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):  # noqa: N802
                site.hits.append((self.path, time.monotonic(), self.headers.get("User-Agent", "")))
                parts = urlsplit(self.path)
                status, headers, body = (
                    answer(unquote(parts.path), {k: v[0] for k, v in parse_qs(parts.query).items()}) if answer else None
                ) or site.routes.get(self.path, (404, {}, b"not here"))
                self.send_response(status)
                for key, value in headers.items():
                    self.send_header(key, value.replace("BASE", site.base))
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        self.server = type("Near", (ThreadingHTTPServer,), {"server_bind": Server.server_bind})(
            ("127.0.0.1", 0), Handler
        )
        self.base = f"http://127.0.0.1:{self.server.server_address[1]}"
        threading.Thread(target=self.server.serve_forever, args=(0.02,), daemon=True).start()

    def paths(self) -> list[str]:
        return [h[0] for h in self.hits]

    def close(self) -> None:
        self.server.shutdown()
        self.server.server_close()


def record(
    title: str,
    author: str,
    year: int,
    journal: str = "Journal of Neurology",
    short: str = "J Neurol",
    volume: str = "5",
    page: str = "1-9",
    **more,
) -> dict:
    """A work as Crossref describes it."""
    return {
        "title": [title],
        "author": [{"family": author}],
        "issued": {"date-parts": [[year]]},
        "container-title": [journal],
        "short-container-title": [short],
        "volume": volume,
        "page": page,
        **more,
    }


def notice(kind: str, *date: int) -> dict:
    return {"DOI": "10.1000/notice", "type": kind, "label": kind.capitalize(), "updated": {"date-parts": [list(date)]}}


CROSSREF = {
    "10.1000/good": record("Aspirin and stroke: a trial", "Peto", 2018),
    "10.1000/retracted": record(
        "A study that was withdrawn", "Roe", 2015, **{"updated-by": [notice("retraction", 2019, 7, 26)]}
    ),
    "10.1000/reinstated": record(
        "A study that stands again",
        "Roe",
        2014,
        **{"updated-by": [notice("reinstatement", 2016, 3, 1), notice("retraction", 2015, 1, 2)]},
    ),
    "10.1000/closed": record(
        "A study behind a paywall",
        "Poe",
        2018,
        volume="7",
        page="33",
        **{"updated-by": [notice("correction", 2020, 5, 5)]},
    ),
    "10.1000/elsewhere": record("A study with a copy in a repository", "Lee", 2017, volume="8"),
    "10.1000/pdf": record("A study whose open copy is a file", "Kim", 2016, volume="9"),
    "10.1000/abstract": record(
        "A study with nothing but an abstract",
        "Fox",
        2013,
        volume="10",
        abstract="<jats:p>Walking after a stroke helps many people.</jats:p>",
    ),
    "10.1000/barley": record(
        "Soil acidity and the growth of barley in northern Finland", "Virtanen", 1999, "Agronomy", "Agron", "3", "44-50"
    ),
}
OPENALEX = {  # works that Crossref does not have
    "W77": {
        "id": "https://openalex.org/W77",
        "doi": None,
        "ids": {"openalex": "https://openalex.org/W77"},
        "title": "A handbook of rivers and their bridges",
        "publication_year": 1987,
        "authorships": [{"author": {"display_name": "Maria Bridge"}}],
        "primary_location": {"landing_page_url": "https://library.example.org/rivers"},
    },
    "W78": {
        "id": "https://openalex.org/W78",
        "doi": "https://doi.org/10.5281/zenodo.77",
        "ids": {},
        "title": "Counts of the rivers of the north",
        "publication_year": 2021,
        "authorships": [{"author": {"display_name": "Olga River"}}],
        "primary_location": {"landing_page_url": "https://zenodo.org/records/77"},
    },
}
PREPRINTS = {  # papers that only arXiv has: a number -> the title, the authors, the year
    "2201.00077": (
        "Paper boats that cross a lake by themselves",
        ["Mira Lindqvist", "Yuki Brandt", "Otto Fernsby", "Pilar Quist", "Ravi Ostrom"],
        2022,
    ),
    "1912.00055": ("Counting the sleeping birds of a city with a microphone", ["Anton Berg", "Wei Zhou"], 2019),
}
# how many papers of each year Crossref has, which know the second number
JOURNALS = [
    {"title": title, "ISSN": ["1000-9999", issn], "breakdowns": {"dois-by-issued-year": years}}
    for title, issn, years in (
        ("Journal of Ponds &amp; Lakes", "1000-0001", [[1997, 70], [1998, 60]]),
        (
            "The Journal of Ponds",
            "1000-0002",
            [[2021, 80], [2003, 90], [2002, 88], [2001, 12], [1998, 61], [1997, 64], [1996, 5]],
        ),
        ("Journal of Ponds", "1000-0003", [[2021, 4]]),
    )
]
BOOKS = [
    {
        "key": "/works/OL5W",
        "title": "The gardener's almanac of moss",
        "author_name": ["Hilda Fernsby"],
        "first_publish_year": 1961,
    }
]
JATS = """<?xml version="1.0"?><article><front><journal-meta><journal-title>A journal</journal-title></journal-meta><article-meta><title-group>
<article-title>Aspirin and stroke: a trial</article-title></title-group><abstract><p>We tested aspirin in 1,200 adults.</p></abstract></article-meta></front>
<body><sec><title>Results</title><p>Daily aspirin lowered the risk of stroke by a fifth over five years <xref ref-type="bibr" rid="b1">1</xref>. Bleeding was
more common in the aspirin group [<xref ref-type="bibr" rid="b1">1</xref>, <xref ref-type="bibr" rid="b2">2</xref>], see <xref ref-type="table" rid="t1">Table 2</xref>.</p>
<table-wrap><table><tr><td>not text</td></tr></table></table-wrap><p>The trial ran in Lyon and Turin, in towns where the river is wide and the winter is mild.
Nobody was asked to pay for the tablets, and the family doctors kept the lists of the patients for as long as the trial went on. The nurses called every
family twice a year. The effect was the same in men and in women, and in those who had smoked. The dose was <inline-formula>x</inline-formula> a day.</p></sec></body>
<back><ref-list><ref id="b1"><mixed-citation>An older trial.</mixed-citation></ref></ref-list></back></article>"""
TEI = """<?xml version="1.0"?><TEI xmlns="http://www.tei-c.org/ns/1.0"><teiHeader><fileDesc><titleStmt><title level="a" type="main">A study whose open copy is a file</title></titleStmt>
<sourceDesc><biblStruct><title level="j">A journal</title></biblStruct></sourceDesc></fileDesc><profileDesc><abstract><div><p><s>We asked who walks.</s></p></div></abstract></profileDesc></teiHeader>
<text><body><div><head n="1">Results</head><p><s>Walking for half an hour a day helped many people to recover their speech <ref type="bibr" target="#b0">[1]</ref>, as Poe <ref type="bibr" target="#b1">(2018)</ref>
had said, see Figure <ref type="figure" target="#f0">2</ref>.</s><s>They were asked in Lyon <ref type="bibr" target="#b0">[1]</ref>.</s><s coords="1,72.0,9.0">Nobody was asked twice.</s></p><formula>x = 1 (3)</formula></div><figure><head>Fig. 2</head><figDesc>Not text.</figDesc></figure><note place="foot">Nor is this.</note></body>
<back><div type="references"><listBibl><biblStruct><title>An older study</title></biblStruct></listBibl></div></back></text></TEI>"""
ATOM = """<?xml version="1.0" encoding="UTF-8"?><feed xmlns="http://www.w3.org/2005/Atom"><entry><id>http://arxiv.org/abs/2104.12345v6</id>
<title>Fact or Fiction: Verifying Scientific Claims</title><published>2020-04-30T00:00:00Z</published><author><name>David Wadden</name></author>
<summary>  We introduce scientific claim verification, a new task. Models trained on Wikipedia do worse on scientific claims.</summary></entry></feed>"""


ATOM_FEED = '<?xml version="1.0" encoding="UTF-8"?><feed xmlns="http://www.w3.org/2005/Atom">{}</feed>'
ATOM_ENTRY = (
    "<entry><id>http://arxiv.org/abs/{}v1</id><title>{}</title><published>{}-01-03T00:00:00Z</published>{}<summary>We"
    " made them and we watched them.</summary></entry>"
)


def at_datacite(number: str) -> dict:
    title, signed, year = PREPRINTS[number]
    return {
        "id": f"10.48550/arxiv.{number}",
        "attributes": {
            "doi": f"10.48550/arxiv.{number}",
            "titles": [{"title": title}],
            "publicationYear": year,
            "creators": [
                {
                    "name": f"{one.split()[-1]}, {one.split()[0]}",
                    "givenName": one.split()[0],
                    "familyName": one.split()[-1],
                }
                for one in signed
            ],
            "descriptions": [
                {"descriptionType": "Other", "description": "5 pages"},
                {"descriptionType": "Abstract", "description": "We made them and we watched them."},
            ],
        },
    }


class Services(Site):
    """Crossref, doi.org, Europe PMC, PubMed Central, arXiv, DataCite, OpenAlex and Open Library on one port, each under
    its own path; `more` works by their DOI, and `full`: a DOI -> the paper in JATS, which Europe PMC then has. `kept`:
    a DOI -> the paper in TEI, which OpenAlex then keeps, and `licence`, under which. `failing`: the beginning of a path
    -> the statuses, each of an answer that is none, which the next requests there get."""

    def __init__(self, open_page: str = "", more: dict | None = None, full: dict | None = None):
        self.failing: dict[str, list[int]] = {}
        self.kept: dict[str, str] = {}
        self.medline: list[dict] = []  # what only Europe PMC has, as it gives it
        # a title -> the papers in whose lists Europe PMC finds it, the oldest first
        self.citing: dict[str, list[dict]] = {}
        self.printed: dict[str, int] = {}  # "J Ponds 1998": how many papers of it Europe PMC has
        self.issues: dict[str, list[dict]] = {}  # "1000-0002 1998": the papers of that journal and year at Crossref
        self.licence = ""
        self.open_page, self.known, self.full = (
            open_page,
            {**CROSSREF, **(more or {})},
            {"10.1000/good": JATS, **(full or {})},
        )
        super().__init__({}, self.reply)

    def asked(self) -> list[str]:
        """What the program has told them: the words and the numbers of every request, as a person would read them."""
        out = []
        for path in self.paths():
            parts = urlsplit(path)
            out.append(
                " ".join(
                    [
                        unquote(parts.path).split("/", 2)[-1],
                        *(
                            v[0]
                            for k, v in parse_qs(parts.query).items()
                            if k
                            not in (
                                "select",
                                "rows",
                                "mailto",
                                "email",
                                "resultType",
                                "format",
                                "pageSize",
                                "max_results",
                                "limit",
                                "fields",
                            )
                        ),
                    ]
                )
            )
        return out

    def works(self, **more) -> Works:
        """The program's own client, asking these stand-ins, without pauses."""
        base = {
            name: f"{self.base}/{name}"
            for name in (
                "crossref",
                "europepmc",
                "ncbi",
                "arxiv",
                "datacite",
                "openalex",
                "handles",
                "content",
                "openlibrary",
            )
        }
        return Works(CONTACT, **{"pause": 0.0, "proxies": {}, **base, **more})

    def reply(self, path: str, query: dict) -> tuple:
        for start, statuses in self.failing.items():
            if path.startswith(start) and statuses:
                return (
                    statuses.pop(),
                    {"Content-Type": "text/html"},
                    b"<html>The proxy of your hospital says hello</html",
                )
        found = self.found(path, query)
        if isinstance(found, bytes):
            return 200, {"Content-Type": "application/xml"}, found
        return (
            (200, {"Content-Type": "application/json"}, json.dumps(found).encode())
            if found is not None
            else (404, {"Content-Type": "text/plain"}, b"Resource not found.")
        )

    def found(self, path: str, query: dict):
        if path == "/crossref/works":
            asked, by = (
                set(
                    (query.get("query.bibliographic") or query["query.author"])
                    .lower()
                    .replace(".", " ")
                    .replace(",", " ")
                    .split()
                ),
                "query.author" in query,
            )

            def score(doi):
                return len(
                    asked
                    & set(
                        " ".join(
                            [
                                *self.known[doi]["title"],
                                *(one["family"] for one in self.known[doi]["author"][: 9 if by else 1]),
                                self.known[doi]["volume"],
                            ]
                        )
                        .lower()
                        .split()
                    )
                )

            first, last = (
                [int(year) for year in re.findall(r"date:(\d{4})", query["filter"])] if "filter" in query else (0, 9999)
            )
            return {
                "message": {
                    "items": [
                        {"DOI": doi.upper(), **self.known[doi]}
                        for doi in sorted(self.known, key=lambda d: -score(d))
                        if first <= self.known[doi]["issued"]["date-parts"][0][0] <= last
                    ][: int(query["rows"])]
                }
            }
        if path == "/crossref/journals":
            # each word of it
            return {
                "message": {
                    "items": [
                        one
                        for one in JOURNALS
                        if set(re.findall(r"\w+", query["query"].lower()))
                        <= set(re.findall(r"\w+", one["title"].lower()))
                    ]
                }
            }
        if path.startswith("/crossref/journals/"):
            there = [
                one
                for one in self.issues.get(
                    f"{path.split('/')[3]} {re.findall(r'date:([0-9]{4})', query['filter'])[0]}", []
                )
                if f"type:{one.get('type', 'journal-article')}" in query["filter"].split(",")
            ]
            asked = set(query.get("query.bibliographic", "").lower().split())
            likest = sorted(there, key=lambda one: -len(asked & set(one["title"][0].lower().split())))
            return {"message": {"total-results": len(there), "items": likest[: int(query["rows"])]}}
        if path.startswith("/crossref/works/"):
            doi = path[len("/crossref/works/") :]
            return {"message": {"DOI": doi, **self.known[doi]}} if doi in self.known else None
        if path.startswith("/handles/"):
            return {"responseCode": 1} if path.startswith("/handles/10.5281/zenodo.") else None
        if path == "/europepmc/search":
            asked = query["query"]
            if title := re.match(r'REF:"([^"]+)"', asked):
                there = self.citing.get(title[1], [])
                return {"hitCount": len(there), "resultList": {"result": there[: int(query["pageSize"])]}}
            if journal := re.fullmatch(r'JOURNAL:"([^"]+)" AND PUB_YEAR:(\d+)', asked):
                return {
                    "hitCount": self.printed.get(" ".join(journal.groups()), 0),
                    "resultList": {"result": [one for one in self.medline if one["pubYear"] == journal[2]]},
                }
            if phrases := re.findall(r'TITLE:"([^"]+)"', asked):  # the newest first
                return {
                    "resultList": {
                        "result": sorted(
                            (
                                one
                                for one in self.medline
                                if any(phrase.lower() in one["title"].lower() for phrase in phrases)
                            ),
                            key=lambda one: one["pubYear"],
                            reverse=True,
                        )[:5]
                    }
                }
            n, doi = next(
                (
                    (n, doi)
                    for n, doi in enumerate(self.known)
                    if f'"{doi}"' in asked or f"PMC{n + 1}11" in asked or asked.startswith(f"EXT_ID:{n + 1}0000 ")
                ),
                (0, ""),
            )
            one = (
                {
                    "id": f"{n + 1}0000",
                    "pmid": f"{n + 1}0000",
                    "doi": doi,
                    "title": self.known[doi]["title"][0],
                    "authorString": self.known[doi]["author"][0]["family"] + " J.",
                    "pubYear": str(self.known[doi]["issued"]["date-parts"][0][0]),
                    **({"pmcid": f"PMC{n + 1}11", "isOpenAccess": "Y"} if doi in self.full else {}),
                }
                if doi
                else None
            )
            return {"resultList": {"result": [one] if one else []}}
        # the same file, and another element around it
        if path.startswith("/europepmc/PMC") or path == "/ncbi/efetch.fcgi" and query["db"] == "pmc":
            file = self.full[list(self.known)[int((query.get("id") or path.split("/")[2][3:])[:-2]) - 1]]
            return (
                file
                if path != "/ncbi/efetch.fcgi"
                else f"<pmc-articleset>{file.partition('?>')[2] or file}</pmc-articleset>"
            ).encode()
        if path == "/arxiv":
            if query.get("id_list") in ("2104.12345", "1706.03762"):
                return ATOM.encode()
            plain, said = lambda text: " ".join(re.findall(r"\w+", text.lower())), query.get("search_query", "")
            phrases, people, single = (
                [plain(one) for one in re.findall(r'ti:"([^"]+)"', said)],
                set(re.findall(r'au:"([^"]+)"', said)),
                re.findall(r"ti:(\w+)", said),
            )

            def has(number, title, signed):
                return (
                    number == query.get("id_list")
                    or any(one in plain(title) for one in phrases)
                    or (people or query.get("max_results") == "50")
                    and any(one in plain(title) for one in single)
                    and sum(one in plain(" ".join(signed)) for one in people) >= min(2, len(people))
                )

            return ATOM_FEED.format(
                "".join(
                    ATOM_ENTRY.format(
                        number, title, year, "".join(f"<author><name>{name}</name></author>" for name in signed)
                    )
                    for number, (title, signed, year) in PREPRINTS.items()
                    if has(number, title, signed)
                )
            ).encode()
        if path == "/datacite/dois":
            if query.get("sort") != "relevance":  # the newest come first, not the likest
                return {"data": [at_datacite("1912.00055")]}
            plain, said = lambda text: " ".join(re.findall(r"\w+", text.lower())), query["query"]
            phrases, people = (
                [plain(one) for one in re.findall(r'titles\.title:"([^"]+)"', said)],
                set(re.findall(r"creators\.name:\(([^)]+)\)", said)),
            )
            return {
                "data": [
                    at_datacite(number)
                    for number, (title, signed, _) in PREPRINTS.items()
                    if any(one in plain(title) for one in phrases)
                    or len(people) > 1
                    and sum(one in plain(" ".join(signed)) for one in people) > 1
                ]
            }
        if path.startswith("/datacite/dois/10.48550/arXiv."):
            return (
                {"data": at_datacite(number)}
                if (number := path[len("/datacite/dois/10.48550/arXiv.") :]) in PREPRINTS
                else None
            )
        if path == "/openlibrary/search.json":
            return {
                "docs": [
                    book
                    for book in BOOKS
                    if query["title"].lower() in book["title"].lower().replace("'", " ")
                    and query.get("author", "").lower() in book["author_name"][0].lower()
                ]
            }
        if path == "/openalex/works":
            asked = query["search.title"].split()
            return {
                "results": [
                    work for work in OPENALEX.values() if all(word in work["title"].lower().split() for word in asked)
                ]
            }
        if path.startswith("/openalex/works/https://doi.org/"):
            doi = path[len("/openalex/works/https://doi.org/") :]
            where = {"10.1000/elsewhere": (self.open_page, None), "10.1000/pdf": (None, self.open_page + ".pdf")}.get(
                doi
            )
            if doi in self.known:
                more = (
                    {
                        "id": f"https://openalex.org/W{list(self.known).index(doi)}",
                        "has_content": {"pdf": True, "grobid_xml": doi in self.kept},
                    }
                    if "has_content" in query["select"]
                    else {}
                )
                return {
                    "open_access": {"is_oa": bool(where) or doi in self.full},
                    "best_oa_location": {
                        "landing_page_url": where[0],
                        "pdf_url": where[1],
                        "license": self.licence or None,
                    }
                    if where
                    else None,
                    **more,
                }
        if path.startswith("/content/works/W") and query.get("api_key"):
            return gzip.compress(
                self.kept[list(self.known)[int(path[len("/content/works/W") :].split(".")[0])]].encode()
            )
        return None


def near_web(**more) -> Web:
    """The program's own fetcher, allowed to ask this computer, with short pauses."""
    return Web(CONTACT, **{"interval": 0.2, "allow_private": True, "proxies": {}, **more})
