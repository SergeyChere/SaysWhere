# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The parts of a reference: who wrote the work, its title, and what kind of a work it says that it is.

    title_in(entry)       # the words of its title
    people_in(said)       # the people whom its beginning names
    is_paper(entry)       # whether it says that the work is a paper, which the services for papers should know

There are as many ways of writing a reference as there are journals: with initials before the family name or behind it, with a
stop, a colon, a comma, a year or nothing before the title, and some give no title at all. Each is read by its form alone; what
fits none of them has no title here, and is looked up by all its words."""

from __future__ import annotations

import re
import unicodedata

from .sentences import LITTLE, MONTH, plainly

WORD = re.compile(r"\w+(?:['\u2019\u02bc]\w+)*")
GREEK = re.compile(r"(?<![Ͱ-Ͽ])[α-ω](?![Ͱ-Ͽ])")
ET_AL = re.compile(
    r"(?-i:(?<=[a-z][a-z])et al\.)|(?:\band\s+|&\s*)?\b(?:et\.?\s+al(?:ii|ia)?\b\.?|others\b|u\.\s?a\."
    r"|и\s+др(?:угие)?\b\.?|та\s+ін\b\.?)|\u2026|\.\.\.",
    re.I,
)
UNDATED = r"forthcoming|in press|to appear|submitted|accepted|n\.\s?d\."  # what stands in the place of a year
ASIDE = re.compile(
    rf"\((?:[^()]*\b(?:1[5-9]|20)\d\d[^()]*|{UNDATED}|eds?\.?|editors?|hrsg\.?|ред\.?)\)|\b(?:1[5-9]|20)\d\d[a-z]?\b|\beds?\.|\beditors?\b|\bedited by\b|^\s*(?:\[[^\]]{{1,20}}\]|\(?\d{{1,3}}[.)])|[*\u2020\u2021\u00a7]",
    re.I,
)
# between two people; "Y." is an initial
JOINS = re.compile(r"\s*(?:;|&|\b(?:and|AND|And|und|et|y|e|и|та)\b(?!\.))\s*")
# "Roe S.andLee K.", out of a PDF
GLUED = re.compile(r"(?<=\.)(?=(?:and|und)[A-Z])|(?<=[a-z])(?=and[A-Z]\.)|(?<=[.a-z]and)(?=[A-Z])|(?<=\.und)(?=[A-Z])")
# the bytes of UTF-8 as Windows shows them
SPOILT = re.compile(
    "[Â-ô][\u0080-\u00bfŒœŠšŸŽžƒ\u02c6\u02dc\u2013\u2014\u2018-\u201e\u2020-\u2022\u2026\u2030\u2039\u203a\u20ac"
    "\u2122]+"
)
LOST = "\ufffd"  # a letter of a name that a record has lost
SUFFIX = frozenset("jr sr ii iii iv phd md dr prof".split())
ROMAN = frozenset(("II", "III", "IV"))
# "Smith JA", but not "John A."
SHORTLY = re.compile(
    r"\s*[^\W\d_][\w'\u2019\u2010-]+(?:\s+[^\W\d_][\w'\u2019\u2010-]+)?\s+(?:(?![a-z])[^\W\d_]){1,3}\s*"
)
PARTICLES = frozenset(
    "d de da do dos das di del della der den van von zu zur la le el al bin ibn ben ter ten af av y e i und".split()
)
GROUPS = frozenset(
    """
team group groups collaboration collaborations consortium institute institution university college school department
ministry office agency commission committee council organization organisation association society federation foundation
bank center centre laboratory laboratories lab labs network project initiative inc ltd llc gmbh corp corporation company
community contributors developers authors press government administration bureau service services union nations world
national international european research ai openai google deepmind centers centres meta microsoft nvidia anthropic
wikipedia github
""".split()
)
# words of the name of a group that signs a work
SIGNS = frozenset(
    """
