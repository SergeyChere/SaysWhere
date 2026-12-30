# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""What a reference says otherwise than the record of the work that was found for it: its title, its authors, its year.

    told = compare(work, entry)       # what differs, and how many of the people named are its authors
    heavy(told)                       # whether that much differs that the person should look at it first

A reference that a language model has made up is seldom made up whole: most often it is the title of a real paper with
other authors, or a real paper with a word of its title changed. A person makes slips as well, a name misspelt, a year of the
preprint, so nothing here is called false. What differs is told word for word, and the person looks at the paper.

A name is told to be another only where that is sure: "J. Smith", "Smith, John" and "John A. Smith" are one, and so are
Dave and David, M\u00fcller and Mueller, Xiao-Ming and Xiaoming; a group, "OpenAI", is compared with nobody."""

from __future__ import annotations

import difflib
import re
import unicodedata

from .sentences import MONTH, plainly

WORD = re.compile(r"\w+(?:['\u2019\u02bc]\w+)*")
STOPS = ".?!;\u201c\u201d\"\u00ab\u00bb"  # what ends a title in a reference
LONGEST = 60  # words of a title that are compared
JOINING = frozenset("a an the and of for in on to with by from at via using through towards toward".split())  # another one of these is no other title
LIKE = 0.8  # how alike two spellings of one word are at least, or two names (difflib)
SAME, NEAR = 0.92, 0.6  # of the words of two titles, this share is common to them: the same title, and one like it
ET_AL = re.compile(r"(?:\band\s+|&\s*)?\b(?:et\.?\s+al(?:ii|ia)?\b\.?|others\b|u\.\s?a\.|\u0438\s+\u0434\u0440(?:\u0443\u0433\u0438\u0435)?\b\.?|\u0442\u0430\s+\u0456\u043d\b\.?)|\u2026|\.\.\.", re.I)
ASIDE = re.compile(r"\((?:[^()]*\b(?:1[5-9]|20)\d\d[^()]*|eds?\.?|editors?|hrsg\.?|\u0440\u0435\u0434\.?)\)|\b(?:1[5-9]|20)\d\d[a-z]?\b|\beds?\.|\beditors?\b|\bedited by\b|^\s*(?:\[[^\]]{1,20}\]|\(?\d{1,3}[.)])|[*\u2020\u2021\u00a7]", re.I)
JOINS = re.compile(r"\s*(?:;|&|\b(?:and|AND|And|und|et|y|e|\u0438|\u0442\u0430)\b(?!\.))\s*")  # between two people; "Y." is an initial
SUFFIX = frozenset("jr sr ii iii iv phd md dr prof".split())
PARTICLES = frozenset("d de da do dos das di del della der den van von zu zur la le el al bin ibn ben ter ten af av y e und".split())
GROUPS = frozenset("""team group groups collaboration collaborations consortium institute institution university college school department ministry
office agency commission committee council organization organisation association society federation foundation bank center centre laboratory
laboratories lab labs network project initiative inc ltd llc gmbh corp corporation company community contributors developers authors press
government administration bureau service services union nations world national international european research ai openai google deepmind
meta microsoft nvidia anthropic wikipedia github""".split())
NICKNAMES = {frozenset(pair.split("/")) for pair in """tom/thomas mike/michael jim/james bill/william will/william bob/robert rob/robert tony/anthony dick/richard
rick/richard ted/edward ted/theodore jack/john hank/henry harry/henry larry/lawrence larry/laurence liz/elizabeth beth/elizabeth betty/elizabeth peggy/margaret
meg/margaret maggie/margaret sasha/alexander sasha/aleksandr misha/mikhail volodya/vladimir kolya/nikolai dima/dmitry dima/dmitri zhenya/evgeny gene/eugene
chuck/charles charlie/charles jerry/gerald gerry/gerald bert/albert al/albert ron/ronald nate/nathan nate/nathaniel gus/august kate/catherine kathy/catherine
cathy/katherine tina/christina trish/patricia pat/patricia patty/patricia sandy/alexander sandy/sandra hans/johannes jan/johannes pepe/jose paco/francisco
nacho/ignacio aleksandr/alexander aleksandr/alexandre aleksei/alexey aleksey/alexey yury/yuri yuriy/yuri mikhail/michael piotr/peter pyotr/peter petr/peter
pavel/paul evgeny/eugene ilya/ilia vasily/basil""".split()}


# ---- the parts of a reference -------------------------------------------------------------------------------------------

YEAR = r"(?:1[5-9]|20)\d\d[a-z]?"
QUOTED = re.compile(r"[\u201c\"\u00ab\u201e]([^\u201c\u201d\"\u00ab\u00bb]{8,400})[\u201d\"\u00bb\u201c]|(?<!\w)[\u2018']([^\u2018\u2019']{20,300})[,.?!]?[\u2019'](?!\w)")
STOP = re.compile(r"(?<=[^\W\d_][^\W\d_])(?<!\b[Vv]s)(?<!\bNo)(?<!\bSt)(?<!\bDr)(?<!\bvol)(?<!\bJr)\.+\s+(?=\W*\w)|(?<=\bJr)\.\s+(?=[A-Z]\w*\s+[a-z])|[?!]\.?\s+|(?<=[\d)\]\u2019'])\.\s+|\s*//\s*|\s+/\s+")
_WORD = r"\W?[^\W\d_][\w'\u2019-]*"
_LINK = r"(?!(?:and|et|und|y|e|i|de|den|der|van|von|del|della|da|di|dos|la|le|ter|zu)\b|d['\u2019])"
INITIAL = re.compile(r"(?<=\b[^\W\d_])\.\s+(?=" + _LINK + r"[a-z]|" + _WORD + r"(?:\s*:\s|\s+and\s+(?:[a-z]|" + _WORD + r"\s+" + _WORD + r"\s+" + _WORD + r"[\s:])|\s+" + _LINK
                     + r"(?:[a-z\d(]|" + _WORD + r"(?:[:?!]|\s+" + _LINK + r"\w[\w'\u2019-]*(?!\.?,)))))")  # "Lee K. Videos and their", "Lee K. Deep Learning For Cats"; not "K. Lee, A. Roe"
COLON = re.compile(r"[^:]{3,}?(?:\b[^\W\d_]\.|\bal\.?|\(\s*" + YEAR + r"\s*\))\s*:\s+")  # "Smith, J., Roe, B.: A title"
DATED = re.compile(r"([^():]{3,}?)\(\s*" + YEAR + r"[^()]{0,20}\)\s*[.,:]?\s*|([^():\d]{3,}?)[.,;]\s*" + YEAR + r"[.:]\s+")  # "Smith, J. (2020). ", "Jane Smith. 2020. "
COMMAS = re.compile(r"(?:(?:(?:[^\W\d_]\.[\s-]?){1,3}[\w'\u2019 -]{2,30}|[\w'\u2019-]{2,20}\s[A-Z]{1,3})(?:,\s+(?:and\s+)?|\s+and\s+|\s+et al\.?,?\s+))+")  # "A. Smith, B. Roe, A title, J. Neurol. 5"
VANCOUVER = re.compile(r"(?:(?:[\w'\u2019-]+ ){1,3}[A-Z]{1,3}(?:, (?:and )?|; | and ))+(?:(?:(?:[\w'\u2019-]+ ){1,3}[A-Z]{1,3}|others)(?:,? et al)?|et al)\.\s+")  # "Lee K, Roe AB. Sleep"
TAIL = re.compile(r"(?:[,.]?\s*(?:\(?\b" + YEAR + r"\b\)?|\b(?:vol(?:ume|\.)?|no\.|pp?\.)\s*\d+\S*|\[[^\]]*\]|\((?:\d+(?:st|nd|rd|th)|rev(?:ised)?|first|second|third)\s+ed[^)]*\)|\b" + MONTH + r"\b\.?(?:\s+\d{1,2})?))+\s*[.,]*$", re.I)
NO_TITLE = re.compile(r"\s*(?:in:|arXiv|CoRR|bioRxiv|medRxiv|https?:|doi\b|URL\b|Available\b|Accessed\b|Retrieved\b|Proc\.|J\.\s|IEEE Trans|ACM Trans)")
PLACE = re.compile(NO_TITLE.pattern + r"|\s*(?:In:?\s|(?:\w+ ){0,3}(?:Proceedings|Journal|Transactions|Annals|Bulletin|Letters|Archives|Quarterly|Magazine|Review|Reviews|Conference|Acta)\b|IEEE\b|ACM\b|Advances in\b)")
LATEX = re.compile(r"\\[\"'`^~=.uvHcdbkr](?:\s*\{(\w)\}|(?<=[\"'`^~=.])(\w))")  # "Sch\\"olkopf", as BibTeX has it


def is_names(piece: str, first: bool = True) -> bool:
    """Whether a piece of a reference names people, or whoever signs it, and says nothing: the `first` one, or what comes after it,
    where an initial has to show it."""
    said = re.findall(r"\w[\w'\u2019-]*", ET_AL.sub(" ", ASIDE.sub(" ", piece)))
    small = [word for word in said if word[0].islower() and re.split(r"[-'\u2019]", word)[0] not in PARTICLES | {"and", "und", "others"}]
    initials = len(re.findall(r"\b[^\W\d_]\.", piece))
    listed = len(re.findall(r"[,;&]|\band\b", piece)) + 0.5 * initials
    if any(word[0].isdigit() for word in said) or len(small) > (0.1 * len(said) if listed >= 3 else 0) or not first and not initials:
        return False
    return listed >= 1 and len(said) <= 4.5 * (listed + 1) or first and len(said) <= 3


def goes_on(piece: str) -> bool:
    """Whether what stands behind a question mark is still the title: "Forgery? Investigating Replication in Models"."""
    said = WORD.findall(piece)
    return len(said) > 2 and not PLACE.match(piece) and not re.search(r"\d", piece) and (
        sum(word.islower() and word not in ("of", "and", "the", "for", "in") for word in said) > 0 or len(said) > 4 or said[0] in ("A", "An", "On", "How", "What", "Why", "Towards", "Toward"))


def title_at(entry: str) -> tuple[int, int] | None:
    """Where the title of a reference stands, as far as its form tells: in quotation marks; or behind the authors, or the year in
    brackets behind them, up to the next stop. None where there is none, as in "O. Virtanen, Agron. 3, 44-50 (1999)"."""
    quoted = QUOTED.search(entry)
    if quoted and len(WORD.findall(quoted[1] or quoted[2])) >= 2:
        n = 1 if quoted[1] else 2
        return quoted.start(n), quoted.start(n) + len(quoted[n].rstrip(" ,."))
    lead = re.match(r"\s*(?:\[[^\]]{1,20}\]|\(?\d{1,3}[.)])\s+", entry)
    begin = start = lead.end() if lead else 0
    colon, dated, plain = COLON.match(entry, begin), DATED.match(entry, begin), VANCOUVER.match(entry, begin)
    if plain:
        start = plain.end()
    elif colon and is_names(colon[0].rstrip(": ")):
        start = colon.end()
    elif dated and is_names(dated[1] or dated[2]) and not re.search(r"\.\s+[^.]*\b(?!" + _LINK[3:-1] + r")[a-z]{3,}[^.]*$", dated[1] or dated[2]):
        start = dated.end()
    else:
        for after, before in sorted({m.end(): m.start() for one in (STOP, INITIAL) for m in one.finditer(entry, begin)}.items()):
            if not is_names(entry[start:before + 1], start == begin):
                break
            start = after
        commas = COMMAS.match(entry, begin) if start == begin else None
        if commas:
            start = commas.end()
            rest = re.search(r",\s+(?=[^,]*\d)|,\s+in\b", entry[start:])
            return (start, start + rest.start()) if rest and sum(word.islower() for word in WORD.findall(entry[start:start + rest.start()])) >= 2 else None
    ends = sorted((m.start() + (m[0][0] in "?!"), m.end(), m[0][0] in "?!" and "." not in m[0]) for one in (STOP, INITIAL) for m in one.finditer(entry, start + 3)) + [(len(entry), len(entry), False)]
    end = next((a for n, (a, b, asks) in enumerate(ends) if not (asks and n + 1 < len(ends) and goes_on(entry[b:ends[n + 1][0]]))), len(entry))
    inside = re.search(r",\s+(?=[Ii]n\s+(?:Proc|[A-Z0-9]))|\s+(?=https?://|arXiv)|,\s+(?=(?:doi|DOI)\b)", entry[start:end])
    said = TAIL.sub("", entry[start:start + inside.start() if inside else end]).rstrip(" .,;:")
    if len(WORD.findall(said)) < 2 and not (len(said) > 6 and said[:1].isupper()) or NO_TITLE.match(said) or is_place(said):
        return None
    return start, start + len(said)


def is_place(piece: str) -> bool:
    """Whether a piece is a journal with its numbers: "Agron. 3, 44-50 (1999)"."""
    said = WORD.findall(piece)
    return sum(word.isdigit() for word in said) >= 2 and not any(word.islower() and len(word) > 3 for word in said)


def title_in(entry: str) -> str:
    """The words of the title that a reference gives; "" where there is none."""
    entry = LATEX.sub(r"\1\2", entry)
    at = title_at(entry)
    return " ".join(WORD.findall(entry[slice(*at)])[:30]) if at else ""


# ---- the title --------------------------------------------------------------------------------------------------------

def spread(text: str) -> tuple[str, list[int]]:
    """The letters and digits of a text, plainly and in a row, and where each of them stands in it."""
    out, places = [], []
    for i, character in enumerate(text):
        for c in unicodedata.normalize("NFKD", character.lower()):
            if c.isalnum():
                out.append(c)
                places.append(i)
    return "".join(out), places


def whole(title: str, entry: str) -> tuple[int, int] | None:
    """Where a title stands in a reference letter for letter, however it is hyphenated or cut into lines; not as a part of
    a longer one, unless a colon stands between them."""
    want, (have, places) = spread(title)[0], spread(entry)
    at = have.find(want) if len(want) > 5 else -1
    while at >= 0:
        start, end = places[at], places[at + len(want) - 1] + 1
        before, after = entry[:start].rstrip(" ({[\u2018'"), entry[end:].lstrip(" )}]\u2019'*")
        if (not before or not before[-1].isalnum()) and (not after or not after[0].isalnum() or after[:2] in ("In", "in", "//") or after[0].isdecimal()):
            return start, end
        at = have.find(want, at + 1)
    return None


def alike(one: str, other: str) -> bool:
    """Whether two words are one word: spelled otherwise, or in the plural."""
    return one == other or min(len(one), len(other)) > 3 and one[:2] == other[:2] and difflib.SequenceMatcher(None, one, other, autojunk=False).ratio() >= LIKE + 0.05


def closest(title: str, entry: str) -> tuple[float, int, int, list[list[str]]]:
    """The piece of a reference that is most like a title: how alike they are, where the piece stands, and the words that
    differ, those of the title and those of the reference."""
    words = [*WORD.finditer(title)][:LONGEST]
    want = [m.group() for m in words]
    have = [(plainly(m.group()), m.start(), m.end()) for m in WORD.finditer(entry)]
    stops = [n for n in range(1, len(have)) if re.search(r"[.?!]\W*\s", entry[have[n - 1][2]:have[n][1]])] if not re.search(r"[.?!]\s+\w", title) else []
    plain, best = [plainly(word) for word in want], (0.0, 0, 0)
    for first in range(len(have)) if want else ():
        if have[first][0] in plain[:4]:
            window = [word for word, _, _ in have[first:min([first + len(want) + 1, *(n for n in stops if n > first)])]]
            blocks = [b for b in difflib.SequenceMatcher(None, plain, window, autojunk=False).get_matching_blocks() if b.size]
            same = sum(b.size for b in blocks)
            if blocks and same / len(want) > best[0]:
                best = (same / len(want), first + blocks[0].b, first + blocks[-1].b + blocks[-1].size - 1)
    if not best[0]:
        return 0.0, 0, 0, []
    _, first, last = best
    # The piece goes on to the stops around it: a word may have been changed at its beginning or its end.
    while first and not re.search(r"[" + re.escape(STOPS) + r":,)\d]", entry[have[first - 1][2]:have[first][1]]) and not re.fullmatch(r"\w", have[first - 1][0]):
        first -= 1
    while last + 1 < len(have) and not re.search(r"[" + re.escape(STOPS) + r",(\[]|//|\s[-\u2013\u2014]\s", entry[have[last][2]:have[last + 1][1]]) and have[last + 1][0] != "in" and not have[last + 1][0].isdecimal():
        last += 1
    piece = [entry[a:b] for _, a, b in have[first:last + 1]]
    marks = [n for n in range(1, len(want)) if re.search(r":|\s[-\u2013\u2014]\s", title[words[n - 1].end():words[n].start()])]  # "A name: what it is", as a whole, and either half alone
    best = (0.0, [])
    for a, b in [(0, len(want)), *((0, n) for n in marks), *((n, len(want)) for n in marks)]:
        pairs, same = [], 0
        for kind, i, j, k, m in difflib.SequenceMatcher(None, plain[a:b], [plainly(word) for word in piece], autojunk=False).get_opcodes():
            left, right = plain[a + i:a + j], [plainly(word) for word in piece[k:m]]
            if kind == "equal" or "".join(left) == "".join(right) or left and len(left) == len(right) and all(map(alike, left, right)) or JOINING.issuperset([*left, *right]):
                same += len(left)
            else:
                pairs.append([" ".join(want[a + i:a + j]), " ".join(piece[k:m])])
        best = max(best, (2 * same / (b - a + len(piece)), pairs), key=lambda one: one[0])
    return best[0], have[first][1], have[last][2], best[1]


# ---- the authors ------------------------------------------------------------------------------------------------------

def forms(word: str) -> set[str]:
    """A name as it may be written elsewhere, without its accents: Muller and Mueller."""
    umlauts = word.lower().translate(str.maketrans({"\u00e4": "ae", "\u00f6": "oe", "\u00fc": "ue", "\u00f8": "oe", "\u00e5": "aa", "\u00df": "ss", "\u00e6": "ae", "\u0142": "l", "\u00f0": "d", "\u0131": "i"}))
    return {re.sub(r"\W", "", plainly(one).replace("\u0142", "l").replace("\u00f8", "o").replace("\u0131", "i").replace("\u00df", "ss")) for one in (word, umlauts)}


def is_initials(word: str) -> bool:
    letters = re.sub(r"[.\-\u2010\u2011]", "", word)
    return 0 < len(letters) <= 3 and letters.isalpha() and letters.isupper()


class Person:
    """A name, as a reference or a record has it: its words, and the initials beside them."""

    def __init__(self, said: str, words: list[str], initials: str, family: str = ""):
        self.said, self.words, self.initials = said, words, initials
        self.family = [part for word in family.split() for part in re.split(r"[-\u2010\u2011]", word) if part and part.lower() not in PARTICLES]


def person(said: str, family: str = "") -> Person | None:
    """A name out of its words; None for what is none. `family` is known of what a record gives apart."""
    tokens = [one for one in re.findall(r"[^\W\d_](?:[^\W\d_]|['\u2019\u02bc`\u00b4.\-\u2010\u2011](?=[^\W\d_]))*\.?", said) if one.strip(".").lower() not in SUFFIX]
    words, short = [one.strip(".") for one in tokens if not is_initials(one)], [one for one in tokens if is_initials(one)]
    if not words and len(short) > 1 and (names := [one for one in short if len(one) > 1 and one.isalpha()]):  # "LI X", "NG A"
        words, short = names[:1], [one for one in short if one is not names[0]]
    words = [one for one in words if one not in PARTICLES]
    return Person(" ".join(said.split()), words, "".join(re.findall(r"[^\W\d_]", "".join(short))), family) if words or short else None


def people_in(said: str) -> tuple[list[Person], bool]:
    """The people whom the beginning of a reference names, and whether it says that there are others."""
    said, more = ET_AL.subn(" ; ", ASIDE.sub(" ", said))
    chunks = []  # what stands between two commas, and whether it begins another person for sure
    for group in JOINS.split(said):
        for n, piece in enumerate(re.split(r"[,:]", group)):
            one = person(piece.strip(" ."))
            if one:
                chunks.append((one, n == 0))
    out: list[Person] = []
    alone = lambda one: len(one.words) == 1 and not one.initials  # noqa: E731
    n = 0
    while n < len(chunks):
        one = chunks[n][0]
        after = chunks[n + 1] if n + 1 < len(chunks) else None
        if after and not after[1] and one.words and not one.initials and not after[0].words:  # "Smith, J."
            out.append(Person(f"{one.said}, {after[0].said}", one.words, after[0].initials))
            n += 1
        elif after and not after[1] and alone(one) and len(after[0].words) <= 2 and (not n or alone(after[0]) or after[0].initials):  # "Smith, John", "Smith, John A."
            out.append(Person(f"{one.said}, {after[0].said}", [*one.words, *after[0].words], after[0].initials))
            n += 1
        elif one.words:
            out.append(one)
        n += 1
    return out, more > 0


def is_group(one: Person, alone: bool = True) -> bool:
    """Whether a name is that of a group, or may be: a word that stands `alone`, "Nvidia", unless it is known for a family name."""
    words = [word.lower() for word in one.words]
    return any(part in GROUPS for word in words for part in re.split(r"[-\u2010]", word)) or alone and len(words) == 1 and not one.initials and not one.family or len(words) > 5


def agree(given: list[str], short: str, others: list[str], their: str) -> str:
    """Whether the first names of two people may be those of one: "same", "spelling" where they are alike and not the same, or "".
    `given` and `others` are whole ones, `short` and `their` are initials."""
    if not (given or short) or not (others or their):
        return "same"
    ours, theirs = "".join(word[0] for word in given) + short, "".join(word[0] for word in others) + their
    if not given or not others:
        return "same" if {*ours} & {*theirs} else ""
    if any(forms(a) & forms(b) for a in given for b in others) or forms("".join(given)) & forms("".join(others)):
        return "same"
    spelt = ""
    for a in given:
        for b in others:
            short_, long_ = sorted((min(forms(a)), min(forms(b))), key=len)
            common = next((i for i, (x, y) in enumerate(zip(short_, long_)) if x != y), len(short_))
            if common == len(short_) or common >= 3 and len(short_) <= 5 and len(short_) - common <= 2 or frozenset((short_, long_)) in NICKNAMES:
                return "same"
            if alike_names(short_, long_):
                spelt = "spelling"
    return spelt


def alike_names(one: str, other: str) -> bool:
    return min(len(one), len(other)) > 2 and difflib.SequenceMatcher(None, one, other, autojunk=False).ratio() >= LIKE


HOW = ("", "first name", "spelling", "same")  # how a person of a reference fits one of a record, the best last


def fits(one: Person, other: Person) -> str:
    """How a person of a reference fits one of a record: "same"; "spelling" where the name is alike and not the same; "first name"
    where the family name is the same and the first is another; "" for somebody else."""
    ours = [part for word in one.words for part in re.split(r"[-\u2010\u2011]", word) if part]
    theirs = [part for word in other.words for part in re.split(r"[-\u2010\u2011]", word) if part]
    if not ours or not theirs:
        return ""
    if forms("".join(ours)) & forms("".join(theirs)) or forms("".join(sorted(ours))) & forms("".join(sorted(theirs))):
        return "same"
    best = ""
    for family in (other.family,) if other.family else (theirs[-1:], theirs[:1]):  # "Nguyen Van An" may begin with the family
        whole_ = [n for n, word in enumerate(ours) if any(forms(word) & forms(name) for name in family)]
        held = whole_ or [n for n, word in enumerate(ours) if any(alike_names(min(forms(word)), min(forms(name))) for name in family)][:1]
        if held:
            given, others = [word for n, word in enumerate(ours) if n not in held], [word for word in theirs if not any(forms(word) & forms(name) for name in family)]
            how = agree(given, one.initials, others, other.initials)
            if how or whole_:
                best = max(best, "first name" if not how else "same" if how == "same" and whole_ else "spelling", key=HOW.index)
    return best


# ---- the whole reference ------------------------------------------------------------------------------------------------

def authors_of(entry: str, start: int, end: int) -> tuple[list[Person], bool]:
    """The people whom a reference names, its title standing from `start` to `end`: before the title, or, as in "Title / A. Smith,
    B. Roe // Journal", behind a stroke after it."""
    people, more = people_in(entry[:start])
    behind = re.match(r"\s*(?:\[[^\]]*\]\s*)?/(?!/)\s*(.+?)(?:\s*//|\s*\[|\.\s+[-\u2013\u2014]|$)", entry[end:])
    if behind:
        named, others = people_in(behind[1])
        return named or people, others or not named and more
    return people, more


