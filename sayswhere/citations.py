# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""What a manuscript cites, and where: its phrases, the citations in them, and the source that each citation means.

    parsed = parse(reading)       # a documents.Reading

    parsed["phrases"]   {"at": [start, end], "cites": [numbers of citations]}: every sentence, whether it cites or not; a row
                        of a table is one, and "head" is what the table's head says
    parsed["cites"]     {"at", "written": "[7-9]", "found": [numbers of sources], "page": "15", "how": "number", "phrase"},
                        and "unsure" where the text says something of the source that its entry does not have
    parsed["sources"]   {"text", "label", "listed", "ids"}: the entries of the list of references, then what is described
                        in the text itself, in a footnote, or in the field of a reference manager ("managed")
    parsed["list"]      whether the manuscript's list of references was found

What the file itself says comes first: a link of a PDF leads to its entry, and Zotero, Mendeley and EndNote write their
sources into a DOCX. Then the text is read: numbers in square brackets, in round ones, raised, or after "ref."; labels such
as [Smi20]; authors and years; a source described where it is cited, by its address, its number or its title and journal;
footnotes, and "ibid.".

Nothing is guessed. Where two entries fit, "found" holds both and the person chooses; what looks like a citation and fits
nothing has an empty "found". Both are counted as not resolved, and shown. Nothing is passed over in silence either: for an
entry that no citation was tied to, the text is read once more for its author's name with its year near by, and what is found
is a question to the person ("unsure"). "named" of an entry without any citation says where its author's name stands."""

from __future__ import annotations

import re
from itertools import takewhile

from .documents import AUTHOR, BARE, CELLS, DRAWN, ENTRY, HEADING, LABELLED, LEGEND, SAME, Reading, bare
from .entries import is_paper, people_in, title_at
from .sentences import CITED, MONTH, STARTERS, plainly, sentence_spans
from .works import identifiers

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


# ---- names ---------------------------------------------------------------------------------------------------------


def forms(word: str) -> set[str]:
    """A name as it may be written elsewhere: Muller and Mueller, for the letter with two dots."""
    word = word.lower().strip(".'\u2019,")
    return {
        plainly(word).replace("ß", "ss").replace("ø", "o").replace("\u2019", "'"),
        plainly(word.translate(UMLAUTS)).replace("\u2019", "'"),
    }


def same_name(cited: str, listed: str) -> bool:
    if forms(cited) & forms(listed):
        return True
    a, b = cited.lower().strip(".,"), listed.lower().strip(".,")
    if not ("Ѐ" <= a[:1] <= "ԯ" and "Ѐ" <= b[:1] <= "ԯ") or min(len(a), len(b)) < 3:
        return False
    common = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
    # a name in another case
    return common >= max(5, min(len(a), len(b)) - 2) or (common == len(b) and len(a) - len(b) <= 2)


def is_name(word: str, known: frozenset | set = frozenset()) -> bool:
    """Whether a word may be a name. "He", "You" and "Will" are words of the language; `known` are those that the list
    of references has as names."""
    bare = word.strip(".'\u2019")
    return bool(re.match("[" + UP + "]", word)) and (
        bare.lower() not in NOT_NAMES or (len(word) > 2 and word.isupper()) or bare in known
    )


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


def names_that_are_words(entry: str) -> set[str]:
    """The names of an entry's authors that are words of the language as well: "He K, Zhang X", "T. Will". Its initials
    tell."""
    # where the authors end: a stop that no initial has
    end = re.search(r"(?<![" + UP + r"])\.\s|\(|[\"\u201c]", entry[:400])
    names = {a or b for a, b in BESIDE.findall(entry[: end.start() + 1 if end else 400])}
    return {name for name in names if name.lower() in NOT_NAMES | PARTICLES and name.lower() != "in"}


def names_before(
    text: str, stop: int, start: int = 0, known: frozenset | set = frozenset()
) -> list[tuple[str, int, int]]:
    """The names that end right before a place of the text, each with where it begins and ends: "Smith", "Smith and
    Lee", "J. Smith, K. Lee, et al.", "van der Berg", "World Health Organization [WHO]"; none if something else stands
    there."""
    start = max(start, stop - 200)
    before = re.sub(r"['\u2019]s?$", "", text[start:stop].rstrip(" ,(["))
    others = re.search(r"[\s,]*" + ET_AL + r"$", before)
    before = SHORT.sub("", before[: others.start()] if others else before)
    taken: list[re.Match] = []
    held: list[re.Match] = []  # small words and commas, kept only when a name stands before them
    for token in reversed(list(re.finditer(r"[^\s,;()\[\]]+|[,;()\[\]]", before))):
        word = token.group()
        if word == "," or word.lower() in AND:
            if not taken or (word == "," and held and held[-1].group() == ","):
                break
            held.append(token)
        elif word.lower() in SMALL and not (word in known and not taken):
            if not taken:
                break
            if word.lower() in PARTICLES and not held:
                taken.append(token)  # "van der" is a part of the name
            else:
                held.append(token)
        elif is_name(word, known) and (not word.endswith(".") or re.fullmatch(r"(?:[" + UP + r"]\w?\.-?)+", word)):
            taken += [*held, token]
            held = []
        else:
            break
    names: list[list[re.Match]] = [[]]
    for token in sorted(taken, key=lambda t: t.start()):
        if token.group() == "," or token.group().lower() in AND:
            names.append([])
        else:
            names[-1].append(token)
    names = [name for name in names if name]
    full = [
        name
        for name in names
        if any(re.search(r"[^\W\d_][^\W\d_a-z.]*[a-zß-\uffff]|[" + UP + "]{3}", w.group()) for w in name)
    ]
    return [
        (" ".join(w.group() for w in name), start + name[0].start(), start + name[-1].end())
        for name in full or names[:1]
    ]


def in_words(text: str) -> str:
    return " ".join(re.findall(r"\w+", plainly(text)))


def acronym(words: list[str]) -> str:
    return "".join(w[0] for w in words if w[:1].isupper()).lower()


class Source:
    """An entry of the list of references, as a citation by author and year looks for it."""

    def __init__(self, text: str):
        self.text = text
        self.words = [
            (m.group(), text[m.end() : m.end() + 1]) for m in re.finditer(r"[^\W_]['\u2019\w.-]*", text[:600])
        ]
        self.years = {(m[1], m[2] or "") for m in YEAR.finditer(text)}
        self.said = in_words(text[:300])
        first = re.search(r"\(((?:1[6-9]|20)\d\d)[a-z]?\)|[,.;]\s*((?:1[6-9]|20)\d\d)[a-z]?\s*(?:[;.,:)]|$)", text)
        self.year = (first[1] or first[2]) if first else ""

    def called(self) -> list[str]:
        """What a text may call this entry by: its first author's family name, or the whole name of an organisation, a
        site or a book without an author."""
        out: list[str] = []
        for m in re.finditer(r"[^\W\d_][\w'\u2019-]*", self.text[:120]):
            word, after = m.group(), self.text[m.end() : m.end() + 1]
            initial = len(word) == 1 or word.isupper() and len(word) < 3
            if initial and out:
                break
            if not initial and (word[0].isupper() or word.lower() in SMALL):
                out.append(word)
            elif not initial:
                break
            if after in tuple(",;:(") or after == "." and not initial:
                break
        # "Anna B. Smith, Carl Roe": the given name goes first
        until = re.match(r"[^,;:(\"\u201c]{3,60}?(?=[,;(]|\s+(?:and|&)\s)", self.text)
        last = (
            re.findall(r"[" + UP + r"][\w'\u2019-]{2,}", until.group())
            if until and re.search(r"\b[" + UP + r"]\.", until.group())
            else []
        )
        capitals = [word for word in out if word.isupper() and len(word) > 2]
        while len(out) > 1 and out[-1].lower() in SMALL:  # but "Das, S." and "Van, T." are names
            out.pop()
        return list(
            dict.fromkeys(
                name
                for name in (" ".join(out), *last[-1:], *capitals[:1])
                if len(name) > 1 and name.lower() not in ("the", "a", "an", "in")
            )
        )

    def begins_with(self, name: str) -> bool:
        """Whether this name stands first in the entry, or after the given names or their initials."""
        want = [
            w.strip(":;")
            for w in name.split()
            if len(w.strip(".")) > 1 and not re.fullmatch(r"(?:[" + UP + r"]\.?){1,3}", w)
        ] or name.split()
        if name.isupper() and 1 < len(name) < 9 and " " not in name:
            capitals = acronym([w for w, _ in self.words[:12]])
            if capitals.startswith(name.lower()) or f"({name})" in self.text[:300]:
                return True
        for tail in (want, want[-1:], want[:1]):
            for i in range(min(5, len(self.words) - len(tail) + 1)):
                if all(same_name(w, self.words[i + k][0]) for k, w in enumerate(tail)):
                    return True
                word, after = self.words[i]
                if after == "," or not (word[0].isupper() or word.lower() in PARTICLES):
                    break  # the first author's names are over
        return (
            len(want) > 2
            and bool(self.words)
            and self.words[0][0].isupper()
            and self.words[0][0].lower() == acronym(want)
        )

    def holds(self, name: str) -> bool:
        words = [w for w in name.split() if len(w.strip(".")) > 2] or name.split()
        return any(same_name(words[-1], w) or same_name(words[0], w) for w, _ in self.words)