team group collaboration consortium institute institutes institution department ministry office agency commission
committee council organization organisation association society foundation centre center centres centers panel
investigators trialists network initiative authority bureau administration board federation
""".split()
)
BETWEEN = frozenset("of for the on in to and at de la du des et und für der".split())


# ---- the title
# ----------------------------------------------------------------------------------------------------------

YEAR = r"(?:1[5-9]|20)\d\d[a-z]?"
QUOTED = re.compile(
    r"(?:[\u201c\u00ab\u201e]|\"(?=\S))([^\u201c\u201d\"\u00ab\u00bb]{8,400})[\u201d\"\u00bb\u201c]"
    r"|(?<!\w)[\u2018']([^\u2018\u2019']{20,300})[,.?!]?[\u2019'](?!\w)"
)
STOP = re.compile(
    r"(?<=[^\W\d_][^\W\d_])(?<!\b[Vv]s)(?<!\bNo)(?<!\bSt)(?<!\bDr)(?<!\b[Vv]ol)(?<!\bJr)\.+\s+(?=\W*\w)"
    r"|(?<=\bJr)\.\s+(?=[A-Z]\w*\s+[a-z])|[?!]\.?\s+|(?<=[\d)\]\u2019'])\.\s+|\s*//\s*|\s+/\s+"
)
_WORD = r"\W?[^\W\d_][\w'\u2019-]*"
_LINK = r"(?!(?:and|et|und|y|e|i|de|den|der|van|von|del|della|da|di|dos|la|le|ter|zu)\b|d['\u2019])"
INITIAL = re.compile(
    r"(?<=\b[^\W\d_])\.\s+(?="
    + _LINK
    + r"[a-z]|"
    + _WORD
    + r"(?:\s*:\s|\s+and\s+(?:[a-z]|"
    + _WORD
    + r"\s+"
    + _WORD
    + r"\s+"
    + _WORD
    + r"[\s:])|\s+"
    + _LINK
    # "Lee K. Videos and their", "Lee K. Deep Learning For Cats"; not "K. Lee, A. Roe"
    + r"(?:[a-z\d(]|"
    + _WORD
    + r"(?:[:?!]|\s+"
    + _LINK
    + r"\w[\w'\u2019-]*(?!\.?,)))))"
)
COLON = re.compile(r"[^:]{3,}?(?:\b[^\W\d_]\.|\bal\.?|\(\s*" + YEAR + r"\s*\))\s*:\s+")  # "Smith, J., Roe, B.: A title"
# "Jane Smith. 2020. ", "Smith, J. (2020). "
DATED = re.compile(
    r"([^():\d]{3,}?)[.,;]\s*" + YEAR + r"[.:]\s+|([^():]{3,}?)\(\s*" + YEAR + r"[^()]{0,20}\)\s*[.,:]?\s*"
)
# People with their initials, in all the ways of writing them; a capital is any letter that is no small one, Latin or
# Cyrillic
_BIG = r"[^\W\d_a-zß-öø-ÿа-џ]"
_FAMILY = rf"(?:(?:de|da|do|dos|das|di|del|della|der|den|van|von|vom|zu|zur|la|le|el|al|bin|ibn|ben|ter|ten|af|av)\s+)*(?:[dlDLO]['\u2019])?{_BIG}[\w'\u2019\u02bc-]+(?:\s+(?:(?:de|da|van|von|der|la|di)\s+)*{_BIG}[\w'\u2019-]+){{0,2}}"
_DOTTED = rf"{_BIG}[^\W\d_A-Z]?\.(?:\s?-\s?\w\.|\s?{_BIG}[^\W\d_A-Z]?\.){{0,4}}"
# "Smith, J. A.", "Smith J.", "Smith JA", "Smith J A 2001", "J. A. Smith"
NAMED = [
    re.compile(one)
    for one in (
        rf"{_FAMILY},?\s*{_DOTTED}",
        rf"{_FAMILY},?\s+(?:{_BIG}(?:\s{_BIG}){{1,3}}(?=\s*(?:[,;:(]|{YEAR}\b|(?:and|&|et)\s))|{_BIG}{{1,3}}(?:-{_BIG}{{1,2}})?(?![\w-]))",
        rf"{_DOTTED}\s*{_FAMILY}",
    )
]
# "Ann B. Smith", "J. Ann Roe", "A. Smith"
FULL = re.compile(rf"(?:{_DOTTED}\s*)?{_BIG}[\w'\u2019-]+(?:\s+{_DOTTED})?\s+{_FAMILY}|{_DOTTED}\s*{_FAMILY}")
MIDDLE = re.compile(rf"\s*{_FAMILY}(?:[,;.:]|\s+(?:and|et|und|y|e)\s+{_BIG}|\s*&)")  # "Ann B." may be "Ann B. Smith, "
# how a long word ends that is no abbreviation: "Clustering", not "Endocrinol"
UNCUT = re.compile(r"(?:[aeiouy]|ing|ion|ment|al|(?<!h)er|or|en|ct|(?<!phy)s)$")
STOPPED = re.compile(rf"\s*(?:[.:]|\(?{YEAR}\b|\((?:eds?|editors?|hrsg|dir|red)\b)", re.I)
# The journals of astronomy, as its papers write them and as the services do.
SHORT_NAMES = dict(
    pair.split("=")
    for pair in (
        "AJ=The Astronomical Journal;ApJ=The Astrophysical Journal;ApJL=The Astrophysical Journal "
        "Letters;ApJS=The Astrophysical Journal Supplement Series;A&A=Astronomy & Astrophysics;"
        "A&AS=Astronomy and Astrophysics Supplement Series;A&ARv=The Astronomy and Astrophysics Review;A&A "
        "Rv=The Astronomy and Astrophysics Review;ARA&A=Annual Review of Astronomy and Astrophysics;"
        "MNRAS=Monthly Notices of the Royal Astronomical Society;QJRAS=Quarterly Journal of the Royal "
        "Astronomical Society;PASP=Publications of the Astronomical Society of the Pacific;"
        "PASJ=Publications of the Astronomical Society of Japan;PASA=Publications of the Astronomical Society of "
        "Australia;AcA=Acta Astronomica;RMxAA=Revista Mexicana de Astronomia y Astrofisica;"
        "NatAs=Nature Astronomy;Natur=Nature;Sci=Science;SSRv=Space Science Reviews;Ap&SS=Astrophysics and Space "
        "Science;NewA=New Astronomy;NewAR=New Astronomy Reviews;AN=Astronomische Nachrichten;"
        "JCAP=Journal of Cosmology and Astroparticle Physics;JHEP=Journal of High Energy Physics;SoPh=Solar "
        "Physics;RNAAS=Research Notes of the AAS;RAA=Research in Astronomy and Astrophysics;"
        "OJAp=The Open Journal of Astrophysics;PhRvL=Physical Review Letters;PhRvD=Physical Review D;PhR=Physics "
        "Reports;Icar=Icarus;PNAS=Proceedings of the National Academy of Sciences"
    ).split(";")
)
SHORTENED = re.compile(
    r"(?<![\w&.])(" + "|".join(sorted(map(re.escape, SHORT_NAMES), key=len, reverse=True)) + r")(?![\w&])"
)
# a journal, a volume and a page
_PLACED = (
    r"([^\W\d][^\d,;(]{1,90}?)\.?,?\s+(\d{1,4})(?:\s*\(\d+\))?(?:\s*[,:]\s*(?:\d{1,2},\s*)?"
    r"|\s+(?=[A-Za-z]?\d{2}))([A-Za-z]{0,2}\d+)"
)
DATED_PLACE, CLOSED_PLACE = (
    re.compile(rf"\b({YEAR})\)?[.,;:]?\s*{_PLACED}"),
    re.compile(rf"\W*{_PLACED}[^()]{{0,20}}?(?:\(|,\s*)({YEAR})\b"),
)
# a family name in capitals that looks like initials, and what stands behind it
CAPITALS, LETTERS = re.compile(r"\s*[A-Z]{2,3}\s*"), re.compile(r"\s*[A-Z](?:\.(?:[\s-]*[A-Z]\.)*(?:[\s-]*[A-Z])?)?\s*")
# words of the names of journals
ABBREVIATED = (
    "J|Ann|Proc|Trans|Rev|Lett|Nat|Sci|Phys|Chem|Biol|Med|Comput|Int|Am|Acad|Soc|Stat|Math|Bull|Arch|Appl|Eng|Environ"
    "|Clin|Comm|Commun|Invent|Adv|Eur"
)
JUNIOR = re.compile(r",?\s+(?:Jr|Sr|II|III)\b\.?")
NEXT = re.compile(
    r"(?:\.(?=\s+and\s))?\s*(?:[,;]\s*(?:(?:and|und|et|y|e|и)\s+(?!al\b)|&\s*)?|\s(?:and|und|et|y|e|и)\s+(?!al\b)|&\s*)"
)
OTHERS = re.compile(
    r"\s*[,;]?\s*(?:(?:and|&)\s+)?(?:et\.?\s+al(?:ii|ia)?\b\.?|others\b\.?|co-?workers\b|и\s+др\.|та\s+ін\.)", re.I
)
# what stands between the people and the title: a stop, a year
BEHIND = re.compile(
    rf"(?:\s*,?\s*\(?\b(?:eds?|editors?|hrsg|dir|red|ред)\b\.?\)?)?(?:\s*[,.]?\s*\(?\s*\b{YEAR}(?:,?\s*{MONTH}\b\.?(?:\s*\d{{1,2}})?)?\s*\)?\s*[.,:;]?\s*|\s*[,.]?\s*\((?:{UNDATED})\)\s*[.,:;]?\s*|\s*[.,:;]\s*|\s+)",
    re.I,
)
# "J. Appl. Phys. 5, 12", "Nature, vol. 5", "Blood 1997 90: 14": a journal, and its volume; not the year alone, which
# any title may have behind it, nor "Llama 2: Open", nor a book, "Real Boats, vol. 74 of Studies in Ponds"
# "npj 2D Materials", "eLife"
_SAID = (
    r"(?:[A-ZА-Я](?:[\w.&'\u2019/-]*|:(?=\s))|of|and|the|for|in|on|de|des|der|die|du|la|et|und|für|di|journal|letters"
    r"|&|npj|[1-4]D|[a-z][A-Z]\w+)"
)
JOURNAL = re.compile(
    rf"{_SAID}(?:\s+{_SAID}){{0,11}},?\s*(?:\(?(?:[Vv]ol(?:ume|s)?|[Bb]d|[Tt]|Т)\b\.?\s*(?!{YEAR}\b|\d+\s+of\s+[A-Z])\d|(?!{YEAR}\b)[A-Z]?\d+[A-Z]?\s*(?:\(\s*\w|\s\d+\s?[-\u2013]\s?\d|(?<=\s)[A-Z]?\d{{2,6}}\W*$|[,:;]\s*(?:[a-z]{{1,8}}\b\.?\s*){{0,3}}[A-Za-z]?\d)|{YEAR}\s*[;,:(]?\s*(?:[Vv]ol\.?\s*)?\d+\s*(?:[(,:;.]|$)|{YEAR}\s*;\s*(?:\(\d+\)\s*:\s*)?[A-Z]{{0,3}}\d|\(\s*{YEAR}\s*\)\s*,?\s*(?:pp?\.\s*)?\d)"
)
# what is no part of a title
BESIDE = re.compile(
    r",\s+(?=[Ii]n:?\s+(?:Proc|[A-Z0-9])|[Vv]ol(?:ume|\.)?\s*\d+\s+of\s+[A-Z]|(?:Proceedings|Proc\."
    r"|Transactions)\s|(?:doi|DOI)\b|(?:\d+(?:st|nd|rd|th)|first|second|third|fourth|fifth|sixth|seventh|eighth"
    r"|ninth|tenth|rev(?:ised)?\.?)\s+[Ee]d)|\s+(?=https?://|arXiv)|\u201d(?=\s)"
)
# the words are parted for sure, or capitals in a row could be cut in a million ways
LAST = re.compile(r"[,;]\s+((?:(?:[A-Z][\w.&'\u2019-]*|of|and|the|for)(?:\s+|$))+)$")
TAIL = re.compile(
    r"(?:[,.;]?\s*(?:\(?\b"
    + YEAR
    + r"\b\)?|\b(?:vol(?:ume|\.)?|no\.|pp?\.)\s*\d+\S*|\[[^\]]*\]|\((?:\d+(?:st|nd|rd|th)|rev(?:ised)?|first|second"
    r"|third)\s+ed[^)]*\)|\b" + MONTH + r"\b\.?(?:\s+\d{1,2})?))+\s*[.,]*$",
    re.I,
)
NO_TITLE = re.compile(
    r"\s*(?:[Ii]n:|in\s+(?=(?:the\s+)?[A-Z\d])|Ph\.?\s?D|(?:Doctoral |Master'?s? )?(?:[Tt]hesis"
    r"|[Dd]issertation)\b|[Aa]r[Xx]iv\b(?!:\s+[a-z]+\s+[a-z])|CoRR|bioRxiv|medRxiv|https?:|doi\b|URL\b"
    r"|Available\b|Accessed\b|Retrieved\b|Proc\.|J\.\s|IEEE Trans|ACM Trans)"
)
PLACE = re.compile(
    NO_TITLE.pattern
    + r"|\s*(?:In:?\s|(?:\w+ ){0,3}(?:Proceedings|Journal|Transactions|Annals|Bulletin|Letters|Archives|Quarterly"
    r"|Magazine|Review|Reviews|Conference|Acta)\b|IEEE\b|ACM\b|Advances in\b)"
)
LATEX = re.compile(r"\\[\"'`^~=.uvHcdbkr](?:\s*\{(\w)\}|(?<=[\"'`^~=.])(\w))")  # "Sch\\"olkopf", as BibTeX has it


# and what stands behind it, if nothing but a comma parts the people from the title
WHOLE_NAME = re.compile(r"([^,;:]{3,60}?)(?:,\s+(?:(?:and|&)\s+)?|\s+(?:and|&)\s+)")
# in a title in small letters only names have a capital: it has ended, or a journal, a series or a publisher follows
NEW_PIECE = re.compile(
    r",\s+(?=[A-Z](?![IVX]*\b)|(?:to appear|in press|preprint|submitted|accepted|unpublished|forthcoming)\b)"
)


def is_names(piece: str, first: bool = True) -> bool:
    """Whether a piece of a reference names people, or whoever signs it, and says nothing: the `first` one, or what
    comes after it, where an initial has to show it."""
    said = re.findall(r"\w[\w'\u2019-]*", ET_AL.sub(" ", ASIDE.sub(" ", piece)))
    small = [
        word
        for word in said
        if word[0].islower() and re.split(r"[-'\u2019]", word)[0] not in PARTICLES | {"and", "und", "others"}
    ]
    initials = len(re.findall(r"\b[^\W\d_]\.", piece))
    listed = len(re.findall(r"[,;&]|\band\b", piece)) + 0.5 * initials
    if (
        first
        and 1 < len(said) <= 20
        and any(word.lower() in SIGNS for word in said)
        and not any(word[0].isdigit() for word in said)
        and {*small} <= BETWEEN
    ):
        return True  # "Panel on Prevention of Falls in Older Persons, Society of Geriatrics"
    if (
        any(word[0].isdigit() for word in said)
        or len(small) > (0.13 * len(said) if listed >= 3 else 0)
        or not first
        and not initials
    ):
        return False
    return listed >= 1 and len(said) <= 4.5 * (listed + 1) or first and len(said) <= 3


def goes_on(piece: str) -> bool:
    """Whether what stands behind a question mark is still the title: "Forgery? Investigating Replication in Models"."""
    said = WORD.findall(piece)
    return (
        len(said) > 2
        and not PLACE.match(piece)
        and not re.search(r"\d", piece)
        and (
            sum(word.islower() and word not in ("of", "and", "the", "for", "in") for word in said) > 0
            or len(said) > 4
            or said[0] in ("A", "An", "On", "How", "What", "Why", "Towards", "Toward")
        )
    )


def is_journal(entry: str, at: int) -> bool:
    """Whether a journal and its volume stand here: "Phys. Rev. B 5, 12"; not a title in capitals and then the journal."""
    found = JOURNAL.match(entry, at)
    # "On Boats and Ponds of the North J. Ponds 5 12-9": no mark tells them apart
    if found and re.search(r"\s\d+\s\d+\s?[-\u2013]\s?\d$", found.group()) and len(WORD.findall(found.group())) > 10:
        return False
    pieces = (
        [piece for part in STOP.split(found.group()) if (piece := [word for word in part.split() if word[0].isalpha()])]
        if found
        else []
    )
    return bool(found) and not any(
        len(piece) > 2 or len(piece[-1].rstrip(".")) > 6 and UNCUT.search(piece[-1].rstrip("."))
        for piece in pieces[:-1]
    )


def people_end(entry: str, begin: int) -> int:
    """Where the people end whom a reference names at its beginning, each with initials; 0 where it begins otherwise."""
    at, end, forms_ = begin, 0, NAMED
    while not is_journal(entry, at):  # "J. Biol. Chem. 5" looks like the name of a person
        name = next(filter(None, (one.match(entry, at) for one in forms_)), None)
        # "Open Ponds, J. Boats 5, 1"
        if (
            not name
            or end
            and (journal := re.search(r",\s+(?=J\.)", name.group()))
            and is_journal(entry, at + journal.end())
        ):
            break
        stop = junior.end() if (junior := JUNIOR.match(entry, name.end())) else name.end()
        others, more, short = OTHERS.match(entry, stop), NEXT.match(entry, stop), name.re is NAMED[1]
        if short and not others and not more and not STOPPED.match(entry, stop):
            break
        if (
            not end
            and name.re is NAMED[0]
            and "," not in name.group()
            and not others
            and not more
            and MIDDLE.match(entry, stop)
        ):
            return 0
        end, forms_ = stop, NAMED[1:2] if short else NAMED[::2]  # "Smith JA", and so they are all
        if others:
            return others.end()
        if not more:
            break
        at = more.end()
    return end


def goes_on_with_names(entry: str, at: int) -> bool:
    """Whether people with their first names stand here, up to the next stop: "Bo Lee, J. Ann Roe, and Cy Fox. A title
    of"."""
    stop, count = STOP.search(entry, at), 0
    while stop and at < stop.start():
        more = NEXT.search(entry, at, stop.start())
        if is_journal(entry, at) or not FULL.fullmatch(entry[at : more.start() if more else stop.start()].strip()):
            return False
        at, count = more.end() if more else stop.start(), count + 1
    if not stop or "/" in stop.group():  # a title and its journal: "Boats // Ponds of the north"
        return False
    behind = entry[stop.end() :]
    return (
        count > 1
        or count == 1
        and not PLACE.match(behind)
        and not is_journal(behind, 0)
        and sum(word.islower() for word in WORD.findall(STOP.split(behind)[0])) > 2
    )