def family(one: Person) -> str:
    first = "," in one.said or one.initials and is_initials(one.said.split()[-1])  # "Smith, John", "Smith JA"; not "J. A. Smith"
    return one.words[0 if first else -1]


def signers(entry: str, title: str) -> list[Person]:
    """The people whom a reference names before its title, without a group."""
    place = whole(title, entry)
    return [one for one in people_in(entry[:place[0]] if place else entry[:80])[0] if one.words and not is_group(one, alone=False)]


def signer(entry: str, title: str) -> str:
    """The family name of the first person whom a reference names; "" where there is none, or a group comes first."""
    place, people = whole(title, entry), signers(entry, title)
    first = next(iter(people_in(entry[:place[0]] if place else entry[:80])[0]), None)
    return family(people[0]) if people and first and people[0].said == first.said else ""


def families(entry: str, title: str) -> list[str]:
    """The family names of the first three people of a reference, plainly; of one who stands alone the first name as well."""
    people = signers(entry, title)[:3]
    names = [family(one) for one in people]
    if len(people) == 1 and len(people[0].words) == 2:
        names = [" ".join([*(word for word in people[0].words if word != names[0]), names[0]])]
    return [name for one in names if (name := re.sub(r"[^\w\s-]", "", plainly(one)).strip())]


