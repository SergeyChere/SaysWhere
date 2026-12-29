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
    known = lambda entry: works.resolve(identifiers(entry), entry)  # noqa: E731
    read = lambda entry: reader.look({"text": entry, "ids": identifiers(entry)})  # noqa: E731
    copies = lambda entry: {**(work := known(entry)), "copies": works.open_copies(work)["access"], "unreached": work["unreached"]}  # noqa: E731
    size = lambda item: f"{item.get('part')}, {len(item.get('sentences', ()))} sentences, {item.get('url')}"  # noqa: E731
    failed = 0
    for name, ask, entry, good, said in (
            ("Crossref, a work by its DOI", known, "LeCun Y, Bengio Y, Hinton G. Deep learning. Nature 2015. doi:10.1038/nature14539",
             lambda work: work["title"] == "Deep learning" and not work.get("other"), lambda work: work["title"]),
            ("Crossref, a work by its journal and page", known, "LeCun Y, Bengio Y, Hinton G. Deep learning. Nature 2015;521:436-44.",
             lambda work: work["ids"].get("doi") == "10.1038/nature14539", lambda work: work["ids"].get("doi", "nothing")),
            ("Crossref, a retraction", known, "Wakefield AJ, et al. Lancet 1998;351:637-41. doi:10.1016/S0140-6736(97)11096-0",
             lambda work: work["retracted"], lambda work: "; ".join(f"{n['label']} {n['date']}" for n in work["notices"])),
            ("doi.org, a DOI that is made up", known, "Nobody N. A paper that was never written. doi:10.1234/waldoc-made-this-up",
             lambda work: work.get("why") == "no such DOI", lambda work: work.get("why", "found")),
            ("doi.org, a DOI of another agency", known, "The pandas development team. pandas-dev/pandas: Pandas. Zenodo. doi:10.5281/zenodo.3509134",
             lambda work: work["found"], lambda work: work.get("why", "exists, though Crossref does not know it")),
            ("Europe PMC, a full text", read, IOANNIDIS, lambda item: item.get("where") == "PubMed Central", size),
            ("arXiv, a paper", read, "Vaswani A, et al. Attention is all you need. arXiv:1706.03762", lambda item: item["outcome"] == "read", size),
            ("OpenAlex, an open copy", copies, IOANNIDIS, lambda work: work["copies"] == "open",
             lambda work: work["copies"] + ("" if settings["openalex_key"] else ", without a key")),
            *([("OpenAlex, a text out of a PDF", lambda entry: {**(copies := works.open_copies(known(entry))), "text": works.kept_text(copies["kept"]) if copies.get("kept") else {"outcome": "none is kept"}}, IOANNIDIS,
                lambda found: found["text"]["outcome"] == "read", lambda found: f"{len(found['text'].get('text', ''))} characters" if found["text"].get("text") else found["text"]["outcome"])] if settings["openalex_key"] else [])):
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