def whole_names_end(entry: str, begin: int) -> int:
    """Where the title begins behind people with their whole names and nothing but commas between them and it, as
    mathematicians write: "Ann B. Roe and Bo Lee, On the boats of paper, J. Ponds 5 (2010), 1-9"; `begin` where the
    entry does not look so."""
    at = begin
    while (found := WHOLE_NAME.match(entry, at)) and FULL.fullmatch(found[1].strip()):
        at = found.end()
    behind = re.split(r",\s", entry[at:], maxsplit=1)[0]
    says = sum(word.islower() and len(word) > 2 for word in WORD.findall(behind)) > 0 and behind[:1].isupper()
    return (
        at
        if at > begin
        and says
        and not PLACE.match(behind)
        and not is_journal(entry, at)
        and re.search(YEAR, entry[at + len(behind) :])
        else begin
    )


def title_at(entry: str) -> tuple[int, int] | None:
    """Where the title of a reference stands, as far as its form tells: in quotation marks; or behind the authors, or
    the year behind them, up to the next stop, or the journal. None where there is none, as in "O. Virtanen, Agron. 3,
    44-50 (1999)"."""
    quoted = QUOTED.search(entry)
    if quoted and len(WORD.findall(quoted[1] or quoted[2])) >= 2:
        n = 1 if quoted[1] else 2
        end = quotes_end(entry, quoted.start(n)) if n == 1 else quoted.end(n)
        return quoted.start(n), quoted.start(n) + len(entry[quoted.start(n) : end].rstrip(" ,."))
    lead = re.match(r"\s*(?:\[[^\]]{1,20}\]|\(?\d{1,3}[.)])\s+", entry)
    begin = start = listed = lead.end() if lead else 0
    people = people_end(entry, begin)
    colon, dated, behind = (
        COLON.match(entry, begin),
        DATED.match(entry, begin),
        BEHIND.match(entry, people) if people else None,
    )
    if (
        behind
        and (entry[people - 1] == "." or behind.group().strip() or entry[:people].endswith("others"))
        and not (behind.group().strip() in ("", ",") and goes_on_with_names(entry, behind.end()))
    ):
        start = behind.end()
        # "J. Roe, Bo Lee, A title"
        if behind.group().strip() == "," and (after := whole_names_end(entry, start)) > start:
            start = listed = after
    elif colon and is_names(colon[0].rstrip(": ")):
        start = colon.end()
    elif (
        dated
        and is_names(dated[1] or dated[2])
        and not re.search(r"\.\s+[^.]*\b(?!" + _LINK[3:-1] + r")[a-z]{3,}[^.]*$", dated[1] or dated[2])
    ):
        start = dated.end()
    else:
        for after, before, stops in sorted(
            {(m.end(), m.start(), one is STOP) for one in (STOP, INITIAL) for m in one.finditer(entry, begin)}
        ):
            if not is_names(entry[start : before + 1], start == begin):
                break
            if stops or not goes_on_with_names(entry, after):  # "Ann F. Lee Roe and Bo Fox. A title"
                start = after
        start = start if start > begin else (listed := whole_names_end(entry, begin))
    ends = sorted(
        (m.start() + (m[0][0] in "?!"), m.end(), m[0][0] in "?!" and "." not in m[0])
        for one in (STOP, INITIAL)
        for m in one.finditer(entry, start + 3)
    ) + [(len(entry), len(entry), False)]
    end = next(
        (
            a
            for n, (a, b, asks) in enumerate(ends)
            if not (asks and n + 1 < len(ends) and goes_on(entry[b : ends[n + 1][0]]))
        ),
        len(entry),
    )
    inside = BESIDE.search(entry, start, end)
    end = inside.start() if inside else end
    end = piece.start() if listed > begin and (piece := NEW_PIECE.search(entry, start, end)) else end
    # "flows J. Stat. Phys. 133 435-47"
    place = next(
        (
            m.start()
            for m in re.finditer(rf",\s+|(?<=[a-z])\s+(?=(?:{ABBREVIATED})\.)", entry[start : end + 1])
            if is_journal(entry, start + m.end())
        ),
        None,
    )
    said = TAIL.sub("", entry[start : start + place if place else end]).rstrip(" .,;:")
    # "Boats, Oslo University Press", "Boats (Oslo University Press, 2001)"
    while (last := LAST.search(said) or re.search(r"\s+\(([^()]{3,90})\)?$", said)) and (
        PRESS.search(last[1]) or HOUSE.search(last[1])
    ):
        said = said[: last.start()]
    if (
        sum(len(word) > 1 for word in WORD.findall(said)) < 2
        and not (len(said) > 6 and said[:1].isupper())
        or NO_TITLE.match(said)
        or is_journal(entry, start)
        or is_place(said)
        or len(said) < 30
        and re.search(r"\bet\.? al$", said)
    ):
        return None
    return start, start + len(said)