def compare(work: dict, entry: str) -> dict:
    """What a reference says otherwise than the record of a work: "title", the words that differ; "others", the people who are
    none of its authors, and "names", those with another first name; "met", how many of those named are its authors, "of" so many; "spelt", the names that are spelt otherwise; "missing", how many authors are not
    named, with nothing to say so; "year", the work's. `work`: "title", "people" (its authors, "Family, First" or "First Family")
    and "year"."""
    out: dict = {}
    place, differ, renamed = whole(work["title"], entry), [], False
    if not place:
        share, *place, differ = closest(work["title"], entry)
        renamed = share < NEAR
        if renamed and not (place := title_at(entry)):
            return {}
        differ = [[work["title"], entry[slice(*place)]]] if renamed else differ
    if differ:
        out["title"] = differ
    people = [one for name in work.get("people") or [] if (one := person(name.replace(",", " "), name.split(",")[0] if "," in name else ""))]
    people = [one for one in people if not is_group(one)] if not all(map(is_group, people[1:])) else [] if any(map(is_group, people[:1])) else people  # a team, and those in it
    named, more = authors_of(entry, *place)
    named = [one for one in named if not is_group(one, alone=not more)]  # "Smith et al." is a person
    if named and people and in_one_alphabet(named, people):
        found = [max((fits(one, other) for other in people), key=HOW.index) for one in named]
        others, names, spelt = ([one.said for one, how in zip(named, found) if how == what] for what in HOW[:3])
        if (work.get("kind") == "book" or len(people) == 1 and (work.get("year") or 0) < 2010) and any(found):  # of a book the services seldom name all the authors, and of some old papers the first alone
            others, names, spelt, people = [], [], [], named
        if others and len(people) < 100:  # OpenAlex tells no more than a hundred
            out["others"] = others
        if names:
            out["names"] = names
        if len(spelt) > 1:  # one may be a slip, or another way to write a name in Latin letters
            out["spelt"] = spelt
        out["met"], out["of"] = len(named) - len(others) - len(names), len(named)
        if not more and len(people) > len(named) + 1 and len(people) <= 30:
            out["missing"] = len(people) - len(named)
    if not same_year(work, entry):
        out["year"] = work["year"]
    return {} if renamed and not (same_hands(out) and out["met"] > 1) else out  # of another title the people have to be the same


