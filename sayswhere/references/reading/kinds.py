# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""What kind of work a reference names, and whether the catalogues have such ones."""

from __future__ import annotations

import re

from ...text import LITTLE
from .patterns import WORD, YEAR
from .people import people_in
from .places import journal_in, years_in
from .publishers import ABBREVIATED, ARCHIVE, HOUSE, PRESS
from .titles import LAST, title_at

PRINTED = re.compile(
    r"\bproceedings\b|\bproc\.|\bconference\b|\bsymposium\b|\bworkshops?\b|\bjournal\b|\btransactions\b"
    r"|\bletters\b|\bannals\b|\badvances in neural\b"
    r"|\b(?:neurips|nips|iclr|icml|cvpr|iccv|eccv|acl|naacl|eacl|emnlp|aaai|ijcai|kdd|sigir|sigmod|vldb|www|chi"
    r"|uist|interspeech|icassp|icra|iros|corl|colt|aistats|uai|coling|lrec|miccai|siggraph|usenix|ndss|ccs)\b",
    re.I,
)
PAPER = re.compile(f"{ARCHIVE}|{PRINTED.pattern}", re.I)
SHORT = re.compile(rf"\b(?:{ABBREVIATED})\.,?\s+(?:[A-Z]|\d)")  # "Ann. Stat.", "J. Neurol. 5"
NUMBERS = re.compile(
    r"\d\s*\(\s*\w+(?:[-\u2013]\w+)?\s*\)\s*[:,]\s*\w?\d|\d{4}\s*;\s*\d|\b\d{1,4}\s*:\s*(?:\d{2,}|[eE]\d)"
    r"|\b\d{1,4}\s*:\s*\d+\s*[-\u2010-\u2014]+\s*\d|\bvol(?:ume|\.)?\s*\d+|\bpp?\.\s*\d+\s*[-\u2010-\u2014]\s*\d"
    r"|\bpages\s+\d|\b\d{1,4}\s*,\s*[A-Za-z]{0,3}\d+\s*[-\u2010-\u2014]+\s*[A-Za-z]{0,3}\d+"
    r"|\b\d{1,4}\s*\(\d{4}\)\s*[eE]?\d+"
)
# what is seldom at any of the services, and says nothing by being nowhere
OTHER = re.compile(
    r"\bthes[ei]s\b|\bdissertation\b|\btech(?:nical|\.)? rep(?:ort|\.)|\breports?\b|\bworking papers?\b"
    r"|\bwhite ?paper\b|\blecture notes\b(?! in)|\bmanual\b|\bstandard\b|\biso\b|\brfc\b|\bblog\b|\bnews\b"
    r"|\bwikipedia\b|\bgithub\b|\bhugging ?face\b|\bkaggle\b"
    r"|\bsoftware\b|\bdocumentation\b|\bdata ?sets?\b(?=[^.]*$)|\bsystem card\b|\bmodel card\b|\baccessed\b"
    r"|\bretrieved\b|\bavailable (?:at|from|online)\b|\bpersonal communication\b|\bin prep\b|\bpat\."
    r"|\bunpublished\b|\bisbn\b|\b\d+(?:st|nd|rd|th) ed\b|\bedition\b|\bpatent\b|\bpress release\b",
    re.I,
)
BLOG = re.compile(r"\bblogs?\b", re.I)  # which is no journal, though it may be cited with a volume and a page
# a chapter in a book that somebody has edited
EDITED = re.compile(r"\b(?:[Ii]n|[Dd]ans|[Ee]n|В):?\s.*?\b(?:eds?|editors?|dir|hrsg|ред)\b", re.S)
BLANK = re.compile(
    r"\b\d{0,4}\.?[xX]{3,}\b|\b(?:arXiv:|abs/)\s*(?:\d{4}\.0{4,5}|0{4}\.\d{4,5}|1234\.5678\d?|\d{4}\.12345)\b"
    r"|\b(?:First ?name|Last ?name|Author ?(?:One|Two|Name|[12AB])|A\. ?N\. ?Author)\b|\b(?:John|Jane) Doe\b"
    r"|\bto be (?:updated|added|determined|confirmed)\b|\bplaceholder\b|\bTODO\b|\bcitation needed\b"
    r"|\blorem ipsum\b"
    r"|\[[^\]]*\b(?:duplicate of|(?:remove|delete) (?:this|and|or|if)|merge (?:with|into|in|the)|verify"
    r"|to (?:check|confirm|complete|be checked)|needs? (?:checking|verification|a? ?check\w*)|unverified"
    r"|not verified|check (?:this|the|year|pages|doi|if|whether)|insert|replace (?:this|with)|fill in)\b[^\]]*\]"
    # and a note to somebody, "[Duplicate of Ref. 3 - remove]"
    r"|\((?:note:\s*)?(?:add|insert|check|verify|update|confirm|complete|replace)\s+(?:the\s+)?(?:volume|issue"
    r"|pages?|doi|year|authors?|title|journal|venue|details|article|number)\b[^()]*\)",
    re.I,
)
# papers that Crossref does not have, and arXiv only of late: of a journal and of conferences that give no DOI
NO_DOI = re.compile(
    r"\bproceedings\b|\bproc\.|\bconference\b|\bsymposium\b|\bworkshops?\b"
    r"|\bjournal of machine learning research\b|\bjmlr\b|\bcomputational linguistics\b|\badvances in neural\b"
    r"|\b(?:neurips|nips|iclr|icml|aistats|uai|colt|acl|naacl|eacl|emnlp|aaai|usenix)\b",
    re.I,
)
ABROAD = re.compile(
    r"[\[(.,;]\s*(?:(?:article|paper|text|book|original|published|written)\s+)?in\s+(?:Arabic|Bulgarian|Chinese"
    r"|Croatian|Czech|Danish|Dutch|Finnish|French|German|Greek|Hebrew|Hungarian|Italian|Japanese|Korean"
    # "(in Russian)"; "[J]" stands in Chinese references
    r"|Norwegian|Persian|Farsi|Polish|Portuguese|Romanian|Russian|Serbian|Slovak|Slovene|Spanish|Swedish|Thai"
    r"|Turkish|Ukrainian|Vietnamese)\s*(?:[\]).,;]|$|(?:with|and)\b)|\[[JCDMRN](?:/OL)?\]",
    re.I,
)
ENGLISH = LITTLE["en"] | set(
    "a can do does how into no or over than their through under using via what when why without".split()
)
AWAITED = re.compile(
    r"\b(?:in press|forthcoming|to appear|submitted|under review|in prep(?:aration|\.)|accepted (?:for|in|at|by"
    r"|manuscript)|unpublished|personal communication|poster|presented at|(?:oral|conference) presentation)\b"
    # not printed yet, or said at a meeting
    r"|[\[(](?:manuscript|(?:meeting |conference |congress )?abstracts?)\b|\babstract\s+(?:no\b|#|[A-Z]{0,2}-?\d)",
    re.I,
)
# "Roe A 2021 accepted by J. Ponds", with no title at all
SOON = re.compile(r"\b(?:19|20)\d\d\)?,?\s+(?:accepted (?:for|in|at|by)|submitted to|to appear in|in press)\b")
# of preprints, which none of the services knows
ARCHIVES = re.compile(
    r"\b(?!(?:ar|bior|medr|chemr|psyar|socar|earthar|engr|techr|edar|africar|ecoevor|metaar|lawar|agri|paleor"
    r"|sportr|nutri|mindr|mar)xiv\b)[a-z]{2,12}xiv\b|\bvixra\b",
    re.I,
)
SITES = re.compile(
    r"\b(?:doi|arxiv|usenix|acm|ieee|jstor|plos|science|cambridge|jmlr|pnas|royalsocietypublishing|biorxiv"
    r"|medrxiv|aaai|ijcai|isca-(?:speech|archive)|semanticscholar|frontiersin)\.org\b|\bacl(?:anthology"
    r"|web)\.org\b|\bopenreview\.net\b"
    # where papers stand that the services know
    r"|\b(?:neurips|nips)\.cc\b|\bmlr\.press\b|\b(?:thecvf|springer(?:link)?|sciencedirect|elsevier|wiley|nature"
    r"|cell|tandfonline|sagepub|oup|mdpi|biomedcentral|ssrn|researchgate|bmj|thelancet|nejm|jamanetwork)\.com\b"
    r"|\b(?:nih|nlm)\.gov\b",
    re.I,
)
# which give no DOI to this day: law reviews, small workshops, and some large conferences
UNNUMBERED = re.compile(
    r"\bCEUR\b|\bBMVC\b|\bBritish Machine Vision Conference\b|\bUSENIX\b|\bOSDI\b|\bNSDI\b|\bLaw (?:Rev|J"
    r"|Q)(?:iew|ournal|uarterly)?\b|\bL\. ?(?:Rev|J|Q)\."
)
# papers of small journals were seldom registered before the first year, those of such conferences before the second
OF_LATE = 2010, 2015
SPACED = re.compile(r"\b(?:[A-Z] ){3,}[A-Z]?\b")  # "I C L R"