def with_names(entry: str, before: str) -> str:
    """An entry with the names for which a long dash at its beginning stands: those of the entry before, or the first of
    them alone where other names follow it, or where they do not end at a year or a title in quotes. The dash may be a
    line that is drawn, and then the entry begins with the comma behind it, or with "and"."""
    if drawn := DRAWN.match(entry):
        return drawn_names(entry, before, drawn)
    dash = SAME.match(entry)
    end = re.search(YEAR.pattern + r"|(?<![" + UP + r"])\.\s|\(|[\"\u201c]", before[:400]) if dash else None
    if not dash or not end:
        return entry
    names, rest = before[: end.start()].rstrip(" ,;:"), entry[dash.end() :]
    if re.match(r"\s*(?:[,;]\s*(?!\(?\d)|and\b|&)", rest) or set(
        re.findall(r"(?<![\w'\u2019-])[a-z]\w*", names)
    ) - AND - SMALL - {"others", "al", "ed", "eds", "editor", "editors"}:
        names = next(iter(Source(before).called()), "")
    return (names.removesuffix(".") if rest[:1] == "." else names) + rest if names else entry


def drawn_names(entry: str, before: str, drawn: re.Match) -> str:
    """The same for a dash that is no letter: where nobody else is named behind it, it stands for all the authors of the
    entry before, and else each of them for one, "<line>, <line>, and Rachel Goldman"."""
    at = title_at(before)
    people = [one.said for one in people_in(before[: at[0]])[0]] if at else []
    if not people:
        return entry
    alone = f"{people[0]}, {entry[drawn.end() :].lstrip()}"
    behind = title_at(alone)
    if drawn.group()[0] == "," and behind and behind[0] <= len(people[0]) + 2:
        return f"{before[: at[0]].rstrip(' ,;:.')}, {entry[drawn.end() :].lstrip()}"
    said, rest = [], entry
    while len(said) < len(people) and (found := re.match(r"\s*(,(?:\s*and\b)?|and\b)\s*", rest)):
        said.append(people[len(said)] + ("," if found[1][0] == "," else "") + " and" * found[1].endswith("and"))
        rest = rest[found.end() :]
    return " ".join([*said, rest])


# ---- the manuscript ------------------------------------------------------------------------------------------------


