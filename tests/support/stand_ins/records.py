# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The few works that the stand-ins know, as each service describes them."""

from __future__ import annotations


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