def is_paper(entry: str) -> bool:
    """Whether a reference gives a title and says that the work is a paper, in a journal, at a conference or in an
    archive of preprints: these are what the services know; a book or a chapter of one, a report, a thesis or a page of
    the web may well be nowhere."""
    said = SPACED.sub(lambda m: m.group().replace(" ", "") + " ", re.sub(r"https?://\S+", " ", entry))
    at = title_at(said)
    if not at or len(WORD.findall(said[slice(*at)])) < 2:
        return False
    behind = said[at[1] :]
    printed = PRINTED.search(behind)
    if EDITED.search(behind) and not printed:
        return False
    if NUMBERS.search(behind) and not PRESS.search(behind) and not BLOG.search(behind):
        if printed or not HOUSE.search(behind):
            return True
    return bool(PAPER.search(behind) or SHORT.search(behind)) and not OTHER.search(behind)


def is_preprint(entry: str) -> bool:
    """Whether a reference says that the work is in an archive of preprints."""
    return bool(re.search(ARCHIVE, entry, re.I))


def is_printed(entry: str) -> bool:
    """Whether a reference names a journal or a conference, or gives a volume and pages."""
    return any(one.search(entry) for one in (PRINTED, SHORT, NUMBERS))


def is_bare(entry: str) -> bool:
    """Whether a reference is people, a title and a year, and nothing that says where the work is: no book, no report,
    no page of the web, of which one would say who gives it out, looks like that, but many a paper that a language model
    has made up does."""
    at = title_at(entry)
    named, more = people_in(entry[: at[0]]) if at else ([], False)
    if not at or len(named) + more < 2:
        return False
    title, behind = entry[slice(*at)], re.sub(rf"\b{YEAR}\b", " ", entry[at[1] :])
    return not re.search(r"[^\W_]", behind) and not any(
        one.search(title) for one in (NUMBERS, PRESS, HOUSE, OTHER, LAST)
    )