class Parser:
    def __init__(self, reading: Reading):
        self.reading, self.text = reading, reading.text
        self.sources: list[dict] = []
        self.known: list[Source] = []  # the entries of the list, as many as `listed`
        # "12" or "smi20" -> the number of its source, in the list of this part of the text
        self.labels: dict[str, int] = {}
        self.parts: list[tuple[int, dict, range]] = []  # of each list: where it ends, its labels, its sources
        self.near: range = range(0)  # the sources of the list of this part of the text
        self.cites: list[dict] = []
        self.phrases: list[dict] = []
        self.theirs: list[tuple[int, int]] = []  # the lines of the list of references and of the notes: no phrases
        self.ends: dict[str, tuple[int, int]] = {}  # the notes at the end of the text: label -> where the note stands
        self.of_note: dict = {}  # a note -> what it cites
        self.listed = 0  # so many of the sources are the entries of the list
        self.last: list[int] = []  # the source cited last, for "ibid."
        self.found_list = False
        self.style = "square"
        # "He", "Will": the names of the list that are words of the language as well
        self.words_and_names: set[str] = set()
        # where the text begins, after its title, its authors and their addresses: at the first paragraph that speaks in
        # sentences
        self.begins = next(
            (
                start
                for start, line in self.lines()
                if line.rstrip()[-1:] in tuple(".:?!") and sum(word[0].islower() for word in line.split()) >= 15
            ),
            reading.end,
        )

    def parse(self) -> dict:
        self.lists()
        self.listed = len(self.sources)
        self.words_and_names = {name for one in self.known for name in names_that_are_words(one.text)}
        self.headings = [
            place
            for start, line in self.lines()
            if HEADING.match(line)
            for place in [
                next((self.reading.places[i] for i in self.reading.at[start : start + len(line)] if i >= 0), None)
            ]
            if place
        ]
        self.links = [
            (a, b, self.led_to(what))
            for a, b, what in self.reading.links
            if isinstance(what, tuple) and a < self.reading.end
        ]
        self.links = [link for link in self.links if link[2] is not None]
        self.labels = {label: n for _, labels, _ in reversed(self.parts) for label, n in labels.items()}
        self.style = self.how_numbered()
        for start, line in self.lines():
            if not any(a <= start < b for a, b in self.theirs):
                self.at_part(start)
                self.paragraph(start, line)
        self.second_look()
        return {"phrases": self.phrases, "cites": self.cites, "sources": self.sources, "list": self.found_list}

    def names_before(self, stop: int, start: int = 0) -> list[tuple[str, int, int]]:
        return names_before(self.text, stop, start, self.words_and_names)

    def second_look(self) -> None:
        """The entries of the list that no citation was tied to: their author's name with their year near by is a
        citation that the first reading did not see, or a question to the person. Of an entry that has not even that,
        where its author's name stands is told."""
        tied = {n for one in self.cites for n in one["found"]}
        for n, entry in enumerate(self.known):
            if n in tied:
                continue
            for name in entry.called():
                # "He" alone says nothing; "He et al.", "He and Li", "He, Li, and" and "He (" do
                word = name in self.words_and_names
                after = (
                    r"(?=\s+(?:" + ET_AL + r"|and\b|&)|,\s+[" + UP + r"][\w'\u2019-]+,|\s*\()" if word else r"(?!\w)"
                )
                said = re.compile(r"(?<!\w)" + re.escape(name).replace(r"\ ", r"\s+") + after)
                places = [
                    m
                    for m in said.finditer(self.text, 0, self.reading.end)
                    if not any(a <= m.start() < b for a, b in self.theirs)
                ]
                if places and "named" not in self.sources[n]:
                    self.sources[n]["named"] = places[0].start()
                dated = r"(?<!\d)(?:" + (entry.year or "|".join(y for y, _ in entry.years) or "(?!)") + r")[a-z]?(?!\d)"
                for m in places:
                    near = re.compile(
                        r"(?:\[[^\[\]\d]+\]|(?![)\];]|[.!?]\s+[" + UP + r"])[\s\S]){0,80}?" + dated
                    ).match(self.text, m.end())
                    if near:
                        end = near.end()
                        if self.text.count("(", m.start(), end) > self.text.count(")", m.start(), end):
                            # "Nagle (Riddle of the Month, March 2004, a puzzle)"
                            end = max(end, self.text.find(")", end, end + 60) + 1)
                        self.asked(n, m.start(), end)
        if self.style == "raised":
            self.raised_in_doubt(tied)

    def raised_in_doubt(self, tied: set[int]) -> None:
        """Where sources are cited by raised numbers, one that was read as a power may be a source's all the same:
        behind a name with a digit in it or of one capital letter, "H1N1", "p53", "vitamin D"; and, if no citation was
        tied to its entry, behind anything but a ten or a unit, there where the numbers, counted in the order of the
        text, have their gap."""
        alone: dict[int, list[tuple[int, int]]] = {}
        for m in re.finditer(
            r"([^\s()\[\]/=^]+|\((?:[^()\n]|\([^()\n]*\)){1,80}\))\^(\d{1,3})(?!\d)", self.text[: self.reading.end]
        ):
            self.at_part(m.start())
            n = self.labels.get(m[2])
            if n is None or "\\" in m[1] or any(a <= m.start() < b for a, b in self.theirs):
                continue
            named = (
                m[1][0] != "("
                and re.search(r"\d", m[1])
                and re.search(r"[^\W\d_]", m[1])
                or re.fullmatch(r"[A-Z]", m[1])
            )
            # R^2 and x1^2 are squares
            if named and not (m[2] in "23" and re.fullmatch(r"[^\W\d_]\d?|\d+[^\W\d_]", m[1])):
                self.asked(n, *m.span(), m.end(1))
            elif n not in tied and not re.search(r"(?:^|\D)10$|(?:^|\W|\d)(?:[cdkmn\u00b5μ]?m|s)$", m[1]):
                alone.setdefault(n, []).append((*m.span(), m.end(1)))
        first = {n: min(one["at"][0] for one in self.cites if n in one["found"]) for n in tied}
        for n, places in alone.items():
            after, before = (
                first.get(next((k for k in side if k in first), -1))
                for side in (range(n - 1, -1, -1), range(n + 1, self.listed))
            )
            fit = [place for place in places if (after or 0) <= place[0] < (before or self.reading.end)]
            if fit or len(places) == 1:
                self.asked(n, *(fit or places)[0])

    def asked(self, n: int, a: int, b: int, mark: int = 0) -> None:
        """A question whether a piece of the text cites an entry, unless a citation there has its source, or, of a
        raised number, where it stands (`mark`): the word before it may be a link to an address."""
        there = [one for one in self.cites if one["at"][0] < b and max(a, mark) < one["at"][1]]
        for one in there:
            if not one["found"]:
                one.update(found=[n], unsure=True)
        k = next((k for k, phrase in enumerate(self.phrases) if phrase["at"][0] <= a < phrase["at"][1]), None)
        if not there and k is not None:
            self.phrases[k]["cites"].append(len(self.cites))
            self.cites.append(
                {
                    "span": [a, b],
                    "written": " ".join(self.text[a:b].split()),
                    "how": "second look",
                    "phrase": k,
                    "page": "",
                    "found": [n],
                    "unsure": True,
                    "at": [a, b],
                }
            )

    def at_part(self, start: int) -> None:
        """The list that this place of the text goes by: a list stands after its text, so it is the next one; a number
        or a name that it does not have is looked for in the others."""
        if self.parts:
            part = next((p for p in self.parts if p[0] > start), self.parts[-1])
            self.near = part[2]
            self.labels = {
                **{label: n for _, labels, _ in reversed(self.parts) for label, n in labels.items()},
                **part[1],
            }

    def lines(self) -> list[tuple[int, str]]:
        out, at = [], 0
        for line in self.text[: self.reading.end].split("\n"):
            out.append((at, line))
            at += len(line) + 1
        return out

    # ---- the list of references --------------------------------------------------------------------------------

    def source(self, text: str, **more) -> int:
        """A source that no list holds, by its number; one described before in the same words is the same source."""
        text = " ".join(text.split())
        for n, one in enumerate(self.sources[self.listed :], self.listed):
            if one["text"] == text:
                one.update(more)
                return n
        self.sources.append({"text": text, "label": "", "listed": False, "ids": identifiers(text), **more})
        return len(self.sources) - 1

    def lists(self) -> None:
        """The entries of the list of references: what follows its heading, what a reference manager marked as its list,
        or, without either, a run of numbered entries at the end of the text. A manuscript that was put together with
        its supplement, or a thesis, has several lists. Notes at the end are found as well."""
        lines = self.lines()
        firsts = self.first_lines_of_lists(lines)
        for first in firsts:
            self.one_list(lines, first, len(firsts) == 1)
        if firsts and not self.parts:
            self.one_list(lines, firsts[-1], True)
        first = firsts[0] if firsts else None

        def near(i):
            return takewhile(lambda one: not HEADING.match(one[1]), lines[i + 1 : i + 4])

        notes = next(
            (i for i, (_, line) in enumerate(lines) if NOTES.match(line) and any(ENTRY.match(l) for _, l in near(i))),
            None,
        )
        if notes is not None:
            stop = next(
                (
                    i
                    for i in range(notes + 1, len(lines))
                    if HEADING.match(lines[i][1]) or (first is not None and i >= first)
                ),
                len(lines),
            )
            label = ""
            for start, line in lines[notes + 1 : stop]:
                entry = ENTRY.match(line)
                if entry:
                    label = entry[1] or entry[2]
                    self.ends[label] = (start + entry.start(3), start + len(line))
            self.theirs.append((lines[notes][0], lines[stop][0] if stop < len(lines) else self.reading.end + 1))

    def one_list(self, lines: list[tuple[int, str]], first: int, only: bool) -> None:
        """The entries from a line on, up to the next heading, a figure or the text again. One of several lists has to
        look like one, or its heading was a line of the contents, or the name of a section."""
        sources: list[dict] = []
        labels: dict[str, int] = {}
        current: dict | None = None  # the entry that the next line may go on with
        following, numbered, empty, last = 1, 0, True, first
        for i in range(first, len(lines)):
            start, line = lines[i]
            entry, label, unmarked = ENTRY.match(line), LABELLED.match(line), bare(line, following)
            if not line.strip():
                current, empty = None, True
                continue
            if entry or unmarked or label:
                name, body = (entry[1] or entry[2], entry[3]) if entry else (unmarked or label).groups()
                following = following + 1 if unmarked else 0 if following == 1 else following
                numbered += 1
            elif (
                HEADING.match(line)
                or sources
                and LEGEND.match(line)
                or empty
                and len(sources) >= 3
                and (numbered >= 3 or not (AUTHOR.match(line) or DATED.match(line) or YEAR.search(line[:120])))
            ):
                break  # figures, tables and appendices after the list are the text again
            elif DATED.match(line) or (
                not numbered
                and not (current and line[:1].isspace())
                and any(says.search(line) for says in (YEAR, URL, NUMBERED, UNDATED))
            ):
                name, body = "", re.sub(r"^\s*[-*\u2022]\s+", "", line)
            else:
                if current:
                    current["text"] += " " + line.strip()
                    current["at"][1], last = start + len(line), i
                continue
            empty, last = False, i
            current = {
                "text": body.strip(),
                "label": name,
                "at": [start + line.index(body), start + len(line)],
                "listed": True,
                "ids": {},
            }
            if name and name.lower() not in labels:  # what begins again with [1] is no part of the list
                labels[name.lower()] = len(self.sources) + len(sources)
            sources.append(current)
        for before, one in zip(sources, sources[1:]):
            one["text"] = with_names(one["text"], before["text"])
        good = sum(
            bool(one["label"] or AUTHOR.match(one["text"]))
            and any(says.search(one["text"]) for says in (YEAR, URL, NUMBERED, UNDATED))
            for one in sources
        )
        if not sources or not only and good < max(3, 0.6 * len(sources)):
            return
        self.parts.append((lines[last][0] + 1, labels, range(len(self.sources), len(self.sources) + len(sources))))
        self.sources += sources
        self.found_list = True
        end = lines[last][0] + len(lines[last][1])
        heading = lines[first - 1][0] if first and HEADING.match(lines[first - 1][1]) else lines[first][0]
        self.theirs.append((heading, end + 1))
        addresses = [link for link in self.reading.links if isinstance(link[2], str) and heading <= link[0] <= end]
        for one in sources:
            a, b = one["at"]
            hidden = [what for s, e, what in addresses if s < b and a < e]  # an address behind the words of an entry
            said, behind = identifiers(one["text"]), next(filter(None, map(identifiers, hidden)), {})
            # the text may have cut it
            one["ids"] = {
                **behind,
                **{kind: number for kind, number in said.items() if not behind.get(kind, "").startswith(number)},
            }
            if not one["ids"] and not URL.search(one["text"]) and hidden and "scholar.google" not in hidden[0]:
                one["address"] = hidden[0]
            self.known.append(Source(one["text"]))

    def first_lines_of_lists(self, lines: list[tuple[int, str]]) -> list[int]:
        if self.reading.listed:
            return [i for i, (start, line) in enumerate(lines) if start + len(line) > self.reading.listed[0]][:1]
        headings = [
            i + 1
            for i, (_, line) in enumerate(lines)
            if HEADING.match(line) and any(l.strip() for _, l in lines[i + 1 :])
        ]
        if headings:
            return headings
        best, run, last, other = None, [], 0, 0  # a list without a heading: [1], [2], [3], most of them with a year
        for i, (_, line) in enumerate(lines):
            entry = ENTRY.match(line) or BARE.match(line)
            number = int(next(g for g in entry.groups() if g and g.isdecimal())) if entry else 0
            if number == 1:
                run, last, other = [i], 1, 0
            elif run and 0 < number - last <= 1 + 2 * (len(run) >= 5):  # a number may be read badly
                run, last, other = [*run, i], number, 0
            elif line.strip() and run and not line[:1].isspace():
                other += 1
                run = run if len(run) >= 5 and other <= 2 else []
            if len(run) >= 3 and 2 * sum(bool(YEAR.search(lines[k][1]) or URL.search(lines[k][1])) for k in run) >= len(
                run
            ):
                best = run[0]
        return [] if best is None else [best]

    def led_to(self, what: tuple) -> int | None:
        """The entry to which a link of a PDF leads: the nearest one under the place, in its column. A line of the
        contents leads to the heading of the list, and to no entry."""
        page, x, y = what
        best = None
        for heading in self.headings:
            if (
                heading[0] == page
                and y is not None
                and 0 <= heading[4] - 0.22 * (heading[4] - heading[2]) - y < 1.6 * (heading[4] - heading[2])
            ):
                return None
        for n, one in enumerate(self.sources):
            place = (
                next((self.reading.places[i] for i in self.reading.at[one["at"][0] : one["at"][1]] if i >= 0), None)
                if one.get("at")
                else None
            )
            # its number stands to the left of it
            if place and place[0] == page and (x is None or abs(place[1] - x) < 0.2):
                high = place[4] - place[2]
                # its line's foot, without the tails of letters
                under = place[4] - 0.22 * high - (y if y is not None else 0.0)
                if under > 0.25 * high and (best is None or under < best[0]):
                    best = (under, n)
        return best[1] if best and best[0] < 0.08 else None

    def how_numbered(self) -> str:
        """How the text writes the numbers of its sources: in square brackets, in round ones, raised, or raised once and
        glued to the word since; the form with the most marks that name entries of the list. Raised ones that count
        through half of the list, each new one a step further, go before square ones that do not: those are arrays,
        "[[3, 3], [3, 2]]"."""

        def named(digits):
            return all(str(n) in self.labels for n in numbers_of(digits))

        body = "".join(line + "\n" for start, line in self.lines() if not any(a <= start < b for a, b in self.theirs))
        raised = {a for a, _ in self.reading.raised}
        marks = [
            m
            for m in re.finditer(
                r"\[(" + NUMBER + r"(?:(?:" + DASH + r"|\s*[,;]\s*)" + NUMBER + r")*)\]", self.text[: self.reading.end]
            )
            if not any(a <= m.start() < b for a, b in self.theirs)
        ]
        above, square = ([m[1] for m in marks if (m.start() in raised) is up and named(m[1])] for up in (True, False))
        if counted(above) >= max(3, 0.5 * len(self.labels)) and counted(square) < 3:
            square = []
        counts = {
            "square": len(square),
            "raised": len(above),
            "round": sum(
                named(m[1])
                for m in ROUND.finditer(body)
                if not m[1].isdecimal() or re.match(r"\s*(?:[.,;:]|$)", body[m.end() : m.end() + 9])
            ),
            "glued": 0 if self.reading.at or raised else sum(named(m[1] or m[2]) for m in GLUED.finditer(body)),
        }
        apart = re.findall(r"(?<![\w)\]])\[(\d[\d,;\s\u2013-]*)\]", body)  # and not glued to a word, as in a program
        # sources are counted from one
        self.squares = len(apart) if {1, 2} <= {n for one in apart for n in numbers_of(one)} else 0
        best = max(counts, key=counts.get)
        return best if counts[best] else "square"

    # ---- a paragraph ---------------------------------------------------------------------------------------------

    def paragraph(self, start: int, line: str) -> None:
        """The citations of a paragraph, and its sentences with the citations of each."""
        found = self.citations(start, start + len(line))
        masked = list(line)
        for one in found:
            a, b = one["span"][0] - start, one["span"][1] - start
            masked[a:b] = ("N" if one["how"] in ("named", "address", "title") and not one.get("closed") else CITED) * (
                b - a
            )
        first = len(self.phrases)
        row = self.reading.rows.get(start)
        for a, b in [(0, len(line))] if row and line.strip() else sentence_spans("".join(masked)):
            if len(re.findall(r"[^\W\d_]+", line[a:b])) >= MIN_WORDS or any(
                start + a <= one["span"][0] < start + b for one in found
            ):
                self.phrases.append({"at": [start + a, start + b], "cites": [], **({"head": row[1]} if row else {})})
        for one in found:
            n = next(
                (
                    n
                    for n in range(first, len(self.phrases))
                    if self.phrases[n]["at"][0] <= one["span"][0] < self.phrases[n]["at"][1]
                ),
                len(self.phrases) - 1,
            )
            if n < 0:
                continue
            phrase = self.phrases[n]
            for item in one["items"]:
                if len(item["found"]) == 1 and any(self.cites[c]["found"] == item["found"] for c in phrase["cites"]):
                    continue  # the same source, named twice in one phrase
                phrase["cites"].append(len(self.cites))
                self.cites.append(
                    {
                        "span": list(one["span"]),
                        "written": " ".join(self.text[slice(*one["span"])].split()),
                        "how": one["how"],
                        "phrase": n,
                        "page": "",
                        **item,
                        "at": list(item.get("at") or one["span"]),
                    }
                )

    def citations(self, start: int, end: int, note: bool = False) -> list[dict]:
        """The citations between two places of the text, in their order: {"span", "how", "items"}, an item for each
        source meant: {"found": numbers of sources, "at", "page"}."""
        out: list[dict] = []

        def free(a, b):
            return not any(a < o["span"][1] and o["span"][0] < b for o in out)

        def add(a: int, b: int, how: str, items: list[dict], **more) -> None:
            if items:
                out.append({"span": (a, b), "how": how, "items": items, **more})

        for a, b, what in self.reading.links:  # what a reference manager wrote
            if start <= a < end and isinstance(what, list) and free(a, b):
                add(
                    a,
                    b,
                    "field",
                    [{"found": [self.of_field(one)], "page": one.get("page", "")} for one in what],
                    closed=True,
                )
        if not note:
            for a, b, k in self.reading.marks:
                # in a PDF a raised number may be the list's as well as a footnote's; in a DOCX the file itself tells
                # them apart
                if (
                    start <= a < end
                    and free(a, b)
                    and not (self.reading.pages and self.style == "raised" and self.text[a + 1 : b - 1] in self.labels)
                ):
                    s, e, *_ = self.reading.notes[k]
                    add(
                        a,
                        b,
                        "note",
                        [{**item, "at": (a, b), "note": [s, e]} for item in self.note(k, s, e)],
                        closed=True,
                    )
        for m in GROUP.finditer(self.text, start, end):
            if free(*m.span()):
                before = len(out)
                for one, sure in self.inside(m):
                    count = len(out)
                    self.group(one, start, note, add)
                    for item in [item for more in out[count:] for item in more["items"] if not sure]:
                        item["unsure"] = True
                if len(out) == before:
                    self.group(m, start, note, add)
        if self.style == "glued":
            for m in GLUED.finditer(self.text, start, end):
                digits = m[1] or m[2]
                if free(*m.span()) and all(str(n) in self.labels for n in numbers_of(digits)):
                    at = m.span(1 if m[1] else 2)
                    add(*at, "number", self.numbers(digits, at[0]), closed=True)
        for m in PROSE.finditer(self.text, start, end):
            if free(*m.span()) and (self.labels or self.found_list):
                add(*m.span(), "number", self.numbers(m[1], m.start(1)), closed=True)
        for m in sorted(
            [*URL.finditer(self.text, start, end), *NUMBERED.finditer(self.text, start, end)], key=lambda m: m.start()
        ):
            address = trimmed(m.group())
            if free(m.start(), m.start() + len(address)) and not self.is_no_source(address, m.start()):
                add(m.start(), m.start() + len(address), "address", [{"found": [self.at_address(address)]}])
        for a, b, what in self.reading.links:  # an address behind the words
            if (
                start <= a < end
                and isinstance(what, str)
                and free(a, b)
                and self.text[a:b].strip()
                and not self.is_no_source(what, a)
            ):
                add(a, b, "address", [{"found": [self.at_address(what)]}])
        # "Smith and Lee 2018", "Smith's 2020 trial": only what the list has
        for m in YEAR.finditer(self.text, start, end):
            names = self.names_before(m.start(), start) if free(*m.span()) else []
            if (
                len(names) == 1
                and names[0][0] in self.words_and_names
                and not re.search(ET_AL, self.text[names[0][2] : m.start()])
            ):
                continue  # "Will 2018 be better", "In May 2016"
            if names and not re.search(r"[(\[]", self.text[names[-1][2] : m.start()]):
                item = self.by_name(names, m[1], m[2] or "")
                if item["found"] and free(item["from"], m.end()):
                    add(item["from"], m.end(), "named", [item])
        for m in QUOTED.finditer(self.text, start, end):
            if free(*m.span()):
                found = self.by_title(m, start)
                near = [o for o in out if o["span"][0] - m.end() < 60 and m.start() - o["span"][1] < 60]
                if found is not None and not any(item["found"] == [found] for o in near for item in o["items"]):
                    add(*m.span(), "title", [{"found": [found]}])
        for a, b, n in self.links:  # a link to an entry where the text was not seen to cite
            if start <= a < end and free(a, b):
                before, after = self.text.rfind("[", max(start, a - 40), a), self.text.find("]", b, min(end, b + 40))
                if before < 0 or after < 0 or "]" in self.text[before:a] or not free(before, after + 1):
                    before, after = a, b - 1
                add(before, after + 1, "link", [{"found": [n], "at": (a, b)}], closed=before != a)
        out.sort(key=lambda one: one["span"])
        for one, two in reversed(list(zip(out, out[1:]))):  # "[7]-[9]" is a range as well
            if one["how"] == two["how"] == "number" and re.fullmatch(DASH, self.text[one["span"][1] : two["span"][0]]):
                first, last = (
                    int(re.findall(r"\d+", self.text[slice(*it["span"])])[k]) for it, k in ((one, -1), (two, 0))
                )
                if 0 < last - first <= 60:
                    between = [
                        {
                            "found": [self.labels[str(n)]] if str(n) in self.labels else [],
                            "at": (one["span"][0], two["span"][1]),
                        }
                        for n in range(first + 1, last)
                    ]
                    one.update(items=[*one["items"], *between, *two["items"]], span=(one["span"][0], two["span"][1]))
                    out.remove(two)
        for one in out:  # in the order of the text, for "ibid."
            for item in one["items"]:
                if item["found"] == "ibid":
                    item["found"] = self.last or []
                if len(item["found"]) == 1:
                    self.last = item["found"]
        return out

    # ---- what stands in brackets -----------------------------------------------------------------------------------

    def inside(self, m: re.Match) -> list[tuple[re.Match, bool]]:
        """The square brackets inside a pair of brackets that may hold numbers of sources, "(see, e.g., [3])", "[e.g.
        [3], [4]]", and whether they surely do. The brackets of a call or of an array hold none, "f(x, pts[1])", "[[1,
        2], [3, 4]]"; nor does an index in a text whose numbers stand apart from the word before them, "(x[1])", though
        of "(a tiller[1])" the person is asked."""

        def glued(at):
            return at > 0 and re.match(r"[\w)\]]", self.text[at - 1])

        beside = re.sub(r"\[.*?\]", " ", m[1] or m[2])
        prose = bool(LEADS.match(beside) or re.search(ET_AL, beside))
        if not self.labels or not prose and (glued(m.start()) or m[1] and not re.search(r"[^\W\d_]{3}", beside)):
            return []
        found = [
            (one, self.style == "raised" or not self.squares or prose or not glued(one.start()))
            for one in SQUARE.finditer(self.text, *m.span(1 if m[1] else 2))
        ]
        return [
            (one, sure)
            for one, sure in found
            if sure or re.search(r"[^\W\d_]{4}$", self.text[max(0, one.start() - 9) : one.start()])
        ]

    def group(self, m: re.Match, start: int, note: bool, add) -> None:
        """A pair of brackets: numbers, labels, authors and years, a source described, or nothing of the kind."""
        square = m[1] is not None
        inner, at = (m[1], m.start(1)) if square else (m[2], m.start(2))
        raised = any(a == m.start() for a, _ in self.reading.raised)
        lead = LEADS.match(inner)
        said = inner[lead.end() :] if lead else inner
        said, shift = FIRST_PRINT.sub(lambda year: " " * len(year[0]), said), at + (lead.end() if lead else 0)
        if re.fullmatch(r"[\s?]*\?[\s?]*|(?:author|citation|ref(?:erence)?)\?", inner.strip(), re.I):
            add(*m.span(), "unknown", [{"found": []}], closed=True)  # LaTeX writes "[?]" for a source it does not know
            return
        if inner.strip().lower() in self.labels and not inner.strip().isdecimal():
            add(
                *m.span(),
                "label",
                [{"found": self.checked([self.labels[inner.strip().lower()]], *m.span())}],
                closed=True,
            )
            return
        items = self.numbers(said, shift)
        first = (
            re.match("(" + NUMBER + r")\s*[,;(]\D*[^\W\d_]{3}\D*$", said)
            if items is None and square and self.style == "square"
            else None
        )
        if first and first[1] in self.labels:
            items = [{"found": [self.labels[first[1]]], "unsure": True}]  # "[3, which nobody has read since]"
        if items is not None and (
            raised and self.is_label(*m.span(), start) or square and not raised and not self.meant(said, m.start())
        ):
            return
        if items is not None:
            label = inner.strip()
            if (
                raised
                and not note
                and any(a == m.start() for a, *_ in self.reading.marks)
                and not (self.style == "raised" and label in self.labels)
            ):
                return  # the mark of a footnote that cites nothing
            if (
                (raised or square)
                and not note
                and not (self.style == "raised" and self.labels)
                and (raised or not self.labels)
                and label in self.ends
            ):
                add(
                    *m.span(),
                    "note",
                    [
                        {**item, "at": m.span(), "note": list(self.ends[label])}
                        for item in self.note(label, *self.ends[label])
                    ],
                    closed=True,
                )
            # the mark of a note that is not there, or of an address
            elif raised and (self.style != "raised" or not self.labels):
                if not self.labels and (self.reading.notes or self.ends or self.found_list):
                    add(*m.span(), "number", items, closed=True)
            elif square and not self.labels and self.found_list and self.squares < 5:
                return  # an interval, in a text that cites by author and year
            elif (
                square
                or (lead and re.search("ref", lead.group(), re.I))
                or (
                    self.style == "round"
                    and any(item["found"] for item in items)
                    and m.start() not in self.counting(start)
                )
            ):
                add(*m.span(), "number", items, closed=True)
            return
        if square:
            parts = [(p.group().strip(), shift + p.start()) for p in re.finditer(r"[^,;]+", said)]
            lettered = any(not label.isdecimal() for label in self.labels)
            named = [
                (self.labels.get(p.lower()), p, a)
                for p, a in parts
                if lettered and (p.lower() in self.labels or LABEL.fullmatch(p))
            ]
            if named and named[0][1] == parts[0][0]:
                places = [re.search(PLACE, p, re.I) for p, _ in parts]
                page = next((f["page"] or "" for f in places if f), "")
                add(
                    *m.span(),
                    "label",
                    [
                        {
                            "found": self.checked([n] if n is not None else [], a, a + len(p)),
                            "at": (a, a + len(p)),
                            "page": page,
                        }
                        for n, p, a in named
                    ],
                    closed=True,
                )
                return
        if IBID.match(inner):
            place = re.search(PLACE, inner, re.I)
            add(*m.span(), "ibid", [{"found": "ibid", "page": (place["page"] or "") if place else ""}], closed=True)
            return
        if URL.fullmatch(said.strip()) or NUMBERED.fullmatch(said.strip()):
            return  # read as an address
        if YEAR.match(said.lstrip()) and not lead:  # "Smith et al. (2020, p. 15)"
            names, year = self.names_before(m.start(), start), YEAR.match(said.lstrip())
            if not names and PART.match(said.lstrip(), year.end()):  # "(2017, Section 5.2)", the name a sentence back
                fit = [
                    n
                    for n, one in enumerate(self.known)
                    if (one.year == year[1] if one.year else any(y == year[1] for y, _ in one.years))
                ]
                add(*m.span(), "named", [{"found": fit if len(fit) < 9 else [], "unsure": True}], closed=True)
            if names and not re.search(
                r"[^\s'\u2019s]", SHORT.sub("", re.sub(ET_AL, "", self.text[names[-1][2] : m.start()]).rstrip())
            ):
                first, *others = PIECES.finditer(said)
                items = self.years(names, first.group(), shift)
                if any(item["found"] for item in items) or (
                    re.fullmatch(r"[\s\w,.\u2013:-]*", first.group())
                    and not PERIOD.match(said.lstrip(), year.end())
                    and self.by_authors(self.text[names[0][1] : m.start()])
                ):
                    # "Smith (2018; see also Lee, 2020)"
                    items += [item for one in others for item in self.part(one.group(), shift + one.start())]
                    add(items[0].get("from", names[0][1]), m.end(), "named", items)
            return
        if (
            (mark := UNDATED.match(inner.lstrip()))
            and (names := self.names_before(m.start(), start))
            and not self.text[names[-1][2] : m.start()].strip()
        ):
            items = self.undated(names, mark[0], "", (names[0][1], m.end()))  # "Smith (in press)", "Inc. (n.d.-a)"
            if items[0]["found"]:
                add(names[0][1], m.end(), "named", items)
                return
        items = []
        for part in PIECES.finditer(said):
            items += self.part(part.group(), shift + part.start())
        add(*m.span(), "named", items, closed=True)

    def is_label(self, a: int, b: int, start: int) -> bool:
        """Whether a raised number is no source's: it stands before its text, as the number of an address does, or
        behind a name in the line of the authors, which may hold no more than the last one's family name. Where the text
        has begun, such a line is a cell of a table or a point of a list, "Deep Policy Gradient [9]", unless it names
        three people or more."""
        before, line = self.text[start:a], self.text[start:].split("\n", 1)[0]
        if not before.strip() or before[-1].isspace() and self.text[b : b + 1].isalpha():
            return True
        if (
            start in self.reading.rows
            or start > self.begins
            and sum(start <= s < start + len(line) for s, _ in self.reading.raised) < 3
        ):
            return False
        words = re.findall(r"[^\W\d_][\w'\u2019-]*", re.sub(r"\[[^\]]*\]", " ", line))
        return len(words) > (start > self.begins) and sum(
            w[0].islower() and w not in AND | PARTICLES for w in words
        ) < 0.1 * len(words)

    def meant(self, said: str, start: int) -> bool:
        """Whether a number in square brackets may be a source's, and not a piece of a program, of a formula or of a
        finding: "state[748]", "C[, 2]", "[0, 1]", "95% CI [2, 9]"."""
        most = max((int(label) for label in self.labels if label.isdecimal()), default=0)
        glued = start > 0 and (self.text[start - 1].isalnum() or self.text[start - 1] in "_)]")
        return (
            said.strip()[:1].isdecimal()
            and not INTERVAL.search(self.text[max(0, start - 40) : start])
            and (bool(most) or not (glued and self.found_list))
            and (not most or all(int(n) <= 3 * most + 50 for n in re.findall(r"\d+", said)[:1]))
        )

    def counting(self, start: int) -> set[int]:
        """Where the paragraph that begins at `start` counts things in round brackets: "(1) to ask and (2) to tell"
        cites nothing. Numbers inside a clause, from one on, each one more than the last."""
        line = self.text[start:].split("\n", 1)[0]
        inside = [m for m in re.finditer(r"\((\d{1,2})\)(?!\s*(?:[.,;:]|$))", line)]
        return (
            {start + m.start() for m in inside}
            if len(inside) > 1 and [int(m[1]) for m in inside] == list(range(1, len(inside) + 1))
            else set()
        )

    def by_authors(self, names: str) -> bool:
        """Whether names with a year that fit no entry are a citation all the same: in a text that cites by author and
        year, or where the names say so ("et al.", "and")."""
        return bool(re.search(ET_AL + r"|&|\band\b|\sи\s", names)) if self.labels else True

    def part(self, part: str, at: int) -> list[dict]:
        """One of the sources in a pair of brackets: "Smith and Lee, 2018, 2020a", "Smith, in press", "Inc., n.d.-a", or
        a source described in full. There may be more: "the store (Smith, n.d.) or the shop (Lee, 2018)"."""
        marks = sorted([*YEAR.finditer(part), *UNDATED.finditer(part)], key=lambda m: m.start())
        out, looks, stop, last = [], False, 0, []
        for i, year in enumerate(marks):
            if year.start() < stop:
                continue
            between = part[stop : year.start()]
            # "Smith, n.d., 2018"
            names = names_before(part, year.start(), stop, self.words_and_names) or (
                [] if between.strip(" ,") else last
            )
            if year.re is UNDATED:
                # "Smith, submitted, 2018" has its year
                if year[0][:2] == "n." or not YEAR.match(part[year.end() :].lstrip(" ,")):
                    out += self.undated(
                        names, year[0], between, (at + (names[0][1] if names else stop), at + year.end())
                    )
                    looks = looks or bool(out)
                stop, last = year.end(), names
                continue
            # "(May 2016)" is a date
            if not names or names[-1][0].lower() in MONTHS and not re.search(",", part[names[-1][2] : year.start()]):
                continue
            said = part[names[0][1] : year.start()]
            looks = looks or bool(re.search(r",|&|\band\b|\sи\s|" + ET_AL, said)) or bool(year[2])
            until = next(
                (
                    found[0][1]
                    for y in marks[i + 1 :]
                    if (found := names_before(part, y.start(), year.end(), self.words_and_names))
                ),
                len(part),
            )
            items = self.years(
                [(name, at + a, at + b) for name, a, b in names], part[year.start() : until], at + year.start()
            )
            items[0]["at"] = (items[0].get("from", at + names[0][1]), items[0]["at"][1])
            out += items
            stop = until
        years = [m for m in marks if m.re is YEAR]
        if any(item["found"] for item in out):
            return out
        # "The tables development team, 2019, 2020"; "Riddle of 2004, 2005"
        for said in {part[: year.start()]: 0 for year in years[:1] + years[-1:]}:
            if fits := [
                (fit, year)
                for year in years
                if year.start() >= len(said) and (fit := self.word_for_word(said, year[1], year[2] or ""))
            ]:
                return [
                    {"found": fit, "at": (at + (n and year.start()), at + year.end())}
                    for n, (fit, year) in enumerate(fits)
                ]
        if describes(part):
            return [{"found": [self.source(part)], "at": (at, at + len(part))}]
        return out if looks or self.names_without_commas() else []

    def undated(self, names: list[tuple], mark: str, said: str, at: tuple[int, int]) -> list[dict]:
        """A work without a year, "Smith, in press", "Inc., n.d.-a": the entries without one of these names, or that
        begin with these words, and of several the one with this mark. "n.d." with no name before it means "not
        determined"."""
        fit = [
            n for n, one in enumerate(self.known) if names and UNDATED.search(one.text) and one.begins_with(names[0][0])
        ] or self.word_for_word(said.rsplit("(", 1)[-1])
        fit = [n for n in fit if mark in self.known[n].text] or fit
        return (
            [{"found": fit, "at": at}]
            if fit or names or mark[:2] == "n." and re.search("[" + UP + r"].*,\s*$", said)
            else []
        )

    def word_for_word(self, said: str, year: str = "", letter: str = "") -> list[int]:
        """The entries that begin with these very words and have this year, or none: "The pandas development team,
        2020", "pysam, 2018b"."""
        said = in_words(said)
        fit = [
            n
            for n, one in enumerate(self.known)
            if len(said) > (3 if year else 2)
            and f"{one.said} ".startswith(f"{said} ")
            and (any(y == year for y, _ in one.years) if year else UNDATED.search(one.text))
        ]
        return [n for n in fit if (year, letter) in self.known[n].years] or fit

    def names_without_commas(self) -> bool:
        """Whether this text has cited "(Smith 2020)" before, a name and a year with nothing between: then another such
        pair that fits no entry is a citation as well, not "(Windows 2010)"."""
        return (
            sum(
                1
                for c in self.cites
                if c["how"] == "named" and c["found"] and re.search(r"\([^,;]*\w \d{4}[a-z]?\)$", c["written"])
            )
            >= 2
        )

    def years(self, names: list[tuple], said: str, at: int) -> list[dict]:
        """What follows the names: "2020", "2018, 2020a", "2018; 2020a", "2020a, b", "2020a-c", "2020, p. 15", "2020:
        15"."""
        first = next(YEAR.finditer(said))
        year, stop = first[1], first.end()
        out = [{**self.by_name(names, year, first[2] or ""), "at": (at + first.start(), at + first.end())}]
        last = first[2]
        while True:
            letter = (
                re.compile(
                    r"(?:\s*,\s*(?:and\s+|&\s*)?|\s+(?:and|&|и)\s+|(?P<to>\s?[\u2013-]\s?))(?P<one>[a-h])(?![\w.])"
                ).match(said, stop)
                if last
                else None
            )
            other = re.compile(r"[\s,;/]+(?:and\s+|&\s*|и\s+)?((?:1[6-9]|20)\d\d)([a-z](?![a-z]))?(?![\d/])").match(
                said, stop
            )
            if letter and letter["one"] > last:
                for one in map(chr, range(ord(last) + 1, ord(letter["one"]) + 1)) if letter["to"] else letter["one"]:
                    out.append({**self.by_name(names, year, one), "at": (at + letter.start("one"), at + letter.end())})
                last, stop = letter["one"], letter.end()
            elif other:
                year, last, stop = other[1], other[2], other.end()
                out.append({**self.by_name(names, year, last or ""), "at": (at + other.start(1), at + stop)})
            else:
                break
        place = re.search(PLACE + r"|^\s*,\s*(?P<plain>\d{1,4}(?:" + DASH + r"\d{1,4})?)(?!\w)", said[stop:], re.I)
        if place:
            out[-1]["page"] = place["page"] or place["plain"] or ""
        for item in out:  # a link in the file says which of two entries it is
            sure = self.checked([] if item.get("unsure") else item["found"], *item["at"])
            if len(sure) == 1:
                item["found"] = sure
                item.pop("unsure", None)
        return out

    def checked(self, found: list[int], a: int, b: int) -> list[int]:
        """What was found by the text, made exact by a link of the file that stands on it: where the text leaves a
        choice or found nothing, the link decides; where the text is plain, it stands."""
        to = {n for s, e, n in self.links if s < b and a < e}
        if len(found) != 1 and len(to) == 1:
            return list(to)
        return found

    def numbers(self, said: str, at: int) -> list[dict] | None:
        """The numbered sources of "12", "1, 3", "7-9", "12, p. 45", "3, Theorem 2.1" or "1, see also 2"; None for
        anything else."""
        out: list[dict] = []
        for m in IN_NUMBERS.finditer(said):
            if m["other"]:
                return None
            if m["place"]:
                if not out:
                    return None
                out[-1]["page"] = m["page"] or ""
            elif m["number"] or m["range"]:
                ends = [int(n) for n in re.findall(r"\d+", m.group())]
                span = (at + m.start(), at + m.end())
                if (len(ends) == 2 and not 0 < ends[1] - ends[0] <= 60) or (0 in ends and "0" not in self.labels):
                    return None  # an interval
                for n in range(ends[0], ends[-1] + 1):
                    listed = self.labels.get(str(n))
                    out.append(
                        {
                            "found": self.checked([listed] if listed is not None else [], *span)
                            if len(ends) == 1
                            else [listed]
                            if listed is not None
                            else [],
                            "at": span,
                        }
                    )
        return out or None

    # ---- which source --------------------------------------------------------------------------------------------

    def by_name(self, names: list[tuple], year: str, letter: str) -> dict:
        """The entries that names and a year may mean, all that fit, and where the names begin. The first name begins
        the entry and the others stand in it; a letter after the year must be the entry's own, or the person looks.
        Words that only led into the names go one by one."""
        for skip in range(len(names)):
            want = [name for name, _, _ in names[skip:]]
            fit = [
                n
                for n, one in enumerate(self.known)
                if any(y == year for y, _ in one.years)
                and one.begins_with(want[0])
                and all(one.holds(name) for name in want[1:4])
            ]
            if len(fit) > 1:
                fit = [n for n in fit if self.known[n].year in ("", year)] or fit
                # "Status of Cases in Oslo", and not "Oslo in 2020"
                fit = [n for n in fit if " " in want[0] and self.known[n].text.startswith(want[0])] or fit
            fit = [n for n in fit if n in self.near] or fit  # its own list goes before the others
            exact = [n for n in fit if (year, letter) in self.known[n].years]
            if fit:
                return {
                    "found": exact or fit,
                    "from": names[skip][1],
                    **({"unsure": True} if letter and not exact else {}),
                }
        return {"found": []}

    def by_title(self, m: re.Match, start: int) -> int | None:
        """A title in quotation marks: of an entry of the list, or of a source that the text calls a paper, a book and
        the like; anything else in quotation marks is the manuscript's own and is left alone."""
        title = " ".join(re.findall(r"\w+", plainly(m[1])))
        if len(title.split()) < 3:
            return None
        for n, one in enumerate(self.known):
            if f" {title} " in " " + " ".join(re.findall(r"\w+", plainly(one.text))) + " ":
                return n
        if (
            len(title.split()) >= 4
            and m[1][:1].isupper()
            and A_WORK.search(self.text[max(start, m.start() - 60) : m.start()])
        ):
            return self.source(m[1].rstrip(",."), titled=True)
        return None

    def is_no_source(self, address: str, at: int) -> bool:
        """Whether an address is that of a person, of a licence or of nothing yet, or that of the manuscript itself:
        journals print it on the first page, behind the title, on a line of its own, beside the copyright, or after how
        the paper is to be cited."""
        if NO_SOURCE.search(address):
            return True
        if not self.reading.pages or self.reading.page_of(at):
            return False
        begin, title = (
            self.text.rfind("\n", 0, at) + 1,
            set(re.findall(r"[^\W\d_]{4,}", self.text.lstrip().split("\n", 1)[0].lower())),
        )
        line = self.text[begin : (self.text.find("\n", at) + 1 or len(self.text) + 1) - 1]
        said = re.findall(r"[^\W\d_]{2,}", line.replace(address, " "))
        return (
            not self.text[:begin].strip()
            or bool(identifiers(address))
            and self.text[at - 1 : at] not in ("(", "[")
            and (len(said) < 8 or bool(OWN.search(line)) or len(title) > 2 and title <= {word.lower() for word in said})
        )

    def at_address(self, address: str) -> int:
        """The entry with an address or a number, that of a preprint in any of its versions; a source of its own where
        none has it."""
        ids, plain = identifiers(address), lambda text: re.sub(r"(xiv:)\s+", r"\1", text, flags=re.I).lower()
        said = (
            re.compile(re.escape(re.sub(r"(?<=\d)v\d+$", "", plain(address.rstrip("/")))) + r"(?!\d)")
            if NUMBERED.fullmatch(address)
            else None
        )
        for n, one in enumerate(self.sources):
            if (
                any(one["ids"].get(k) == v for k, v in ids.items())
                if ids
                else said.search(plain(one["text"]))
                if said
                else address.rstrip("/") in one["text"]
            ):
                return n
        return self.source(address)

    def of_field(self, one: dict) -> int:
        """A source of a reference manager: the entry of the list with its DOI or its title, or the source as it is."""
        title = " ".join(re.findall(r"\w+", plainly(one["title"])))
        for n, entry in enumerate(self.known):
            if one["doi"] and self.sources[n]["ids"].get("doi") == one["doi"]:
                return n
            if len(title) > 12 and title in " ".join(re.findall(r"\w+", plainly(entry.text))):
                return n
        return self.source(one["text"], managed=True)

    # ---- notes ---------------------------------------------------------------------------------------------------

    def note(self, k, start: int, end: int) -> list[dict]:
        """What a footnote or a note at the end cites; nothing for a remark. "Ibid." means the source of the note
        before."""
        if k in self.of_note:
            return self.of_note[k]
        text = self.text[start:end]
        ibid = IBID.match(text)
        if ibid:
            place = re.search(PLACE + r"|^\s*,\s*(?P<plain>\d{1,4})\b", text[ibid.end() :], re.I)
            found = [{"found": self.last, "page": (place["page"] or place["plain"] or "") if place else ""}]
        else:
            found = [item for one in self.citations(start, end, note=True) for item in one["items"]]
            if not any(item["found"] and item["found"][0] < self.listed for item in found):
                pieces = [p.strip() for p in re.split(r";\s+(?=[" + UP + r"])", text)]
                pieces = pieces if len(pieces) > 1 and all(YEAR.search(p) for p in pieces) else [text.strip()]
                described = [{"found": [self.source(p)]} for p in pieces if describes(p, whole=True)]
                found = described or [item for item in found if item["found"]] or self.shortened(text) or found
        self.of_note[k] = [{key: item[key] for key in ("found", "page", "unsure") if key in item} for item in found]
        if found and len(found[-1]["found"]) == 1:
            self.last = found[-1]["found"]
        return self.of_note[k]

    def shortened(self, text: str) -> list[dict]:
        """A note that names a source of an earlier note again: "Smith, op. cit., p. 5", "Smith, Aspirin, 15"."""
        first = re.match(
            r"\s*(?:see\s+|см\.\s+)?((?:["
            + UP
            + r"]\.\s?){0,3}(?:(?:van|von|de|der|den|di|la)\s+){0,3}["
            + UP
            + r"][\w'\u2019-]+)\s*[,.(]",
            text,
        )
        if not first or len(text) > 150 or YEAR.search(text):
            return []
        before = [
            n
            for n in dict.fromkeys(
                n for items in self.of_note.values() for item in items for n in item["found"] if len(item["found"]) == 1
            )
            if Source(self.sources[n]["text"]).begins_with(first[1])
        ]
        words = {plainly(w) for w in re.findall(r"[^\W\d_]{4,}", text[first.end() :])} - {"cit.", "supra", "note"}
        named = [
            n
            for n in before
            if words and words <= {plainly(w) for w in re.findall(r"[^\W\d_]{4,}", self.sources[n]["text"])}
        ]
        place = re.search(
            PLACE + r"|,\s*(?P<plain>\d{1,4}(?:" + DASH + r"\d{1,4})?)\s*\.?\s*$", text[first.end() - 1 :], re.I
        )
        return (
            [{"found": named or before, "page": (place["page"] or place["plain"] or "") if place else ""}]
            if before
            else []
        )