def quotes_end(entry: str, begin: int) -> int:
    """Where the quotation marks close that have opened before `begin`, those of a word inside left out: "The meaning of
    "likely" in talk"."""
    marks = [m.start() for m in re.finditer('[\u201c\u201d"\u00ab\u00bb]', entry[begin : begin + 400])]

    def opens(at):
        return entry[begin + at - 1].isspace() and at + 1 < len(entry) - begin and not entry[begin + at + 1].isspace()

    inside = 0
    for at in marks:
        if at and opens(at):
            inside += 1
        elif not inside:
            return begin + at
        else:
            inside -= 1
    return begin + next((at for at in marks if at > 7), 0)


def is_place(piece: str) -> bool:
    """Whether a piece is a journal with its numbers: "Agron. 3, 44-50 (1999)", "Biology of ponds 9, e56038"."""
    said = WORD.findall(piece)
    return (
        sum(word.isdigit() for word in said) >= 2
        and not any(word.islower() and len(word) > 3 for word in said)
        or bool(re.fullmatch(r"[^\d,.:;]{2,70},?\s\d{1,4},\s*[a-z]{0,6}\d+", piece))
    )


def title_in(entry: str) -> str:
    """The words of the title that a reference gives; "" where there is none."""
    entry = LATEX.sub(r"\1\2", entry)
    at = title_at(entry)
    return " ".join(WORD.findall(entry[slice(*at)])[:30]) if at else ""