def same_year(work: dict, entry: str) -> bool:
    """Whether a reference may give the year of a work, give or take one: a preprint is printed up to five years later, and a book
    anew at any time; a year before that of arXiv, which knows the day, is that of the conference or the journal which the
    reference names. True where either has none."""
    years = [int(year) for year in re.findall(r"(?<![\d./])(?:1[4-9]|20)\d\d(?!\d)", entry)]
    if not work.get("year") or not years:
        return True
    last = {"preprint": work["year"] + 5, "book": 2100}.get(work.get("kind", ""), work["year"] + 1)
    first = work["year"] - ("arxiv" not in (work.get("ids") or {}) or any(one.search(entry) for one in (PRINTED, SHORT, NUMBERS)))
    return any(first <= year <= last for year in years)


def in_one_alphabet(named: list[Person], people: list[Person]) -> bool:
    latin = lambda some: sum(word[0] < "\u0250" for one in some for word in one.words) * 2 >= sum(len(one.words) for one in some)  # noqa: E731
    return latin(named) == latin(people)


# ---- what a reference says of itself -------------------------------------------------------------------------------------

# where papers stand: a journal with its volume and pages, a conference, an archive of preprints
ARCHIVE = r"\barxiv\b|\bcorr\b,?\s*abs|\b(?:bio|med|chem|psy|soc)a?rxiv\b|\bpreprint\b"
PRINTED = re.compile(r"\bproceedings\b|\bproc\.|\bconference\b|\bsymposium\b|\bworkshops?\b|\bjournal\b|\btransactions\b|\bletters\b|\bannals\b|\badvances in neural\b"
                   r"|\b(?:neurips|nips|iclr|icml|cvpr|iccv|eccv|acl|naacl|eacl|emnlp|aaai|ijcai|kdd|sigir|sigmod|vldb|www|chi|uist|interspeech|icassp|icra|iros|corl|colt|aistats|uai|coling|lrec|miccai|siggraph|usenix|ndss|ccs)\b", re.I)
