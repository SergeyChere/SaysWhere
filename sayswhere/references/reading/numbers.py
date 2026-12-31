# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The numbers of a work, DOI, arXiv, PubMed, and the addresses that they make."""

from __future__ import annotations

import html
import re
from urllib.parse import quote, unquote

# the old ones of Wiley hold a "<857::AID-SIM777>", others "129<0569:CAALSH>"
DOI = re.compile(
    r"\b(10\.\d{4,9}/(?:\(SICI\)\S+?;2-[\w#@+]"
    r"|\d{4}-\d{3}[\dx]\([^\s()]*\)[\w:-]{1,20}[<\[]\S+?[>\]]\d\.\d\.[a-z]{2};2(?:-[\w#@+])?"
    r"|[^\s\"<>\u201d\u00bb]+))",
    re.I,
)
# which a DOI has none of but the plain one, and a file may
DASHES = dict.fromkeys([*range(0x2010, 0x2016), 0x2212], "-")
# as LaTeX prints them
ANGLES = {
    code: mark for mark, codes in (("<", (0x27E8, 0x2329, 0x3008)), (">", (0x27E9, 0x232A, 0x3009))) for code in codes
}
# what stands behind a DOI without a space, or in the address of a page: "/abstract", "?download=true", ".Epub",
# "PMID:33782057", "v1.full.pdf"
BEHIND_DOI = re.compile(
    r"\?[a-z]\w*=.*$|(?<!;2-)#\w+$|/(?:abstract|summary|full|full-?text|pdf|epdf|pdfdirect|meta|references|html"
    r"|epub)$|[.,;:\[(]+(?:epub|accessed|retrieved|available|e?-?issn|isbn)\b.*$"
    r"|[.,;:\[(]*pmc?id(?:\W.*)?$|(?<=\d)v\d+(?:\.(?:full|abstract|article-info))?(?:\.pdf|\.full-text)?$",
    re.I,
)
UNSEEN = re.compile(r"[\u00ad\u200b-\u200f\u2060\ufeff]")  # letters that take no room
PMID = re.compile(r"(?:\bPMID:?\s*|pubmed\.ncbi\.nlm\.nih\.gov/|ncbi\.nlm\.nih\.gov/pubmed/)(\d{4,9})\b", re.I)
PMCID = re.compile(r"\bPMC\s?(\d{4,9})\b", re.I)
# a line's end may leave a space inside a number
ARXIV = re.compile(
    r"(?:\b(?:arXiv|CoRR)\b(?:\s+(?:preprint|e-?print))?\s*[:,]?\s*(?:abs/\s?)?|arxiv\.org/\s?(?:abs|pdf"
    r"|html)/\s?|10\.48550/arXiv\.\s?)(\d{4}\.\s?\d{4,5}|[a-z-]+(?:\.[A-Z]{2})?/\s?\d{7})",
    re.I,
)
# and as particle physicists write it, with nothing before it: "[1511.05967]", "[hep-ph/0603188]", or at the very end
BARE_ARXIV = re.compile(
    r"\[(\d{2}(?:0[1-9]|1[0-2])\.\d{4,5})(?:v\d+)?\]|(?<![\w/.-])((?:hep-(?:ph|th|ex|lat)|astro-ph|cond-mat|gr-qc"
    r"|nucl-(?:th|ex)|quant-ph|math-ph|math|physics|nlin|q-bio|cs)(?:\.[A-Z]{2})?/\d{7})(?!\d)"
    r"|(?<=,\s)(\d{2}(?:0[1-9]|1[0-2])\.\d{4,5})(?:v\d+)?\.?\s*$|(?<=[\s,])(?<!:\s)(\d{2}(?:0[1-9]"
    r"|1[0-2])\.\d{4,5})(?:v\d+)?\s*\[[a-z.-]+(?:[A-Z]{2})?\]"
)
OF_ARXIV = "10.48550/arxiv"  # so begin the DOIs of arXiv itself
PHYSICAL = re.compile(
    r"\b(?:(?:Phys(?:\.|ical\b)?\s*Rev(?:\.|iew\b)?,?\s*(?P<letter>Lett|[A-EX](?![a-z])|Res|Appl|Mater"
    r"|Fluids)?[a-z]*|PR(?P<short>[A-EXL]))|(?P<modern>Rev(?:\.|iews\b)\s*(?:of\s*)?Mod(?:\."
    r"|ern\b)\s*Phys(?:ics)?)|(?P<quantum>PRX\s*Quantum))"
    r"(?::?\s*Condens\. Matter Mater\. Phys)?[.,]*\s*(?:\(?(?:19|20)\d\d\)?[,;]?\s+)?(?:vol(?:ume"
    r"|\.)?\s*)?(?P<volume>\d{1,3})(?!\d)\s*(?:\([^()]{1,8}\)\s*){0,2}[,:]?\s*(?:no\.\s*\d{1,2}\s*[,:]?\s*)?(?:pp"
    r"?\.\s*)?(?P<page>[ABLR]?\d{1,6})\b(?!\s*\))"
)
PHYSICAL_REVIEWS = ("Lett", "Research", "Applied", "Materials", "Fluids")