def unspoilt(text: str) -> str:
    """A text with the letters that were read in the wrong way on their path into the list: "CarrÃ\u00a9" for "Carré"."""

    def mended(found: re.Match) -> str:
        try:
            return b"".join(bytes([ord(c)]) if ord(c) < 256 else c.encode("cp1252") for c in found.group()).decode(
                "utf-8"
            )
        except UnicodeError:
            return found.group()

    return SPOILT.sub(mended, text)


def spelt_out(text: str) -> str:
    """A text plainly, and a Greek letter in it that is a sign by its name: "TNF-α" is "TNF-alpha" elsewhere."""
    return GREEK.sub(
        lambda m: unicodedata.name(m.group()).split()[-1].lower().replace("lamda", "lambda"), plainly(text)
    )


def spread(text: str) -> tuple[str, list[int]]:
    """The letters and digits of a text, plainly and in a row, and where each of them stands in it."""
    out, places = [], []
    for i, character in enumerate(text):
        for c in unicodedata.normalize("NFKD", character).lower():
            if c.isalnum():
                out.append(c)
                places.append(i)
    return "".join(out), places


def whole(title: str, entry: str) -> tuple[int, int] | None:
    """Where a title stands in a reference letter for letter, however it is hyphenated or cut into lines; not as a part
    of a longer one, unless a colon stands between them."""
    want, (have, places) = spread(title)[0], spread(entry)
    at = have.find(want) if len(want) > 5 else -1
    while at >= 0:
        start, end = places[at], places[at + len(want) - 1] + 1
        before, after = entry[:start].rstrip(" ({[\u2018'"), entry[end:].lstrip(" )}]\u2019'*")
        if (not before or not before[-1].isalnum()) and (
            not after or not after[0].isalnum() or after[:2] in ("In", "in", "//") or after[0].isdecimal()
        ):
            return start, end
        at = have.find(want, at + 1)
    return None