PAPER = re.compile(f"{ARCHIVE}|{PRINTED.pattern}", re.I)
SHORT = re.compile(r"\b(?:J|Ann|Proc|Trans|Rev|Lett|Nat|Sci|Phys|Chem|Biol|Med|Comput|Int|Am|Acad|Soc|Stat|Math|Bull|Arch|Appl|Eng|Environ|Clin)\.,?\s+(?:[A-Z]|\d)")  # "Ann. Stat.", "J. Neurol. 5"
NUMBERS = re.compile(r"\d\s*\(\s*\w+(?:[-\u2013]\w+)?\s*\)\s*[:,]\s*\w?\d|\d{4}\s*;\s*\d|\b\d{1,4}\s*:\s*[eE]?\d{2,}|\bvol(?:ume|\.)?\s*\d+|\bpp?\.\s*\d+\s*[-\u2010-\u2014]\s*\d|\bpages\s+\d|\b\d{1,4}\s*,\s*[eE]?\d+\s*[-\u2010-\u2014]+\s*\d+|\b\d{1,4}\s*\(\d{4}\)\s*[eE]?\d+")
# what is seldom at any of the services, and says nothing by being nowhere
OTHER = re.compile(r"\bthes[ei]s\b|\bdissertation\b|\btech(?:nical|\.)? rep(?:ort|\.)|\breports?\b|\bworking papers?\b|\bwhite ?paper\b|\blecture notes\b(?! in)|\bmanual\b|\bstandard\b|\biso\b|\brfc\b|\bblog\b|\bnews\b|\bwikipedia\b|\bgithub\b|\bhugging ?face\b|\bkaggle\b"
                   r"|\bsoftware\b|\bdocumentation\b|\bdata ?sets?\b(?=[^.]*$)|\bsystem card\b|\bmodel card\b|\baccessed\b|\bretrieved\b|\bavailable (?:at|from|online)\b|\bpersonal communication\b|\bin prep|\bunpublished\b|\bisbn\b|\b\d+(?:st|nd|rd|th) ed\b|\bedition\b|\bpatent\b|\bpress release\b", re.I)
