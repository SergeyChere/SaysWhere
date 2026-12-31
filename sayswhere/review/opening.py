# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The address that opens a source right at a place."""

from __future__ import annotations

import re

# PubMed Central checks the browser in each new tab, loads the page once more, and the words by which the browser finds
# a place are lost. These publishers' pages keep them (tried by hand on 29 December 2026): PLOS, Frontiers, The BMJ,
# eLife and Wiley. MDPI's does not; Elsevier's and Oxford's may ask first whether one is a robot, and Springer Nature's
# about cookies.
AT_PMC = "https://pmc.ncbi.nlm.nih.gov/"
KEEPS_PLACE = re.compile(r"https://doi\.org/10\.(?:1371|3389|1136/bmj\.|7554|1002|1111)\b", re.I)
IN_BROWSER = ("text", "html")  # kinds of files without pages; a DOCX is opened by no browser


def opens(item: dict, page: int | None, words: str) -> str:
    """Of a paper read at PubMed Central, its publisher's page if that keeps the place. `page`: from 0; `words`: by
    which a browser finds the place."""
    link = item.get("link") or ""
    at = link if item["url"].startswith(AT_PMC) and KEEPS_PLACE.match(link) else item["url"]
    number = f"page={page + 1}&" if page is not None else ""
    return f"{at.split('#')[0]}#{number}{words}".rstrip("#&")


def opens_file(address: str, kind: str, page: int | None, words: str) -> str:
    """Of a file that the person gave; "" where no browser can."""
    if page is not None:
        return f"{address}#page={page + 1}&{words}".rstrip("&")
    return f"{address}#{words}" if kind in IN_BROWSER else ""