# ---- the people
# ---------------------------------------------------------------------------------------------------------


def is_initials(word: str) -> bool:
    letters = re.sub(r"[.\-\u2010\u2011]", "", word)
    # "J.D.B.J."
    return (0 < len(letters) <= 3 or word.count(".") >= len(letters) - 1) and letters.isalpha() and letters.isupper()


class Person:
    """A name, as a reference or a record has it: its words, and the initials beside them."""

    def __init__(self, said: str, words: list[str], initials: str, family: str = ""):
        self.said, self.words, self.initials = said, words, initials
        self.family = [
            part
            for word in family.split()
            for part in re.split(r"[-\u2010\u2011]", word)
            if part and part.lower() not in PARTICLES
        ]


def person(said: str, family: str = "", numbered: bool = False) -> Person | None:
    """A name out of its words; None for what is none. `family` is known of what a record gives apart. Capitals behind a
    family name alone are initials, "Smith MD", "Smith JR", and "Ivanov II" as well, unless he is the second of his name
    (`numbered`)."""
    apart = re.sub(r"(?<![^\W\d_])([^\W\d_])\.(?=[^\W\d_]{2})", r"\1. ", said)  # "A.B.Smith"
    every = re.findall(rf"[^\W\d_](?:[^\W\d_]|['\u2019\u02bc`\u00b4.\-\u2010\u2011{LOST}](?=[^\W\d_]))*\.?", apart)
    tokens = [one for one in every if one.strip(".").lower() not in SUFFIX]
    if (
        len(every) == 2
        and tokens == every[:1]
        and not is_initials(every[0])
        and is_initials(every[1])
        and not (numbered and every[1] in ROMAN)
    ):
        tokens = every
    words, short = (
        [one.strip(".") for one in tokens if not is_initials(one)],
        [one for one in tokens if is_initials(one)],
    )
    # "LI X", "NG A"
    if not words and len(short) > 1 and (names := [one for one in short if len(one) > 1 and one.isalpha()]):
        words, short = names[:1], [one for one in short if one is not names[0]]
    # "Van den Berg"
    words = [
        one
        for one, after in zip(words, [*words[1:], ""])
        if one not in PARTICLES and not (after in PARTICLES and one.lower() in PARTICLES)
    ]
    return (
        Person(" ".join(said.split()), words, "".join(re.findall(r"[^\W\d_]", "".join(short))), family)
        if words or short
        else None
    )


def people_in(said: str) -> tuple[list[Person], bool]:
    """The people whom the beginning of a reference names, and whether it says that there are others."""
    said, more = ET_AL.subn(" ; ", ASIDE.sub(" ", GLUED.sub(" ", said)))

    def alone(one):
        return len(one.words) == 1 and not one.initials

    chunks = []  # what stands between two commas, and whether it begins another person for sure
    for group in JOINS.split(said):
        pieces, last = re.split(r"[,:]", group.rstrip(" .")), None
        for n, piece in enumerate(pieces):
            one = person(piece.strip(" ."), numbered=n + 1 < len(pieces) and not SHORTLY.fullmatch(pieces[n + 1]))
            if not one and last and alone(last) and is_initials(piece.strip(" .")):  # "Smith, MD, Jones, AB"
                one = Person(piece.strip(" ."), [], re.sub(r"\W", "", piece))
            # "LI, P. H., WU, F."
            elif (
                n + 1 < len(pieces)
                and CAPITALS.fullmatch(piece)
                and LETTERS.fullmatch(pieces[n + 1])
                and not (last and alone(last))
            ):
                one = Person(piece.strip(), [piece.strip()], "")
            if one:
                chunks.append((one, n == 0))
            last = one
    if (
        len(chunks) > 2
        and all(alone(one) for one, _ in chunks)
        and chunks[-1][1]
        and not any(first for _, first in chunks[1:-1])
    ):
        # "Roe, Lee, Fox, and Berg": family names alone, for the last one has no first name
        return [one for one, _ in chunks], more > 0
    out: list[Person] = []
    n = 0
    while n < len(chunks):
        one = chunks[n][0]
        after = chunks[n + 1] if n + 1 < len(chunks) else None
        if after and not after[1] and one.words and not one.initials and not after[0].words:  # "Smith, J."
            out.append(Person(f"{one.said}, {after[0].said}", one.words, after[0].initials))
            n += 1
        # "Smith, John", "Smith, John A."
        elif (
            after
            and not after[1]
            and alone(one)
            and len(after[0].words) <= 2
            and (not n or alone(after[0]) or after[0].initials)
        ):
            out.append(Person(f"{one.said}, {after[0].said}", [*one.words, *after[0].words], after[0].initials))
            n += 1
        elif one.words:
            out.append(one)
        n += 1
    return out, more > 0


def is_group(one: Person, alone: bool = True) -> bool:
    """Whether a name is that of a group, or may be: a word that stands `alone`, "Nvidia", unless it is known for a
    family name."""
    words = [word.lower() for word in one.words]
    return (
        any(part in GROUPS for word in words for part in re.split(r"[-\u2010]", word))
        or alone
        and len(words) == 1
        and not one.initials
        and not one.family
        or len(words) > 5
    )


def authors_of(entry: str, start: int, end: int) -> tuple[list[Person], bool]:
    """The people whom a reference names, its title standing from `start` to `end`: before the title, or, as in "Title /
    A. Smith, B. Roe // Journal", behind a stroke after it."""
    people, more = people_in(entry[:start].rstrip(' "\u201c\u00ab'))
    behind = re.match(
        r"\s*(?:\[[^\]]*\]\s*)?(?:(?<=\s)/|/(?=\s))(?!/)\s*(.+?)(?:\s*//|\s*\[|\.\s+[-\u2013\u2014]|$)", entry[end:]
    )
    if behind:
        named, others = people_in(behind[1])
        return named or people, others or not named and more
    return people, more


