# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""How a list of references looks, line by line."""

from __future__ import annotations

import re
from itertools import dropwhile

from ..text import PARTICLES

# How an entry by author and year begins: "Smith, J.", "Smith JP,", "J. P. Smith," or whatever stands before "(2020)"
AUTHOR = re.compile(
    r"[^\W\d_][\w'\u2019-]+,?\s+(?:[^\W\d_a-z]\.|[A-Z]{1,3}[,.\s]|\()"
    r"|(?:[^\W\d_a-z]\.[ -]?){1,4}\s*[^\W\d_][\w'\u2019-]+(?:[,.]|\s+and\b|\s+[^\W\d_a-z])|"
    r"[^\W\d_](?:[^.:;()]|(?<=\b[A-Z])\.){2,150}?[\s,.]\(?(?:19|20)\d\d[a-z]?\)?[.:,]"
)
# the names that begin an entry, written "Roe, A." or "Anna B. Roe and" or "Roe A,"; and no "MMLU (Roe et al., 2020)"
NAMED = re.compile(
    r"[^\W\d_a-z][\w'\u2019-]+(?:,\s+[^\W\d_a-z][\w.'\u2019-]*(?:[,;.]| [^\W\d_a-z]| and\b)|\s+[A-Z]{1,3}[,.])|"
    r"[^\W\d_a-z][\w.'\u2019-]*(?:\s+[^\W\d_a-z][\w.'\u2019-]*){1,3}(?:,|\.\s| and\b)"
)
NAME_AND_YEAR = re.compile(r"[^\W\d_a-z][\w'\u2019-]+,?\s+[A-Z]{1,3}\s+\(?(?:19|20)\d\d")  # "Roe AB (2010)"
FAMILY = re.compile(r"[^\W\d_a-z][\w'\u2019-]+,\s[^\W\d_a-z]\.")  # "Roe, A.", as no journal begins
# what stands for the authors of the entry before: "———. 2017b.", "---. Title", "—, 2005"; a dash before a name is a
# bullet
SAME = re.compile(
    r"[\u2014\u2015\u2e3a\u2e3b_](?:\s?[\u2014\u2015\u2e3a\u2e3b_])+|[\u2013-](?:\s?[\u2013-]){2,}"
    r"|[\u2014\u2015\u2e3a\u2e3b](?=\s?[.,:;(])"
)
DRAWN = re.compile(r"(?:,|and\b)\s")  # what stands behind the dash, where that is no letter but a line that is drawn
# how such a list is called, one name a line, by its language
_CALLED = {
    "en": r"""
        (?:(?:supplement(?:ary|al)|additional|online|appendix)\s+)?r ?eferences(?: and notes| cited)?APART
        notes and references
        reference list
        list of references
        b ?ibliography
        works cited
        literature(?: cited)?
        sources
        citations
    """,
    "ru, bg, mk, sr": r"""
        (?:список (?:использованной |цитируемой )?|използвана |цитирана |користена |коришћена )?литератур[аы]
        библиографи[яј]а?
        (?:список (?:использованных )?)?источник(?:и|ов)
        източници|извори|референци|референце
    """,
    "uk, be": r"""
        (?:список )?літератур[аи]
        (?:список (?:використаних )?)?джерел(?:а)?
        бібліографія|(?:спіс )?літаратур[аы]
    """,
    "de, nl": r"""
        literatur(?:verzeichnis|angaben|liste)?|quellen(?:verzeichnis|angaben)?|referenzen|bibliogra(?:ph|f)ie
        literatuur(?:lijst)?|referenties|bronnen(?:lijst)?
    """,
    "fr, es, ca, gl, pt, it, ro": r"""
        r[ée]f[ée]rences(?: bibliographiques)?
        refer[eê]ncias(?: bibliogr[aá]ficas)?|referències(?: bibliogràfiques)?
        riferimenti(?: bibliografici)?|referin[țţt]e(?: bibliografice)?
        bibliograf[ií]a|bibliografie|literatura citada|obras citadas|fuentes|fontes|fonti
    """,
    "pl, cs, sk, sl, hr, lt, lv": r"""
        literatura(?: cytowana)?|bibliografia|piśmiennictwo|źródła
        (?:použitá )?literat[uú]ra|(?:seznam|zoznam) (?:použit(?:é|ej) )?literat[uú]ry|(?:použité )?zdroje|bibliografie
        popis literature|izvori|viri(?: in literatura)?|literatura in viri
        (?:naudota )?literatūra|literatūros sąrašas|šaltiniai|(?:izmantotā )?literatūra|literatūras saraksts|atsauces
    """,
    "sv, da, no, is, fi, et": r"""
        referen(?:ser|slista|cer|celiste|seliste)|referanser|referanseliste
        litt?eratur(?:förteckning|lista|liste)?|käll(?:förteckning|or)|kilde(?:r|liste)|heimildir|heimildaskrá
        lähteet|lähdeluettelo|kirjallisuus|viitteet|(?:kasutatud )?kirjandus|viited
    """,
    "hu, tr, id, vi": r"""
        (?:felhasznált )?irodalom(?:jegyzék)?|hivatkozások
        kaynak(?:lar|ça)|referanslar
        daftar (?:pustaka|referensi)|referensi
        tài liệu tham khảo
    """,
    "el, he, ar, fa, ur, hy, ka": r"""
        βιβλιογραφ[ιί]α|(?:βιβλιογραφικ[εέ]ς )?αναφορ[εέ]ς
        (?:רשימת )?מקורות|ביבליוגרפיה|רשימה ביבליוגרפית
        (?:قائمة )?(?:المراجع|المصادر)(?: و(?:المراجع|المصادر))?
        (?:فهرست )?(?:منابع|مراجع)(?: و م[آا]خذ)?|حوالہ جات|کتابیات
        գրականություն|(?:გამოყენებული )?ლიტერატურა|ბიბლიოგრაფია
    """,
    "hi, mr, bn, ta, te, kn, th": r"""
        स(?:ं|न्)दर्भ(?: (?:ग्रंथ )?सूची)?
        তথ্যসূত্র|গ্রন্থপঞ্জি
        மேற்கோள்கள்|మూలాలు|ఉల్లేఖనలు|ಉಲ್ಲೇಖಗಳು
        เอกสารอ้างอิง|บรรณานุกรม|รายการอ้างอิง
    """,
    "zh, ja, ko": r"""
        (?:主要)?参考(?:文献|资料)|參考(?:文獻|資料)|引用文献|引用文獻|文献
        참고 ?문헌|인용 ?문헌
    """,
}
_APART = (
    r"(?:\s*[\u2013\u2014:(-]\s*(?:supplement\w*|(?:online )?appendix)(?: \w+)?\)?"
    r"|\s+(?:for|of|in|from)\s+(?:the\s+)?(?:supplement\w*|(?:online )?appendix)(?: \w+)?)?"
)
_NAMES = "|".join(line.strip() for names in _CALLED.values() for line in names.splitlines() if line.strip())
HEADING = re.compile(
    r"^\s{0,3}(?:#{1,6}\s*)?(?:\*\*|__)?[\s\u3010]*(?:(?:\d{1,3}|[IVX]{1,5})[.)]?\s+)?"
    rf"(?:{_NAMES.replace('APART', _APART)})\s*[:\uff1a\u3011]?\s*(?:\*\*|__)?\s*:?\s*$",
    re.I,
)
# [3] a source, 3. a source, or (3) a source; the number may touch its source; and [Smi20] a source
ENTRY = re.compile(r"^\s{0,3}(?:\[(\d{1,3})\]|\(?(\d{1,3})[.)])(?:\s+|(?=[^\W\d_]))(\S.*)$")
# a point of a list may stand before it
LABELLED = re.compile(
    r"^\s{0,3}(?:[\u2022\u25e6\u25aa\u2023\u25cf\u25a0*\u2013\u2014-]\s+)?\[((?=[^\]]*[^\W\d_])[^\]\n]{2,80})\]\s"
    r"+(\S.*)$"
)
# 3 A source, as BMJ and The Lancet print it
BARE = re.compile(r"^\s{0,3}(\d{1,3})\s+((?:[^\W\d_]|[\"'\u2018\u201c]).*)$")


def bare(line: str, following: int) -> re.Match | None:
    """An entry of a list whose numbers stand bare, "3 Roe A ...": only the list's next number begins one."""
    entry = BARE.match(line)
    return entry if entry and int(entry[1]) == following else None


def has_names(line: str) -> bool:
    """Whether a line begins with the names of people, "van der Berg H, Roe A", or with what stands for them."""
    said = " ".join(dropwhile(lambda word: word in PARTICLES, line.split()))
    return bool(NAMED.match(said) or NAME_AND_YEAR.match(said) or SAME.match(said))