def abroad(entry: str) -> bool:
    """Whether a work is in another language than English, as its title shows, or that of the book around it, or as the
    reference says: the services have few of them."""
    at = title_at(entry)
    title = entry[slice(*at)] if at else entry
    if ABROAD.search(entry) or _in_other_letters(title):
        return True
    if not at:  # its little words are those of names, "van der"
        return False
    # "Travaux de Roe sur la glace et les lacs"; the name of a journal says nothing of the paper
    english, others = little_words(entry[at[1] :].replace(journal_in(entry)[0] or "\0", " "))
    return _has_foreign_words(title) or len(others) > max(2, english)


def _in_other_letters(title: str) -> bool:
    """Whether most letters are neither Latin nor Greek."""
    letters = [c for c in title if c.isalpha()]
    return 2 * sum(c > "Ͽ" for c in letters) > len(letters)


def _has_foreign_words(title: str) -> bool:
    ours, theirs = little_words(title)
    if len(theirs) > ours and sum(len(word) > 1 for word in theirs) > 1:
        return True
    accented = any("À" <= c < "\u0250" and c.isalpha() for c in title)
    return accented and len(theirs) >= max(1, ours)


def little_words(text: str) -> tuple[int, list[str]]:
    """How many of the little words that join the others are English, and those of the other language that has the most
    of them."""
    # of the letters that stand alone and are large only "A" may be a word, the others are initials
    said = [word.lower() for word in re.findall(r"[^\W\d_]+", text) if len(word) > 1 or word.islower() or word == "A"]
    foreign = [[word for word in said if word in little - ENGLISH] for name, little in LITTLE.items() if name != "en"]
    return sum(word in ENGLISH for word in said), max(foreign, key=len)


def never_listed(entry: str) -> bool:
    """Whether a paper is one that none of the services has as a rule: not printed yet, said at a meeting, in another
    language, or in an archive that they do not know."""
    at = title_at(entry)
    behind = at[1] if at else 0
    return bool(AWAITED.search(entry, behind) or SOON.search(entry) or ARCHIVES.search(entry, behind)) or abroad(entry)


def seldom_listed(entry: str) -> bool:
    """Whether a paper is of a time, or of a place and a time, whose papers Crossref and arXiv often do not have;
    OpenAlex has them."""
    if UNNUMBERED.search(entry):
        return True
    last = max(years_in(entry), default=0)
    if not last or last >= OF_LATE[bool(NO_DOI.search(entry))]:
        return False
    # whose papers are there from the first; of the other books of Springer the later ones
    registered = r"\bIEEE\b|\bACM\b|\bLecture Notes\b" + (r"|\bSpringer\b" if last >= 2000 else "")
    return not re.search(registered, entry)


def unfinished(entry: str) -> str:
    """What stands in a reference in place of something that was to be filled in, "arXiv:2407.XXXX", "Firstname
    Lastname", or as a note to those who write the paper, "[Duplicate of Ref. 3 - remove]"."""
    found = BLANK.search(entry)
    return " ".join(found.group().split()) if found else ""