def describes(text: str, whole: bool = False) -> bool:
    """Whether a piece of text describes a source well enough to look it up: a year, with a volume and pages, or with an
    author's initials and the words of a title. `whole`: a note, which holds nothing else."""
    if not YEAR.search(text) or len(text) > 600:
        return False
    if VOLUME.search(text) and re.search(r"[^\W\d_]{2,}", text) and names_or_journal(text):
        return True
    rest = INITIALS.sub(" ", text)
    return (
        bool(INITIALS.search(text) or QUOTED.search(text))
        and len(re.findall(r"[^\W\d_]{3,}", rest)) >= (3 if whole else 4)
        and "." in text
    )


def is_reference(text: str) -> bool:
    """Whether an entry may be sent out to look it up. A paragraph of the manuscript that was taken for an entry never
    is: it is long, it speaks in sentences (we, was, which), it cites others in its midst, or has neither a year nor a
    place. A title may speak as well, "Absence of evidence is not evidence of absence", and name a conference in
    brackets: more is let pass of an entry that is signed as entries are and says where it stands, or that begins with
    the names of people and a title."""
    said, signed, (people, title) = re.findall(r"\w+", text.lower()), SIGNED.match(text), beginning(text)
    formed = (
        signed
        and (signed["full"] or PLACED.search(text) or NUMBERED.search(text) or DATED.match(text))
        or people > 1
        or people
        and bool(is_paper(text) or ENDED.search(text))
    )
    inside = re.search(
        r"\((?!"
        + WHEN
        + r")(?:see |e\.g\.,? )?["
        + UP
        + r"][^()]{2,60},? (?:19|20)\d\d[a-z]?(?:[;,][^()]*)?\)(?=.{40})",
        text,
    )
    most = max(4, 0.2 * len(said)) if formed else max(1, 0.05 * len(said))
    return (
        len(text) <= 1200
        and sum(word in SPEAKS for word in said) <= most
        and not (inside and not formed)
        and (
            any(sign.search(text) for sign in (YEAR, UNDATED, VOLUME, URL, NUMBERED))
            or people > 1
            and len(text) <= 600
            and not SPEAKS.intersection(re.findall(r"\w+", title.lower()))
        )
    )


