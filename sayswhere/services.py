# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Whether the services answer as SaysWhere expects, asked for a few well-known works:

    python -m sayswhere services

The tests of the program run without a network, on stand-ins of these services; this command is the check of the real ones."""

from __future__ import annotations

import time

from . import home
from .entries import journal_in, signer, title_in
from .paper import paper_text
from .reader import Reader
from .works import Works, identifiers, of_datacite

IOANNIDIS = (
    "Ioannidis JPA. Why most published research findings are false. PLoS Med 2005;2:e124. "
    "doi:10.1371/journal.pmed.0020124"
)


def main() -> int:
    settings = home.settings()
    email = settings["email"] or input("Your e-mail, which signs the requests: ").strip()
    works = Works(email, settings["openalex_key"])
    reader = Reader(email, works=works)

    def known(entry):
        return works.resolve(identifiers(entry), entry)

    def read(entry):
        return reader.look({"text": entry, "ids": identifiers(entry)})

    def copies(entry):
        return {**(work := known(entry)), "copies": works.open_copies(work)["access"], "unreached": work["unreached"]}

    def by_title(entry):
        return {"there": works.has_arxiv(title_in(entry)), "unreached": works.at_arxiv.trouble}

    def preprint(entry):
        return (
            works.at_datacite.json(f"{works.datacite}/dois/10.48550/arXiv.{identifiers(entry)['arxiv']}", "data")[
                1
            ].get("data")
            or {}
        )

    def instead(entry):
        return {"there": [of_datacite(preprint(entry))], "unreached": works.at_datacite.trouble}

    def direct(entry: str) -> dict:
        works.at_pmc(work := known(entry), entry)  # which learns its number there
        return {
            "text": paper_text(works.from_ncbi(work["ids"]["pmcid"])[1] or b"<none/>")[1],
            "unreached": works.at_ncbi.trouble,
        }

    def year_of(entry):
        return {"there": works.has_journal(*journal_in(entry))[1], "unreached": works.at_crossref.trouble}

    def books(entry):
        return {
            "there": works.has_openlibrary(title_in(entry), signer(entry, title_in(entry))),
            "unreached": works.at_openlibrary.trouble,
        }

    def first(found):
        return next((f"{one['title']}, {one['year']}" for one in found["there"]), "nothing")

    def size(item):
        return f"{item.get('part')}, {len(item.get('sentences', ()))} sentences, {item.get('url')}"

    failed = 0
    for name, ask, entry, good, said in (
        (
            "Crossref, a work by its DOI",
            known,
            "LeCun Y, Bengio Y, Hinton G. Deep learning. Nature 2015. doi:10.1038/nature14539",
            lambda work: work["title"] == "Deep learning" and not work.get("other"),
            lambda work: work["title"],
        ),
        (
            "Crossref, a work by its journal and page",
            known,
            "LeCun Y, Bengio Y, Hinton G. Deep learning. Nature 2015;521:436-44.",
            lambda work: work["ids"].get("doi") == "10.1038/nature14539",
            lambda work: work["ids"].get("doi", "nothing"),
        ),
        (
            "Crossref, a retraction",
            known,
            "Wakefield AJ, et al. Lancet 1998;351:637-41. doi:10.1016/S0140-6736(97)11096-0",
            lambda work: work["retracted"],
            lambda work: "; ".join(f"{n['label']} {n['date']}" for n in work["notices"]),
        ),
        (
            "Crossref, the papers of a journal and a year",
            year_of,
            "Ioannidis JPA. Why most published research findings are false. PLoS Medicine 2005;2:e124.",
            lambda found: any("research findings are false" in one["title"].lower() for one in found["there"]),
            lambda found: f"{len(found['there'])} papers",
        ),
        (
            "doi.org, a DOI that is made up",
            known,
            "Nobody N. A paper that was never written. doi:10.1234/sayswhere-made-this-up",
            lambda work: work.get("why") == "no such DOI",
            lambda work: work.get("why", "found"),
        ),
        (
            "doi.org, a DOI of another agency",
            known,
            "The pandas development team. pandas-dev/pandas: Pandas. Zenodo. doi:10.5281/zenodo.3509134",
            lambda work: work["found"],
            lambda work: work.get("why", "exists, though Crossref does not know it"),
        ),
        ("Europe PMC, a full text", read, IOANNIDIS, lambda item: item.get("where") == "PubMed Central", size),
        (
            "PubMed Central, the same text",
            direct,
            IOANNIDIS,
            lambda found: len(found["text"]) > 400,
            lambda found: f"{len(found['text'])} characters",
        ),
        (
            "arXiv, a paper",
            read,
            "Vaswani A, et al. Attention is all you need. arXiv:1706.03762",
            lambda item: item["outcome"] == "read",
            size,
        ),
        (
            "arXiv, a paper by its title",
            by_title,
            "Vaswani A, et al. Attention is all you need. 2017.",
            lambda found: any(one["ids"].get("arxiv") == "1706.03762" for one in found["there"]),
            first,
        ),
        (
            "DataCite, a paper of arXiv",
            instead,
            "arXiv:1706.03762",
            lambda found: any(one["title"].lower() == "attention is all you need" for one in found["there"]),
            first,
        ),
        (
            "Open Library, a book",
            books,
            "Cormen TH, Leiserson CE, Rivest RL. Introduction to algorithms. MIT Press; 1990.",
            lambda found: any(one["title"].lower() == "introduction to algorithms" for one in found["there"]),
            first,
        ),
        (
            "OpenAlex, an open copy",
            copies,
            IOANNIDIS,
            lambda work: work["copies"] == "open",
            lambda work: work["copies"] + ("" if settings["openalex_key"] else ", without a key"),
        ),
        *(
            [
                (
                    "OpenAlex, a text out of a PDF",
                    lambda entry: {
                        **(copies := works.open_copies(known(entry))),
                        "text": works.kept_text(copies["kept"]) if copies.get("kept") else {"outcome": "none is kept"},
                    },
                    IOANNIDIS,
                    lambda found: found["text"]["outcome"] == "read",
                    lambda found: (
                        f"{len(found['text'].get('text', ''))} characters"
                        if found["text"].get("text")
                        else found["text"]["outcome"]
                    ),
                )
            ]
            if settings["openalex_key"]
            else []
        ),
    ):
        started = time.monotonic()
        works.wake()
        try:
            found = ask(entry)
            fine, told = (False, found["unreached"]) if found.get("unreached") else (good(found), said(found))
        except Exception as error:  # whatever it is, the others are still asked
            fine, told = False, f"{type(error).__name__}: {error}"
        failed += not fine
        print(f"{'ok    ' if fine else 'FAILED'} {name}: {told} ({time.monotonic() - started:.1f} s)", flush=True)
    return int(failed > 0)