def family(one: Person) -> str:
    # "Smith, John", "Smith JA"; not "J. A. Smith"
    first = "," in one.said or one.initials and is_initials(one.said.split()[-1])
    return one.words[0 if first else -1]


def signers(entry: str, title: str) -> list[Person]:
    """The people whom a reference names before its title, without a group."""
    place = whole(title, entry)
    return [
        one
        for one in people_in(entry[: place[0]] if place else entry[:80])[0]
        if one.words and not is_group(one, alone=False)
    ]


def signer(entry: str, title: str) -> str:
    """The family name of the first person whom a reference names; "" where there is none, or a group comes first."""
    place, people = whole(title, entry), signers(entry, title)
    first = next(iter(people_in(entry[: place[0]] if place else entry[:80])[0]), None)
    return family(people[0]) if people and first and people[0].said == first.said else ""


def families(entry: str, title: str) -> list[str]:
    """The family names of the first three people of a reference, plainly; of one who stands alone the first name as
    well."""
    people = signers(entry, title)[:3]
    names = [family(one) for one in people]
    if len(people) == 1 and len(people[0].words) == 2:
        names = [" ".join([*(word for word in people[0].words if word != names[0]), names[0]])]
    return [name for one in names if (name := re.sub(r"[^\w\s-]", "", plainly(one)).strip())]


# ---- what kind of a work it is
# -------------------------------------------------------------------------------------------

# where papers stand: a journal with its volume and pages, a conference, an archive of preprints
ARCHIVE = r"\barxiv\b|\bcorr\b,?\s*abs|\b(?:bio|med|chem|psy|soc)a?rxiv\b|\bpreprint\b"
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
PRESS = re.compile(
    r"\b(?:press|publish(?:ers?|ing)|verlag|books|wiley|springer|elsevier|routledge|mcgraw|pearson|prentice"
    r"|addison|o'?reilly|norton|penguin|harper|blackwell|sage|chapman|crc|academic)\b",
    re.I,
)
# a chapter in a book that somebody has edited
EDITED = re.compile(r"\b(?:[Ii]n|[Dd]ans|[Ee]n|В):?\s.*?\b(?:eds?|editors?|dir|hrsg|ред)\b", re.S)
NO_JOURNAL = re.compile(
    rf"(?:[Ii]n|[Dd]ans|[Ee]n|В)\b:?\s|{MONTH}\b|.*\b(?:[Pp]ress|[Pp]ublish\w*|[Vv]erlag|[Tt]hes[ei]s|[Dd]issertation|[Aa]ccessed|[Rr]etrieved|[Aa]vailable|https?|www|URL|[Oo]nline)\b"
)
# what stands behind the name of a journal
VOLUMED = re.compile(
    r"[\d;(\[]|(?:^|[,.\s])(?:[Vv]ol(?:ume|s)?|[Bb]d|[Nn]o|[Ii]ssue|[Pp]p?|[Aa]rt(?:icle)?|[Dd][Oo][Ii]|https?"
    r"|arXiv)\b[.:]?\s*(?=[\d:]|$)|\s//?\s|\s[-\u2013\u2014]\s"
)
# which gives out reports, and numbers them
HOUSE = re.compile(r"\b(?:institut\w*|universit\w*|laborator(?:y|ies)|department|ministry|agency)\b", re.I)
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


def years_in(text: str) -> list[int]:
    """The years that stand in a text, and may be pages; the beginning of a number of arXiv, "2008.02187", is none."""
    return [int(year) for year in re.findall(r"(?<![\d./])(?:1[4-9]|20)\d\d(?!\d|\.\d{4})", text)]


def year_in(entry: str) -> int:
    """The year of a reference that has a title and gives one year, neither in the title nor as a page; else 0."""
    at = title_at(entry)
    said = re.sub(r"\w?\d+\s*[-\u2010-\u2014]+\s*\w?\d+", " ", entry[: at[0]] + " " + entry[at[1] :]) if at else ""
    years = {int(year) for year in re.findall(r"(?<![\w./-])(?:19|20)\d\d(?!\w|\.\d{4})", said)}
    return years.pop() if len(years) == 1 else 0


def journal_in(entry: str) -> tuple[str, int]:
    """What stands behind the title of a reference, up to a number: its journal, if it has one, or a publisher, or a
    place; and its year. A service that knows journals tells which it is (works.Works.has_journal)."""
    at, year = title_at(entry), year_in(entry)
    behind = re.sub(r"^(?:[\W_]|\(?" + YEAR + r"\b)+", "", entry[at[1] :]) if at else ""
    name = VOLUMED.split(behind)[0].strip(' .,:;-\u2013\u2014"\u201d\u2019')
    return (
        (name, year)
        if year
        and 2 < len(name) <= 120
        and not NO_JOURNAL.match(behind[: len(name) + 4])
        and not re.search(ARCHIVE, name, re.I)
        else ("", 0)
    )


def place_in(entry: str) -> tuple[str, int]:
    """The volume and the first page that a reference gives behind the name of its journal, or the number of the paper,
    "026501"; "" and 0 for what it does not say."""
    name, year = journal_in(entry)
    behind = (
        re.split(
            r"\b(?:doi|https?|PMID|arXiv)\b", entry[title_at(entry)[1] :].partition(name)[2], maxsplit=1, flags=re.I
        )[0]
        if name
        else ""
    )
    said = re.sub(
        rf"\(?\b{year}\b\)?(?!\s*[-\u2010-\u2014]+\s*\d)(?:\s*{MONTH}\b\.?(?:\s*\d{{1,2}}\b)?)?|\b{MONTH}\b\.?\s*\d{{0,2}}(?=\W+{year}\b)",
        " ",
        behind,
    )
    pages = (
        [*re.finditer(r"(?<![\w.(])[A-Za-z]?([1-9]\d{0,5})\s*[-\u2010-\u2014]+\s*[A-Za-z]?\d{1,6}\b(?!\s*\))", said)]
        or [
            *re.finditer(
                r"(?::|,|\bpp?\.?)\s*[A-Za-z]?(?:0+(?=\d{4}))?([1-9]\d{0,5})\b(?!\s*(?:\(|pages\b|,\s*[Aa]rt))", said
            )
        ]
        or [re.search(r"(?<=\d)\s+[A-Z]?(?:0+(?=\d{4}))?([1-9]\d{1,5})\W*$", said)]
    )[-1]
    volume = re.search(r"\b[1-9]\d{0,3}\b", said[: pages.start()] if pages else said)
    return (volume[0], int(pages[1]) if pages else 0) if volume else ("", 0)