def beginning(text: str) -> tuple[int, str]:
    """How many people an entry names at its beginning, each with a first name or initials and with nothing else said
    there, and the title that stands behind them."""
    at = title_at(text)
    # "Shiny (Chang et al. 2016) is a package"
    names = text[: at[0]] if at and text[: at[0]].count("(") == text[: at[0]].count(")") else ""
    people, more = people_in(names)
    alone = (
        all(one.initials or len(one.words) > 1 for one in people)
        and {word for word in re.findall(r"[^\W\d_]+", names) if word[0].islower()} <= AMONG_NAMES
    )
    title = text[slice(*at)] if at else ""
    # "Lee et al. (2020) have shown that" is none
    return (len(people) + more) * (alone and not title[:1].islower()), title


def names_or_journal(text: str) -> bool:
    return bool(
        re.search(
            r"["
            + UP
            + r"][\w'\u2019.-]*(?:\s+["
            + UP
            + r"&][\w.]*)*[\s,.;(]*(?:1[6-9]|20)\d\d|["
            + UP
            + r"]\w*\.?\s+\d",
            text,
        )
    )


def numbers_of(group: str) -> list[int]:
    """The numbers of "3, 5" or "7-9"."""
    out: list[int] = []
    for part in re.split(r"[,;]", group):
        ends = [int(n) for n in re.findall(r"\d+", part)]
        out += range(ends[0], ends[1] + 1) if len(ends) == 2 and 0 < ends[1] - ends[0] <= 60 else ends
    return out