def identifiers(text: str) -> dict:
    """The identifiers in a reference or an address: doi, pmid, pmcid, arxiv."""
    pmcid, pmid = PMCID.search(text), PMID.search(text)
    found = {
        "arxiv": _arxiv_in(text),
        "doi": _doi_in(text),
        "pmcid": f"PMC{pmcid[1]}" if pmcid else "",
        "pmid": pmid[1] if pmid else "",
    }
    return {kind: number for kind, number in found.items() if number}


def _arxiv_in(text: str) -> str:
    if found := ARXIV.search(text):
        return re.sub(r"\s", "", found[1])
    bare = None if DOI.search(text) else BARE_ARXIV.search(text)
    return next(filter(None, bare.groups())) if bare else ""


def _doi_in(text: str) -> str:
    found = DOI.search(re.sub(r"(\b10\.\d{4,9})%2F", r"\1/", html.unescape(text).translate(ANGLES), flags=re.I))
    doi = _trimmed(UNSEEN.sub("", unquote(found[1])).translate(DASHES)).lower() if found else ""
    return "" if doi.startswith(OF_ARXIV) else doi


def _trimmed(doi: str) -> str:
    """A DOI without what stands behind it in a sentence or an address: stops, brackets, "/abstract"."""
    before = ""
    while doi != before:
        before = doi
        doi = doi.rstrip(".,;:!?'\"*")
        doi = shorter if "/" in (shorter := BEHIND_DOI.sub("", doi)) else doi  # "10.1000/pdf" is one
        for opening, closing in ("()", "[]"):
            if doi.endswith(closing) and doi.count(closing) > doi.count(opening):
                doi = doi[:-1]
    return doi


def mended(entry: str, doi: str) -> str:
    """A DOI with what stands after it in the reference, behind a space: a line of the file may have ended inside it,
    and a reader has to take such a space out (RFC 3986, appendix C). "" where nothing there may belong to it."""
    at = entry.lower().find(doi.lower())
    more = (
        re.match(r"([^\s\w]{0,2})\s+(\w[^\s\"<>\u201d\u00bb]*\d[^\s\"<>\u201d\u00bb]*)", entry[at + len(doi) :])
        if at >= 0
        else None
    )
    longer = identifiers(f"doi:{doi}{more[1]}{more[2]}").get("doi", "") if more else ""
    return longer if longer != doi.lower() else ""


def else_meant(doi: str) -> list[str]:
    """What may be meant by a DOI that nobody has: the one with a single dash, where somebody has written two for LaTeX,
    and those without what an address may have behind it, the longer first: "10.1000/1.35/1397/file" is "10.1000/1.35"
    and a file."""
    parts = doi.split("/")
    single = [re.sub("--+", "-", doi)] if "--" in doi else []
    return single + ["/".join(parts[:n]) for n in range(len(parts) - 1, 1, -1)]


def of_physics(entry: str) -> str:
    """The DOI of a paper of the American Physical Society by its journal, volume and page, of which it is made: "Phys.
    Rev. Mater. 6, 063403"; Crossref does not find such a paper by them. "" where a reference names none."""
    found = [*PHYSICAL.finditer(entry)]
    if not found:
        return ""
    last = found[-1]
    return f"10.1103/{_journal_of(last)}.{last['volume']}.{last['page']}".lower()


def _journal_of(found: re.Match) -> str:
    """How the DOI calls the journal: "PhysRevLett", "PhysRevB"."""
    if found["modern"]:
        return "RevModPhys"
    if found["quantum"]:
        return "PRXQuantum"
    letter = found["letter"] or ("Lett" if found["short"] == "L" else found["short"] or "")
    longer = [name for name in PHYSICAL_REVIEWS if len(letter) > 1 and name.startswith(letter[:3])]
    return "PhysRev" + (longer[0] if longer else letter)


def link_of(ids: dict) -> str:
    """Where a person reads the work."""
    if ids.get("doi"):
        return "https://doi.org/" + quote(ids["doi"], safe="/:;()")
    if ids.get("pmcid"):
        return f"https://pmc.ncbi.nlm.nih.gov/articles/{ids['pmcid']}/"
    if ids.get("arxiv"):
        return f"https://arxiv.org/abs/{ids['arxiv']}"
    if ids.get("pmid"):
        return f"https://pubmed.ncbi.nlm.nih.gov/{ids['pmid']}/"
    return ""