PRESS = re.compile(r"\b(?:press|publish(?:ers?|ing)|verlag|books|wiley|springer|elsevier|routledge|mcgraw|pearson|prentice|addison|o'?reilly|norton|penguin|harper|blackwell|sage|chapman|crc|academic)\b", re.I)
HOUSE = re.compile(r"\b(?:institut\w*|universit\w*|laborator(?:y|ies)|department|ministry|agency)\b", re.I)  # which gives out reports, and numbers them
BLANK = re.compile(r"\b\d{0,4}\.?[xX]{3,}\b|\b(?:arXiv:|abs/)\s*(?:\d{4}\.0{4,5}|0{4}\.\d{4,5}|1234\.5678\d?|\d{4}\.12345)\b|\b(?:First ?name|Last ?name|Author ?(?:One|Two|Name|[12AB])|A\. ?N\. ?Author)\b|\b(?:John|Jane) Doe\b|\bto be (?:updated|added|determined|confirmed)\b|\bplaceholder\b|\bTODO\b|\bcitation needed\b|\blorem ipsum\b", re.I)


# papers that Crossref does not have, and arXiv only of late: of a journal and of conferences that give no DOI
NO_DOI = re.compile(r"\bproceedings\b|\bproc\.|\bconference\b|\bsymposium\b|\bworkshops?\b|\bjournal of machine learning research\b|\bjmlr\b|\bcomputational linguistics\b|\badvances in neural\b|\b(?:neurips|nips|iclr|icml|aistats|uai|colt|acl|naacl|eacl|emnlp|aaai|usenix)\b", re.I)
OF_LATE = 2015