def counted(marks: list[str]) -> int:
    """How far the numbers of these marks count from one on, in the order in which they come: 1, 2, 1, 3 to three."""
    last = 0
    for n in (n for mark in marks for n in numbers_of(mark)):
        last += n == last + 1
    return last


def trimmed(address: str) -> str:
    """An address without the punctuation of the sentence around it."""
    while True:
        before = address
        address = address.rstrip(".,;:!?'\"*_\\")
        for opening, closing in ("()", "[]"):
            if address.endswith(closing) and address.count(closing) > address.count(opening):
                address = address[:-1]
        if address == before:
            return address


def parse(reading: Reading) -> dict:
    return Parser(reading).parse()


def state_of(cite: dict) -> str:
    """ "found" for a citation with one source, "unsure" for one that may mean several, "unknown" for one that fits none."""
    return (
        "unknown" if not cite["found"] else "found" if len(cite["found"]) == 1 and not cite.get("unsure") else "unsure"
    )


def claim_of(text: str, parsed: dict, phrase: dict) -> str:
    """A phrase without its citations: the words that are looked for in the source. What the second look found is no
    more than a question, and may hold words of the phrase."""
    a, b = phrase["at"]
    out, at = [], a
    for start, end in sorted(
        {tuple(parsed["cites"][c]["span"]) for c in phrase["cites"] if parsed["cites"][c]["how"] != "second look"}
    ):
        out.append(text[at : max(at, start)])
        at = max(at, min(end, b))
    said = re.sub(r"\s+([.,;:!?])", r"\1", " ".join("".join([*out, text[at:b]]).split()))
    if "head" in phrase:  # of a row the cells that hold words or numbers, after what the head says of them
        return CELLS.join(
            filter(
                None, [phrase["head"], *(cell.strip() for cell in said.split(CELLS.strip()) if re.search(r"\w", cell))]
            )
        )
    return said
