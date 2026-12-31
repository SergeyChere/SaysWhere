# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""How citations are written."""

from __future__ import annotations

import re

from ..text import MONTH, STARTERS

YEAR = re.compile(r"(?<![\w.:/-])((?:1[6-9]|20)\d\d)([a-z](?![a-z]))?(?![\d/])")
# the capitals names begin with
UP = "A-ZÀ-ÖØ-ÞĀ-ſА-ЯЁЄІЇҐ"
ET_AL = (
    r"(?:et\.?\s+al\b\.?|(?:and|&)\s+(?:colleagues|others|co-?workers|co-?authors)|и\s+(?:др|соавт)\b\.?|та\s+(?:ін"
    r"|співавт)\b\.?)"
)
AND = {"and", "&", "и", "та", "et", "und", "y", "with"}
PARTICLES = {
    "van",
    "von",
    "de",
    "der",
    "den",
    "del",
    "della",
    "di",
    "da",
    "dos",
    "das",
    "du",
    "la",
    "le",
    "ten",
    "ter",
    "el",
    "al",
    "bin",
    "ibn",
    "af",
    "av",
    "zu",
    "zur",
    "zum",
    "'t",
    "\u2019t",
    "vande",
    "vander",
    "фон",
    "ван",
    "де",
}
# small words inside the name of an organisation
SMALL = {"of", "for", "the", "on", "in", "für", "des"} | PARTICLES
NOT_NAMES = STARTERS | set(
    """
see cf eg ie also reviewed figure figures fig figs table tables tab section sections sec chapter appendix equation eq
step phase stage grade type version part volume january february march april june july august september october november
december jan feb mar apr jun jul aug sep sept oct nov dec spring summer autumn winter monday sunday friday early late
since until recently however moreover furthermore similarly conversely finally first second third thus hence therefore
here following according from earlier later year years between covid total whereas although compared unlike like
contrary studies study data results results. notably importantly specifically indeed overall additionally interestingly
consistent в на по из с у к о об см рис табл глава рисунок таблица так однако согласно для при а но января февраля марта
апреля мая июня июля августа сентября октября ноября декабря
""".split()
)
MONTHS = frozenset(
    "january february march april may june july august september october november december jan feb mar apr jun "
    "jul aug sep sept oct nov dec".split()
)
NUMBER = r"(?<![\d.])\d{1,3}(?![\d]|\.\d)"
DASH = r"\s*(?:[\u2013\u2014\u2212-]|--)\s*"
# the place in the source that the author names: p. 45, pp. 45-47, with the Russian letters as well, : 45, Fig. 2, ch. 3
PART_OF = r"(?:[A-Z]?\.?\d+(?:\w|\.\d)*(?:\(\w\))?|\(\d+\)|[A-Z]\b(?!\.)|[IVX]+\b)"  # 2, 2.1, 3b, 3(b), (4), A, A.2, IV
PLACE = (
    r"(?:(?:pp?|pgs?|pages?|S|c|с|стр)\.?\s*|:\s*)(?P<page>[A-Za-z]?\d+(?:" + DASH + r"[A-Za-z]?\d+)?)(?!\w)"
    r"|(?:figs|figures|tables|secs|sections|chapters|\u00a7\u00a7|eqs|equations|theorems|thms|lemmas|props"
    r"|propositions|definitions|remarks|examples)\.?\s*"
    + PART_OF
    + r"(?:(?:\s*,\s*(?:and\s+)?|\s+(?:and|&)\s+|"
    + DASH
    + ")"
    + PART_OF
    + ")+"
    r"|(?:figs?|figures?|tables?|tab|secs?|sections?|ch|chap|chapters?|\u00a7+|eqs?|equations?|app|appendix"
    r"|theorems?|thms?|lemmas?|props?|propositions?|cor|corollary|defs?|definitions?|remarks?|examples?"
    r"|algorithms?|"
    r"рис|табл|гл|теорема|лемма|т|vol)\.?\s*" + PART_OF
)
# words that stand beside the numbers of sources: "[1, see also 2]", "[3 and references therein]"
ASIDE = (
    r"(?:(?:and|with)\s+)?(?:the\s+)?(?:other\s+)?(?:refs?\.?|references?)\s+(?:(?:cited|given)\s+)?(?:therein"
    r"|within)|therein\b|(?:but\s+|and\s+)?(?:see|cf)\b\.?(?:\s+also\b)?|also\b|e\.\s?g\.|"
    r"for\s+(?:an?\s+|more\s+)?(?:example|instance|reviews?|overviews?|surveys?|details?|proofs?)\b|in\s+press\b"
    r"|among\s+others\b|"
    r"см\.(?:\s+также)?|также\b|и\s+(?:ссылки|литература)\s+(?:в\s+н(?:ей|их|ём)|там)\b"
)
IN_NUMBERS = re.compile(
    r"(?P<place>\(?\s*(?:"
    + PLACE
    + r")\s*\)?)|(?P<range>"
    + NUMBER
    + r"(?:"
    + DASH
    + r"|\s+(?:to|through)\s+)"
    + NUMBER
    + r")|(?P<number>"
    + NUMBER
    + r")"
    r"|(?P<between>[\s,;\u2013\u2014]+|" + ASIDE + r"|and\b|&|и\b)|(?P<other>.)",
    re.I | re.S,
)
LEADS = re.compile(
    r"^\s*(?:(?:see|also|e\.?\s?g\.?|i\.?\s?e\.?|cf\.?|refs?\.?|references?|in|as in|for (?:example|instance"
    r"|review|a review),?|reviewed in|"
    r"compare|but|adapted from|data from|from|см\.?|также|напр\.?|например|ср\.?|цит\. по|див\.?|по)[\s,:]+)+",
    re.I,
)
SQUARE = re.compile(r"\[((?:[^\[\]\n]|\[[^\[\]\n]*\]){1,600})\]")
GROUP = re.compile(SQUARE.pattern + r"|\(((?:[^()\n]|\([^()\n]*\)){1,600})\)")
# what stands before "[2, 9]" where it cites nothing
INTERVAL = re.compile(
    r"(?:\d\s?%\s(?:CI|CrI|HDI|(?:confidence|credible) intervals?)|\bIQR|[=\u2208\u2248])\s*[:=,]?\s*$"
)
# a year with a place of the source and no name before it: "(2017, Section 5.2)"; a figure or a table is the paper's own
PART = re.compile(r"\s*,?\s*(?:pp?\.|pages?|sections?|sec\.|\u00a7+|chapters?|ch\.|theorem|lemma)\s*[A-Z]?\d", re.I)
# "World Health Organization (WHO)"
SHORT = re.compile(
    r"\s*(?:\([" + UP + r"][\w.&/-]*[" + UP + r"][\w.-]*\)|\[[" + UP + r"][\w.&/-]*[" + UP + r"][\w.-]*\])$"
)
# "(Freud, 1900/1955)", "Freud ([1900] 1955)"
FIRST_PRINT = re.compile(
    r"(?:1[4-9]|20)\d\d/(?=(?:1[6-9]|20)\d\d(?!\d))|\[(?:1[4-9]|20)\d\d\]\s*(?=(?:1[6-9]|20)\d\d(?!\d))"
)
# of a pair of brackets; "2020;395(1):497" and "2018; 2019a" are one
PIECES = re.compile(r"(?:[^;]|(?<=\d);(?=\s*\d+\s*[(:])|(?<=[\da-z]);(?=\s*(?:1[6-9]|20)\d\d[a-z]?\s*(?:[,;]|$)))+")
# "(2010-2014)", behind its first year
PERIOD = re.compile(
    r"(?:" + DASH + r"|\s+to\s+)(?:(?:1[6-9]|20)?\d\d(?!\d)|present|now|today|ongoing|н\. ?в|наст)", re.I
)
IBID = re.compile(r"\s*(?:see\s+|см\.\s+)?(?:ibid(?:em)?\b\.?|там же\b|там само\b)\.?", re.I)
PROSE = re.compile(
    r"\b(?:refs?\b\.?|references?|citations?|источник(?:и|а|е)?)\s+(?:nos?\.?\s*|\u2116\s*)?("
    + NUMBER
    + "(?:(?:"
    + DASH
    + r"|\s*,\s*(?:and\s+)?|\s+(?:and|&|to|и)\s+)"
    + NUMBER
    + ")*)",
    re.I,
)
LABEL = re.compile(r"[" + UP + r"][A-Za-z+]{1,12}\d{2,4}[a-z]?")
# "https://doi.org/XXXXXXX.XXXXXXX", as a form of ACM has it
NO_SOURCE = re.compile(
    r"\borcid\.org/|\bror\.org/|\bcreativecommons\.org/|\bdoi\.org/(?:10\.)?(?:X{3,}|n{4,})|^mailto:", re.I
)
OWN = re.compile(
    r"\u00a9|\bpublished in\b|\bcopyright\b|\bISBN\b|\bISSN\b|\breference format\b|\bpermission to make\b|\b(?:to"
    r"|please|how to) cite\b",
    re.I,
)
URL = re.compile(r"https?://[^\s<>\"\u201c\u201d\u00ab\u00bb]+", re.I)
# arXiv:, bioRxiv: and what is called like them
NUMBERED = re.compile(
    r"\b(?:doi:?\s*)?10\.\d{4,9}/[^\s\"<>\u201d\u00bb;]+|\bPMID:?\s*\d{4,9}|\bPMC\s?\d{4,9}"
    r"|\b[a-z]{0,8}xiv:\s*(?=[\w./-]*\d)[\w.-]+(?:/\d+)?",
    re.I,
)
QUOTED = re.compile(r"[\u201c\"\u00ab]([^\u201c\u201d\"\u00ab\u00bb\n]{15,250})[\u201d\"\u00bb]")
A_WORK = re.compile(
    r"\b(?:paper|article|study|review|report|preprint|book|chapter|thesis|dissertation|titled|entitled|стать\w+"
    r"|работ\w+|книг\w+)\W+(?:\w+\W+){0,2}$",
    re.I,
)
# a volume and pages, however a journal is cited: 2020;395:497, 395(2):497, vol. 5, pp. 1-9, 5, 1 (2018)
NO_YEAR = r"\b(?!(?:1[6-9]|20)\d\d\b)"
VOLUME = re.compile(
    r"(?:1[6-9]|20)\d\d\s*;\s*\d|\d\s*\(\s*\w+\s*\)\s*:\s*\w?\d|"
    + NO_YEAR
    + r"\d{1,4}\s*:\s*[eE]?\d+|\bvol\.?\s*\d|\bpp?\.\s*\d+"
    + DASH
    + r"\d|"
    + NO_YEAR
    + r"\d{1,4}\s*,\s*"
    + NO_YEAR
    + r"[eE]?\d+(?:"
    + DASH
    + r"\d+)?\s*[(,.]"
)
INITIALS = re.compile(
    r"\b["
    + UP
    + r"][\w'\u2019-]+,?\s+(?:["
    + UP
    + r"]\.\s?){1,3}|\b(?:["
    + UP
    + r"]\.\s?){1,3}["
    + UP
    + r"][\w'\u2019-]+|\b["
    + UP
    + r"][\w'\u2019-]+\s+[A-Z]{1,3}\b"
)
NOTES = re.compile(
    r"^\s*(?:(?:\d{1,2}|[IVX]+)[.)]?\s+)?(?:end\s?notes?|foot\s?notes?|notes|примечания|сноски|примітки)\s*:?\s*$", re.I
)
UNDATED = re.compile(
    r"\b(?:in press|in prep(?:aration)?\b|in revi(?:ew|sion)\b(?!\s+[a-z])|forthcoming|n\.\s?d\.(?:-[a-h]\b)?"
    r"|submitted|accepted|в печати|б\. г\.)",
    re.I,
)
ROUND = re.compile(r"\((" + NUMBER + "(?:(?:" + DASH + r"|\s*[,;]\s*)" + NUMBER + r")*)\)")
# numbers raised above the line that came out of a file glued to the text: "state.3 Next", "state3,5."
GLUED = re.compile(
    r"(?<=[A-Za-z)\]\"\u201d%])(?<!\bFig)(?<!\bNo)(?<!\bEq)(?<!\bTab)(?<!\bp)(?<!\bvol)[.,;:](\d{1,3}(?:[,\u2013-"
    r"]\d{1,3})*)(?=\s|$)|(?<=[a-z]{4})(\d{1,3}(?:[,\u2013-]\d{1,3})*)(?![\w-])"
)
# an entry that no number begins: "Smith, J. (2020)."
DATED = re.compile(r"[^\W\d_][^()\n]{3,250}\((?:19|20)\d\d[a-z]?\)[.,:]")
# how an entry begins that is signed: "Smith, J.", "J. Smith", "Smith JA,", "Smith, John, and Ann Lee. 2009."; and where
# one says that it stands
SIGNED = re.compile(
    r"\s*(?:\[?\d{1,3}[\].)]?|[-\u2022])?\s*(?:NAME,?\s+(?:[UP]\.[\s-]?){1,3}|(?:[UP]\.[\s-]?){1,3}NAME"
    r"|NAME\s+[A-Z]{1,3}(?=\s*(?:[,.;:&]|and\b|et\b))|(?P<full>NAME, NAME[^\d()\n]{0,300}\. (?:19"
    r"|20)\d\d[a-z]?\. ))".replace("NAME", r"[UP][\w'\u2019-]+").replace("UP", UP)
)
PLACED = re.compile(
    VOLUME.pattern
    + r"|\d\s?\(\d{1,3}(?:"
    + DASH
    + r"\d{1,3})?\)\s*[,:;.]|\u2116\s?\d|\b[ТС]\.\s?\d|\b(?:\d(?:st|nd|rd|th)|rev(?:ised)?) ed(?:ition\b|\.)"
    # 36(5), what books give, and in Russian
    r"|\b(?:press|university|publish(?:ers?|ing)|verlag|изд)\b",
    re.I,
)
WHEN = r"(?:" + MONTH + r"|Forthcoming|In press|Accepted|Submitted)\.?,? (?:19|20)"  # "(Feb. 2020)" names nobody
MIN_WORDS = 3
SPEAKS = frozenset(
    """we our us was were is are has have had been this these they it which that can may not but such both each
мы наш был была было были это эти что как не но они который которые ми був була було що вони які""".split()
)
# by its year, or by where it is to be had
ENDED = re.compile(
    r"\b(?:19|20)\d\d[a-z]?\W*(?:(?:URL|Online|Available(?: at| from| online)?|Retrieved from|Accessed)\W*)?$"
)
# words that begin small where an entry names people
AMONG_NAMES = PARTICLES | AND | {"et", "al", "others", "ed", "eds"}
UMLAUTS = str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss", "ø": "oe", "å": "aa", "æ": "ae"})
BESIDE = re.compile(
    r"\b(["
    + UP
    + r"][\w'\u2019-]+),?\s+(?:["
    + UP
    + r"]\.|[A-Z]{1,3}\b)|\b["
    + UP
    + r"]\.[ -]?(["
    + UP
    + r"][\w'\u2019-]+)"
)