def is_paper(entry: str) -> bool:
    """Whether a reference says that the work is a paper, in a journal, at a conference or in an archive of preprints: these are what
    the services know; a book, a report, a thesis or a page of the web may well be nowhere."""
    said = re.sub(r"\b(?:[A-Z] ){3,}[A-Z]?\b", lambda m: m.group().replace(" ", "") + " ", re.sub(r"https?://\S+", " ", entry))  # "I C L R"
    at = title_at(said)
    behind = said[at[1]:] if at else said
    if NUMBERS.search(behind) and not PRESS.search(behind) and (PRINTED.search(behind) or not HOUSE.search(behind)):
        return True
    return bool(PAPER.search(behind) or SHORT.search(behind)) and not OTHER.search(behind)


def is_bare(entry: str) -> bool:
    """Whether a reference is people, a title and a year, and nothing that says where the work is: no book, no report, no page of
    the web, of which one would say who gives it out, looks like that, but many a paper that a language model has made up does."""
    at = title_at(entry)
    named, more = people_in(entry[:at[0]]) if at else ([], False)
    return len(named) + more > 1 and not re.search(r"[^\W_]", re.sub(rf"\b{YEAR}\b", " ", entry[at[1]:]))


def seldom_listed(entry: str) -> bool:
    """Whether a paper is of a place and a time whose papers Crossref and arXiv often do not have; OpenAlex has them."""
    years = [int(year) for year in re.findall(r"(?<![\d./])(?:1[5-9]|20)\d\d(?!\d)", entry)]
    return bool(years) and max(years) < OF_LATE and bool(NO_DOI.search(entry)) and not re.search(r"\bIEEE\b|\bACM\b|\bSpringer\b|\bLecture Notes\b", entry)


def unfinished(entry: str) -> str:
    """What stands in a reference in place of something that was to be filled in: "arXiv:2407.XXXX", "Firstname Lastname"."""
    found = BLANK.search(entry)
    return " ".join(found.group().split()) if found else ""


def heavy(told: dict) -> bool:
    """Whether so much differs that a slip of the pen is no longer likely: two people who are none of the authors, or a third of those named."""
    others = len(told.get("others", ())) + len(told.get("names", ()))
    return others >= 2 or others > 0 and 3 * others >= told["of"]


def same_hands(told: dict) -> bool:
    """Whether at least half of the people whom a reference names are authors of the work."""
    return told.get("met", 0) > 0 and 2 * told["met"] >= told["of"]


def differs(told: dict) -> bool:
    return any(told.get(what) for what in ("title", "others", "names", "spelt", "missing", "year"))