def in_full(entry: str) -> str:
    """A reference that gives no title, with the name of its journal written out where astronomers shorten it to
    letters: "A&A, 641, A6"."""
    at = people_end(entry, 0)
    return entry if title_in(entry) else entry[:at] + SHORTENED.sub(lambda m: SHORT_NAMES[m[1]], entry[at:])


def place_alone(entry: str) -> tuple[str, int, str, int]:
    """The journal, in full, the year, the volume and the first page of a reference that gives no title: "Roe, A. 2023,
    ApJ, 947, 84", "Roe A 2023 Phys. Scr. 5 084" or "A. Roe, Phys. Rep. 5, 12 (2010)"; "" and 0 if it is written
    otherwise."""
    said = in_full(entry)
    dated, closed = DATED_PLACE.search(said), CLOSED_PLACE.match(said, people_end(said, 0))
    year, name, volume, page = (
        dated.groups() if dated else (closed[4], *closed.groups()[:3]) if closed else ("0", "", "", "0")
    )
    return name.strip(" ."), int(year[:4]), volume, int(re.sub(r"\D", "", page))


def is_paper(entry: str) -> bool:
    """Whether a reference gives a title and says that the work is a paper, in a journal, at a conference or in an
    archive of preprints: these are what the services know; a book or a chapter of one, a report, a thesis or a page of
    the web may well be nowhere."""
    # "I C L R"
    said = re.sub(
        r"\b(?:[A-Z] ){3,}[A-Z]?\b", lambda m: m.group().replace(" ", "") + " ", re.sub(r"https?://\S+", " ", entry)
    )
    at = title_at(said)
    behind = said[at[1] :] if at else ""
    if len(WORD.findall(said[slice(*at)] if at else "")) < 2 or EDITED.search(behind) and not PRINTED.search(behind):
        return False
    if (
        NUMBERS.search(behind)
        and not PRESS.search(behind)
        and (PRINTED.search(behind) or not HOUSE.search(behind))
        and not BLOG.search(behind)
    ):
        return True
    return bool(PAPER.search(behind) or SHORT.search(behind)) and not OTHER.search(behind)


def is_preprint(entry: str) -> bool:
    """Whether a reference says that the work is in an archive of preprints."""
    return bool(re.search(ARCHIVE, entry, re.I))


def is_bare(entry: str) -> bool:
    """Whether a reference is people, a title and a year, and nothing that says where the work is: no book, no report,
    no page of the web, of which one would say who gives it out, looks like that, but many a paper that a language model
    has made up does."""
    at = title_at(entry)
    named, more = people_in(entry[: at[0]]) if at else ([], False)
    return (
        len(named) + more > 1
        and not re.search(r"[^\W_]", re.sub(rf"\b{YEAR}\b", " ", entry[at[1] :]))
        and not any(one.search(entry[slice(*at)]) for one in (NUMBERS, PRESS, HOUSE, OTHER, LAST))
    )


def abroad(entry: str) -> bool:
    """Whether a work is in another language than English, as its title shows, or that of the book around it, or as the
    reference says: the services have few of them."""
    title, behind = (entry[slice(*at)], entry[at[1] :]) if (at := title_at(entry)) else (entry, "")
    letters, (ours, theirs) = [c for c in title if c.isalpha()], little_words(title)
    marked = any("À" <= c < "\u0250" for c in letters)  # a letter with an accent
    english, others = little_words(behind.replace(journal_in(entry)[0] or "\0", " "))
    # "Travaux de Roe sur la glace et les lacs"; the name of a journal says nothing of the paper
    return (
        bool(ABROAD.search(entry))
        or 2 * sum(c > "Ͽ" for c in letters) > len(letters)
        or len(theirs) > ours
        and sum(len(word) > 1 for word in theirs) > 1
        or marked
        and len(theirs) >= max(1, ours)
        or len(others) > max(2, english)
    )


def little_words(text: str) -> tuple[int, list[str]]:
    """How many of the little words that join the others are English, and those of the other language that has the most
    of them."""
    said = [word.lower() for word in re.findall(r"[^\W\d_]+", text)]
    return sum(word in ENGLISH for word in said), max(
        ([word for word in said if word in little - ENGLISH] for name, little in LITTLE.items() if name != "en"),
        key=len,
    )


def never_listed(entry: str) -> bool:
    """Whether a paper is one that none of the services has as a rule: not printed yet, said at a meeting, in another
    language, or in an archive that they do not know."""
    at = title_at(entry)
    behind = at[1] if at else 0
    return bool(AWAITED.search(entry, behind) or SOON.search(entry) or ARCHIVES.search(entry, behind)) or abroad(entry)


def seldom_listed(entry: str) -> bool:
    """Whether a paper is of a time, or of a place and a time, whose papers Crossref and arXiv often do not have;
    OpenAlex has them."""
    years = years_in(entry)
    # whose papers are there from the first; of the other books of Springer the later ones
    return (
        bool(UNNUMBERED.search(entry))
        or bool(years)
        and max(years) < OF_LATE[bool(NO_DOI.search(entry))]
        and not re.search(r"\bIEEE\b|\bACM\b|\bLecture Notes\b" + r"|\bSpringer\b" * (max(years) >= 2000), entry)
    )


def unfinished(entry: str) -> str:
    """What stands in a reference in place of something that was to be filled in, "arXiv:2407.XXXX", "Firstname
    Lastname", or as a note to those who write the paper, "[Duplicate of Ref. 3 - remove]"."""
    found = BLANK.search(entry)
    return " ".join(found.group().split()) if found else ""
