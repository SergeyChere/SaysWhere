# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Whether the services answer as waldoc expects, asked for a few well-known works:

    python -m waldoc services

The tests of the program run without a network, on stand-ins of these services; this command is the check of the real ones."""

from __future__ import annotations

import time

from . import home
from .fetch import Web
from .reader import Reader
from .works import Works, identifiers

IOANNIDIS = "Ioannidis JPA. Why most published research findings are false. PLoS Med 2005;2:e124. doi:10.1371/journal.pmed.0020124"


def main() -> int:
    settings = home.settings()
    email = settings["email"] or input("Your e-mail, which signs the requests: ").strip()
    works = Works(email, settings["openalex_key"])
    reader = Reader(email, works=works, web=Web(email))

    def look(entry: str) -> dict:
        return reader.look({"text": entry, "ids": identifiers(entry)})

    def known(entry: str) -> dict:
        return works.resolve(identifiers(entry), entry)

    def by_doi() -> tuple[bool, str]:
        work = known("LeCun Y, Bengio Y, Hinton G. Deep learning. Nature 2015. doi:10.1038/nature14539")
        return work["title"] == "Deep learning" and not work.get("other"), work["title"]

    def by_reference() -> tuple[bool, str]:
        work = known("LeCun Y, Bengio Y, Hinton G. Deep learning. Nature 2015;521:436-44.")
        return work["ids"].get("doi") == "10.1038/nature14539", work["ids"].get("doi", "nothing")

    def retracted() -> tuple[bool, str]:
        work = known("Wakefield AJ, et al. Lancet 1998;351:637-41. doi:10.1016/S0140-6736(97)11096-0")
        return work["retracted"], "; ".join(f"{n['label']} {n['date']}" for n in work["notices"])

    def made_up() -> tuple[bool, str]:
        work = known("Nobody N. A paper that was never written. doi:10.1234/waldoc-made-this-up")
        return not work["found"] and work.get("why") == "no such DOI", work.get("why", "found")

    def elsewhere() -> tuple[bool, str]:
        work = known("The pandas development team. pandas-dev/pandas: Pandas. Zenodo. doi:10.5281/zenodo.3509134")
        return work["found"], work.get("why", "exists, though Crossref does not know it")

    def full_text() -> tuple[bool, str]:
        item = look(IOANNIDIS)
        return item.get("part") == "full text" and item.get("where") == "PubMed Central", f"{item.get('part')}, {len(item.get('sentences', ()))} sentences, {item.get('url')}"

    def at_arxiv() -> tuple[bool, str]:
        item = look("Vaswani A, et al. Attention is all you need. arXiv:1706.03762")
        return item["outcome"] == "read", f"{item.get('part')}, {len(item.get('sentences', ()))} sentences, {item.get('url')}"

    def open_copy() -> tuple[bool, str]:
        found = works.open_copies(known(IOANNIDIS))
        return found["access"] == "open", found["access"] + ("" if settings["openalex_key"] else ", without a key")

    failed = 0
    for name, ask in (("Crossref, a work by its DOI", by_doi), ("Crossref, a work by its journal and page", by_reference), ("Crossref, a retraction", retracted),
                      ("doi.org, a DOI that is made up", made_up), ("doi.org, a DOI of another agency", elsewhere),
                      ("Europe PMC, a full text", full_text), ("arXiv, a paper", at_arxiv), ("OpenAlex, an open copy", open_copy)):
        started = time.monotonic()
        try:
            good, said = ask()
        except Exception as error:  # whatever it is, the others are still asked
            good, said = False, f"{type(error).__name__}: {error}"
        failed += not good
        print(f"{'ok    ' if good else 'FAILED'} {name}: {said} ({time.monotonic() - started:.1f} s)", flush=True)
    return int(failed > 0)
