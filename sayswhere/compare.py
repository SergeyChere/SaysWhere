# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""What a reference says otherwise than the record of the work that was found for it: its title, its authors, its year.

    told = compare(work, entry)       # what differs, and how many of the people named are its authors
    heavy(told)                       # whether that much differs that the person should look at it first

A reference that a language model has made up is seldom made up whole: most often it is the title of a real paper with
other authors, or a real paper with a word of its title changed. A person makes slips as well, a name misspelt, a year of the
preprint, so nothing here is called false. What differs is told word for word, and the person looks at the paper.

A name is told to be another only where that is sure: "J. Smith", "Smith, John" and "John A. Smith" are one, and so are
Dave and David, Müller and Mueller, Xiao-Ming and Xiaoming; a group, "OpenAI", is compared with nobody."""

from __future__ import annotations

import difflib
import re

from .entries import (
    LOST,
    NUMBERS,
    PARTICLES,
    PRINTED,
    SHORT,
    WORD,
    Person,
    authors_of,
    is_group,
    is_journal,
    is_paper,
    journal_in,
    person,
    place_in,
    spelt_out,
    spread,
    title_at,
    title_in,
    whole,
    years_in,
)
from .sentences import plainly

# what stands between two words of a reference where a title begins,
BEFORE = re.compile(r"[.?!;:,)\d\u201c\u201d\"\u00ab\u00bb]")
AFTER = re.compile(r"[.?!;,(\[\u201c\u201d\"\u00ab\u00bb]|//|\s[-\u2013\u2014]\s")  # and where it ends
LONGEST = 60  # words of a title that are compared
# another one of these is no other title
JOINING = frozenset("a an the and of for in on to with by from at via using through towards toward".split())
LIKE = 0.8  # how alike two spellings of one word are at least, or two names (difflib)
SAME, NEAR = 0.92, 0.6  # of the words of two titles, this share is common to them: the same title, and one like it
# of the letters of a title, so many at most are otherwise where it is misspelt: three of 36, and "lake" is no misspelt
# "river"
SLIPS = 1 / 12
GENERAL = frozenset(
    """
journal j international int proceedings proc transactions trans annual conference conf review reviews rev letters lett
research res science sciences sci advances adv annals ann bulletin bull american am european eur new
""".split()
)  # words that say little of which journal it is
ROMAN_NUMBERS = {roman: str(n) for n, roman in enumerate("I II III IV V VI VII VIII IX X XI XII".split(), 1)}
WITHIN = re.compile(r"[,.;]\s*[Ii]n:?\s")
SPOILT = re.compile(rf"[{LOST}\x80-\x9f]")  # a record has lost a letter of a name, or has it in the code of old Windows
NUMBERED = 100000  # so large are no pages, but the numbers that journals give their papers
# "Ann. Phys. 17, 891 (1905)" stands in volume 322 for the services
COUNTED_ANEW = re.compile(r"\bannalen der physik\b", re.I)
NICKNAMES = {
    frozenset(pair.split("/"))
    for pair in """
tom/thomas mike/michael jim/james bill/william will/william bob/robert rob/robert tony/anthony dick/richard rick/richard
ted/edward ted/theodore jack/john hank/henry harry/henry larry/lawrence larry/laurence liz/elizabeth beth/elizabeth
betty/elizabeth peggy/margaret meg/margaret maggie/margaret sasha/alexander sasha/aleksandr misha/mikhail
volodya/vladimir kolya/nikolai dima/dmitry dima/dmitri zhenya/evgeny gene/eugene chuck/charles charlie/charles
jerry/gerald gerry/gerald bert/albert al/albert ron/ronald nate/nathan nate/nathaniel gus/august kate/catherine
kathy/catherine cathy/katherine tina/christina trish/patricia pat/patricia patty/patricia sandy/alexander sandy/sandra
hans/johannes jan/johannes pepe/jose paco/francisco nacho/ignacio aleksandr/alexander aleksandr/alexandre aleksei/alexey
aleksey/alexey yury/yuri yuriy/yuri mikhail/michael piotr/peter pyotr/peter petr/peter pavel/paul evgeny/eugene
ilya/ilia vasily/basil joe/joseph joey/joseph fred/alfred jake/jacob luke/lucas geoff/jeffrey becky/rebecca
lisa/elisabeth abby/abigail libby/elizabeth ollie/oliver ginny/virginia lena/elena katya/ekaterina tanya/tatiana
nadya/nadezhda vanya/ivan slava/vyacheslav vova/vladimir natasha/natalia lyuda/liudmila
""".split()
}


# ---- the title
# ----------------------------------------------------------------------------------------------------------


def alike(one: str, other: str) -> bool:
    """Whether two words are one word: spelled otherwise, or in the plural."""
    return (
        one == other
        or min(len(one), len(other)) > 3
        and one[:2] == other[:2]
        and difflib.SequenceMatcher(None, one, other, autojunk=False).ratio() >= LIKE + 0.05
    )


def closest(title: str, entry: str) -> tuple[float, int, int, list[list[str]]]:
    """The piece of a reference that is most like a title: how alike they are, where the piece stands, and the words
    that differ, those of the title and those of the reference."""
    words = [*WORD.finditer(title)][:LONGEST]
    want = [m.group() for m in words]
    have = [(spelt_out(m.group()), m.start(), m.end()) for m in WORD.finditer(entry)]
    stops = (
        [n for n in range(1, len(have)) if re.search(r"[.?!]\W*\s", entry[have[n - 1][2] : have[n][1]])]
        if not re.search(r"[.?!]\s+\w", title)
        else []
    )
    plain, best = [spelt_out(word) for word in want], (0.0, 0, 0)
    for first in range(len(have)) if want else ():
        if have[first][0] in plain[:4]:
            window = [
                word for word, _, _ in have[first : min([first + len(want) + 1, *(n for n in stops if n > first)])]
            ]
            blocks = [
                b for b in difflib.SequenceMatcher(None, plain, window, autojunk=False).get_matching_blocks() if b.size
            ]
            same = sum(b.size for b in blocks)
            if blocks and same / len(want) > best[0]:
                best = (same / len(want), first + blocks[0].b, first + blocks[-1].b + blocks[-1].size - 1)
    if not best[0]:
        return 0.0, 0, 0, []
    _, first, last = best
    # The piece goes on to the stops around it, or to where the title of the reference ends by its form: a word may have
    # been
    # changed at its beginning or its end.
    at, between = title_at(entry) or (0, len(entry)), lambda n: entry[have[n][2] : have[n + 1][1]]
    while first and have[first][1] > at[0] and not BEFORE.search(between(first - 1)) and len(have[first - 1][0]) > 1:
        first -= 1
    while (
        last + 1 < len(have)
        and have[last][2] < at[1]
        and not AFTER.search(between(last))
        and have[last + 1][0] != "in"
        and not have[last + 1][0].isdecimal()
        and not is_journal(entry, have[last + 1][1])
    ):
        last += 1
    piece = [entry[a:b] for _, a, b in have[first : last + 1]]
    # "A name: what it is", as a whole, and either half alone
    marks = [
        n
        for n in range(1, len(want))
        if re.search(r":|\s[-\u2013\u2014]\s", title[words[n - 1].end() : words[n].start()])
    ]
    best = (0.0, [])
    for a, b in [(0, len(want)), *((0, n) for n in marks), *((n, len(want)) for n in marks)]:
        pairs, same = [], 0
        for kind, i, j, k, m in difflib.SequenceMatcher(
            None, plain[a:b], [spelt_out(word) for word in piece], autojunk=False
        ).get_opcodes():
            left, right = plain[a + i : a + j], [spelt_out(word) for word in piece[k:m]]
            if (
                kind == "equal"
                or "".join(left) == "".join(right)
                or left
                and len(left) == len(right)
                and all(map(alike, left, right))
                or JOINING.issuperset([*left, *right])
            ):
                same += len(left)
            else:
                pairs.append([" ".join(want[a + i : a + j]), " ".join(piece[k:m])])
        best = max(best, (2 * same / (b - a + len(piece)), pairs), key=lambda one: one[0])
    return best[0], have[first][1], have[last][2], best[1]


def words_apart(title: str, given: str) -> list[list[str]]:
    """The words of a misspelt title that differ from those of the work; the whole of both where many do, or where they
    are cut otherwise."""
    ours, theirs, out = WORD.findall(title), WORD.findall(given), []
    for kind, i, j, k, m in difflib.SequenceMatcher(
        None, [*map(spelt_out, ours)], [*map(spelt_out, theirs)], autojunk=False
    ).get_opcodes():
        if kind != "equal" and not JOINING.issuperset(map(spelt_out, [*ours[i:j], *theirs[k:m]])):
            out += (
                [[one, other] for one, other in zip(ours[i:j], theirs[k:m])]
                if j - i == m - k
                else [[" ".join(ours[i:j]), " ".join(theirs[k:m])]]
            )
    return out if len(out) < 4 and all(len(one.split()) < 4 for pair in out for one in pair) else [[title, given]]


def is_trifle(theirs: str, ours: str, title: str, entry: str, place: tuple[int, int], journal: str) -> bool:
    """Whether words that differ say nothing: they are cut otherwise, "γ γ", or spelt as in England; one is a Roman
    number; the record has a letter of a formula twice, or not at all, or the number of the paper before its title, or
    that of a book of Princeton behind it; or they belong to what stands behind the title in the reference, the name of
    the journal, say."""
    one, other = ("".join(spelt_out(word) for word in WORD.findall(text)) for text in (theirs, ours))
    if (
        one == other
        or spread(theirs)[0] == spread(ours)[0] != ""
        or ROMAN_NUMBERS.get(theirs) == ours
        or ROMAN_NUMBERS.get(ours) == theirs
        or in_america(one) == in_america(other)
    ):
        return True
    if ours and theirs:
        return False
    if ours:
        return all(
            len(word) < 2 or word.isdecimal() or plainly(word) in map(plainly, WORD.findall(journal))
            for word in WORD.findall(ours)
        )
    return (
        all(len(word) < 3 and word in WORD.findall(entry[slice(*place)]) for word in WORD.findall(theirs))
        or bool(re.fullmatch(r"[IVXLC]+|\d{1,3}", theirs))
        and title.startswith(theirs)
        or bool(re.fullmatch(r"AM \d+(?: Volume \d+)?", theirs))
        or spread(entry[place[1] : place[1] + 3 * len(theirs)])[0].startswith(spread(theirs)[0])
    )


def in_america(word: str) -> str:
    """A word as it is spelt there: "modelling" is "modeling", and "behaviour" "behavior"."""
    for britain, america in (
        ("ll", "l"),
        ("our", "or"),
        ("is", "iz"),
        ("ys", "yz"),
        ("ae", "e"),
        ("oe", "e"),
        ("tre", "ter"),
        ("ogue", "og"),
        ("dgement", "dgment"),
        ("ence", "ense"),
        ("amme", "am"),
    ):
        word = word.replace(britain, america)
    return word


def apart(one: str, other: str) -> int:
    """How many letters have to be changed, added or left out to make one text of another (Levenshtein), counted as
    Myers does (1999): a column of the table is two numbers, whose bits say where the count goes up and where it goes
    down."""
    places: dict[str, int] = {}
    for n, letter in enumerate(one):
        places[letter] = places.get(letter, 0) | 1 << n
    every, last = (1 << len(one)) - 1, 1 << len(one) >> 1
    up, down, count = every, 0, len(one)
    for letter in other if one else ():
        same = places.get(letter, 0) | down
        level = ((same & up) + up ^ up) | same
        right, left = down | ~(level | up) & every, up & level
        count += bool(right & last) - bool(left & last)
        right, left = (right << 1 | 1) & every, left << 1 & every
        up, down = left | ~(same | right) & every, right & same
    return count if one else len(other)


def is_turned(one: str, other: str) -> bool:
    """Whether two letters that stand side by side have changed places: "thye"."""
    unlike = [n for n, (a, b) in enumerate(zip(one, other)) if a != b]
    return (
        len(one) == len(other)
        and len(unlike) == 2
        and unlike[1] == unlike[0] + 1
        and one[unlike[0]] == other[unlike[1]]
        and one[unlike[1]] == other[unlike[0]]
    )


def is_misspelt(title: str, entry: str) -> bool:
    """Whether the title that a reference gives is this one with mistakes of the pen: a few letters are otherwise,
    however either is cut into words, "purific ation"; or a letter or two of any of its words, "thye". Another word is
    no mistake of the pen, unless it is a little one, or says once more what stands before it, "Structural intervention
    distance (SID)"."""
    at, given = title_at(entry), title_in(entry)
    if not at or not given:
        return False
    ours, theirs = ([plainly(word) for word in WORD.findall(one)] for one in (title, given))
    if len(theirs) < len(ours) <= 2 * len(theirs):  # a stop in the midst of the title: "HYSYS.Plant"
        longer = [plainly(word) for word in WORD.findall(entry[at[0] :])[: len(ours)]]
        if is_same_text(ours, longer):
            return True
    return is_same_text(ours, theirs)


def is_same_text(ours: list[str], theirs: list[str]) -> bool:
    want, said = "".join(ours), "".join(theirs)
    most = max(len(want), len(said))
    unlike = apart(want, said) if min(len(want), len(said)) > 0.6 * most else most
    if most > 15 and unlike <= SLIPS * most or unlike > 0.4 * most:
        return unlike <= SLIPS * most

    def same(one, other):
        return apart(one, other) <= (len(one) > 2) + (len(one) > 4) or is_turned(one, other)

    at, initials = 0, "".join(word[0] for word in ours)
    for word in theirs:
        while at < len(ours) and ours[at] in JOINING and not same(ours[at], word):
            at += 1
        if at < len(ours) and same(ours[at], word):
            at += 1
        elif word not in JOINING and not (len(word) > 1 and word in initials):
            return False
    return len(ours) > 2 and JOINING.issuperset(ours[at:])


# ---- the authors
# --------------------------------------------------------------------------------------------------------


def forms(word: str) -> set[str]:
    """A name as it may be written elsewhere, without its accents: Muller and Mueller, Novič and Novich."""
    umlauts = word.lower().translate(
        str.maketrans(
            {"ä": "ae", "ö": "oe", "ü": "ue", "ø": "oe", "å": "aa", "ß": "ss", "æ": "ae", "ł": "l", "ð": "d", "ı": "i"}
        )
    )
    # and what English makes of Russian letters
    carons = word.lower().translate(str.maketrans({"č": "ch", "š": "sh", "ž": "zh", "ş": "sh"}))
    return {
        re.sub(r"\W", "", plainly(one).replace("ł", "l").replace("ø", "o").replace("ı", "i").replace("ß", "ss"))
        for one in (word, umlauts, carons)
    }


def agree(given: list[str], short: str, others: list[str], their: str) -> str:
    """Whether the first names of two people may be those of one: "same", "spelling" where they are alike and not the
    same, or "". `given` and `others` are whole ones, `short` and `their` are initials."""
    if not (given or short) or not (others or their):
        return "same"
    ours, theirs = (
        plainly("".join(word[0] for word in given) + short),
        plainly("".join(word[0] for word in others) + their),
    )
    if not given or not others:
        return "same" if {*ours} & {*theirs} else ""
    if any(forms(a) & forms(b) for a in given for b in others) or forms("".join(given)) & forms("".join(others)):
        return "same"
    spelt = ""
    for a in given:
        for b in others:
            short_, long_ = sorted((min(forms(a)), min(forms(b))), key=len)
            common = next((i for i, (x, y) in enumerate(zip(short_, long_)) if x != y), len(short_))
            if (
                common == len(short_)
                or common >= 3
                and len(short_) <= 5
                and len(short_) - common <= 2
                or frozenset((short_, long_)) in NICKNAMES
            ):
                return "same"
            if alike_names(short_, long_):
                spelt = "spelling"
    return spelt


def alike_names(one: str, other: str) -> bool:
    return min(len(one), len(other)) > 2 and (
        difflib.SequenceMatcher(None, one, other, autojunk=False).ratio() >= LIKE or is_turned(one, other)
    )


def people_of(work: dict) -> list[Person]:
    """The authors of a work, as its record names them: "Family, First" or "First Family"."""
    return [
        one
        for name in work.get("people") or []
        if (one := person(name.replace(",", " "), name.split(",")[0] if "," in name else ""))
    ]


HOW = ("", "first name", "spelling", "same")  # how a person of a reference fits one of a record, the best last


def given(words: list[str], family: set[int], initials: str) -> list[str]:
    """The first names among the words of a name, without the particles that stand before the family name: "C. Van Der
    Ven" has none but the initial. "Di Wu" is called Di."""
    rest, begin = [n for n in range(len(words)) if n not in family], min(family, default=0)
    while begin and begin - 1 not in family and words[begin - 1].lower() in PARTICLES:
        begin -= 1
    apart = [words[n] for n in rest if not begin <= n < min(family, default=0)]
    return apart if apart or initials or len(rest) > 1 else [words[n] for n in rest]


def fits(one: Person, other: Person) -> str:
    """How a person of a reference fits one of a record: "same"; "spelling" where the name is alike and not the same;
    "first name" where the family name is the same and the first is another; "" for somebody else."""
    ours = [part for word in one.words for part in re.split(r"[-\u2010\u2011]", word) if part]
    theirs = [part for word in other.words for part in re.split(r"[-\u2010\u2011]", word) if part]
    if not ours or not theirs:
        return ""
    if forms("".join(ours)) & forms("".join(theirs)) or forms("".join(sorted(ours))) & forms("".join(sorted(theirs))):
        return "same"
    for n, (particle, name) in enumerate(zip(theirs, theirs[1:])):
        # "DelMagno" for "Del Magno"
        if particle.lower() in PARTICLES | {"mc", "mac"} and any(forms(particle + name) & forms(word) for word in ours):
            return fits(
                one,
                Person(other.said, [*theirs[:n], particle + name, *theirs[n + 2 :]], other.initials, particle + name),
            )
    if (
        other.family
        and len(ours) == 1
        and one.initials[:1].lower() == plainly(other.family[0])[:1]
        and any(forms(ours[0]) & forms(word) for word in theirs if word not in other.family)
    ):
        return "same"  # the record has the family name for the first one: "Eric, Roe J."
    best = ""
    # "Nguyen Van An" may begin with it, and "Pilar Quist Brandt" sign with the first of two
    families = [other.family] if other.family else [theirs[-1:], theirs[:1], *([word] for word in theirs[1:-1])]
    for family in families:
        whole_ = [n for n, word in enumerate(ours) if any(forms(word) & forms(name) for name in family)]
        held = whole_ or {
            n
            for n in (
                next((n for n, word in enumerate(ours) if alike_names(min(forms(word)), min(forms(name)))), None)
                for name in family
            )
            if n is not None
        }
        if held:
            known = {n for n, word in enumerate(theirs) if any(forms(word) & forms(name) for name in family)}
            how = agree(
                given(ours, {*held}, one.initials), one.initials, given(theirs, known, other.initials), other.initials
            )
            if how or whole_:
                best = max(
                    best, "first name" if not how else "same" if how == "same" and whole_ else "spelling", key=HOW.index
                )
    return "same" if best == "spelling" and SPOILT.search(other.said) else best


# ---- the whole reference
# ------------------------------------------------------------------------------------------------


def restored(title: str, given: str) -> str:
    """The title of a record; as the reference gives it, if nothing differs but letters that the record has lost:
    "M\ufffdwen"."""
    letters = [re.escape(spread(part)[0]) for part in re.split(f"{LOST}+", title)]
    return given if len(letters) > 1 and re.fullmatch(".".join(letters), spread(given)[0]) else title


def compare(work: dict, entry: str) -> dict:
    """What a reference says otherwise than the record of a work: "title", the words that differ; "others", the people
    who are none of its authors, and "names", those with another first name, with what the record "called" them, if they
    are the same people; "spelt", the names that are spelt otherwise, and how they are "written" in the record; "met",
    how many of those named are its authors, and "of" how many; "missing", how many authors are not named, with nothing
    to say so, and "unsigned", that none is; "year", the work's; "place", where it was printed, and where the reference
    says so, or "volume" and "page", those of the same journal in which it stands. `work`: "title", "people" (its
    authors, "Family, First" or "First Family") and "year"; "journal", "volume" and "pages" if they are known."""
    out: dict = {}
    at = title_at(entry)
    title = restored(work["title"], entry[slice(*at)] if at else "")
    place, differ, renamed = whole(title, entry), [], False
    if not place:
        share, *place, differ = closest(title, entry)
        renamed = share < NEAR
        if renamed and not (place := at):
            return {}
        want, have = ({spelt_out(word) for word in WORD.findall(one) if len(word) > 2} for one in (title, entry))
        if at and len(want & have) < 0.85 * len(want) and is_misspelt(title, entry):
            # known by its letters alone: that is always told
            renamed, place, differ = False, at, words_apart(title, entry[slice(*at)])
        said = {plainly(word) for word in WORD.findall(entry[slice(*place)])}
        # a journal stands where others give the title
        if renamed and (len(said) < 3 or said <= {plainly(word) for word in WORD.findall(work.get("journal") or "")}):
            renamed = False
        elif renamed:
            differ = [[title, entry[slice(*place)]]]
    if differ := [pair for pair in differ if not is_trifle(*pair, title, entry, place, work.get("journal") or "")]:
        out["title"] = differ
    if not same_year(work, entry) and not work.get("anew"):
        out["year"] = work["year"]
    if other := elsewhere(work, entry):
        out["place"] = other
    elif at:
        out.update(misplaced(work, entry))
    if WITHIN.search(entry, 0, place[0]):  # "B. Roe, in: A. Lee (Ed.), The book of boats": the book that holds the work
        return out
    people = people_of(work)
    # a team, and those in it
    people = (
        [one for one in people if not is_group(one)]
        if not all(map(is_group, people[1:]))
        else []
        if any(map(is_group, people[:1]))
        else people
    )
    # a name may stand before the title with nothing between them, and one behind that of the record, "Memoir on boats,
    # by M. Roe"
    if "title" in out:
        known = {plainly(word) for one in people for word in one.words}
        by = known.union(map(plainly, WORD.findall(entry[: place[0]])), ("by", "par", "von", "m", "mr", "dr"))
        out["title"] = [
            [theirs, ours]
            for theirs, ours in out["title"]
            if theirs and ours or not (by if theirs else known).issuperset(map(plainly, WORD.findall(theirs or ours)))
        ]
        out = {key: value for key, value in out.items() if value}
    start = place[0]
    if (
        at
        and at[0] < start
        and not {form for word in WORD.findall(entry[at[0] : start]) for form in forms(word)}
        & {form for one in people for name in one.words for form in forms(name)}
    ):
        start = at[0]  # what stands between is no person, but a conference, say
    named, more = authors_of(entry, start, place[1])
    if people and not named and not more and not re.search(r"[^\W\d_]", entry[:start]):
        behind = {form for word in {*WORD.findall(entry[place[0] :])} - {*WORD.findall(title)} for form in forms(word)}
        met = [any(forms(name) & behind for name in one.family or one.words[-1:]) for one in people]
        if met[0]:  # "Boats of paper Ann Roe and Bo Lee J. Ponds 5, 1 (2010)"
            out["met"] = out["of"] = sum(met)
        elif is_paper(entry):  # a page of the web is often signed by nobody
            out["unsigned"] = True
    named = [one for one in named if not is_group(one, alone=not more)]  # "Smith et al." is a person
    if named and people and in_one_alphabet(named, people):
        more = more or any(is_crowd(one, people) for one in named)
        fit = [[fits(one, other) for other in people] for one in named]
        found = ["same" if is_crowd(one, people) else max(how, key=HOW.index) for one, how in zip(named, fit)]
        others, names, spelt = ([one.said for one, how in zip(named, found) if how == what] for what in HOW[:3])
        if any(found) and (work.get("kind") == "book" or len(people) == 1 and (work.get("year") or 0) < 2010):
            # of a book the services seldom name all the authors, and of some old papers the first alone
            others, names, spelt, people = [], [], [], named
        if others and len(people) < 100:  # OpenAlex tells no more than a hundred
            out["others"] = others
        if names:
            out["names"] = names
            called = {
                one.said: called_there(n, fit, people, work["people"])
                for n, (one, how) in enumerate(zip(named, found))
                if how == HOW[1]
            }
            out["called"] = [called[name] for name in names]
        if spelt:
            out["spelt"], theirs = (
                spelt,
                [people[how.index(HOW[2])].said for one, how in zip(named, fit) if one.said in spelt and HOW[2] in how],
            )
            out["written"] = [
                next((name for name in work["people"] if name.replace(",", " ").split() == said.split()), said)
                for said in theirs
            ]
        out["met"], out["of"] = len(named) - len(others) - len(names), len(named)
        if not more and len(people) > len(named) + 1 and len(people) <= 30:
            out["missing"] = len(people) - len(named)
    # of another title the people have to be the same
    return {} if renamed and not (same_hands(out) and out["met"] > 1) else out


def called_there(n: int, fit: list[list[str]], people: list[Person], names: list[str]) -> str:
    """How a record calls the author whom a reference names with another first name: the one with his family name who
    has his place in the list, counted from its beginning or its end, or beside one whom both know; "" if that is
    somebody else, whose family name is as common. `names`: the authors as the record has them, "Family, First"."""

    def knows(i, k):
        return 0 <= i < len(fit) and 0 <= k < len(people) and fit[i][k] in HOW[2:]

    one = next(
        (
            people[k]
            for k, how in enumerate(fit[n])
            if how == HOW[1]
            and (k == n or len(people) - k == len(fit) - n or knows(n - 1, k - 1) or knows(n + 1, k + 1))
        ),
        None,
    )
    return next((name for name in names if one and name.replace(",", " ").split() == one.said.split()), "")


def elsewhere(work: dict, entry: str) -> list[str] | None:
    """Where a work was printed, and the journal that a reference names, if that is quite another place: another name,
    another volume and another first page, unless that is 1, or the name alone of an article whose volume and pages were
    never registered; nothing if it is the same, and None if it cannot be told. A preprint is printed elsewhere later.
    """
    (name, _), (volume, page) = journal_in(entry), place_in(entry)
    names, its, pages = (
        [one for one in (work.get("journal") or "").split(" | ") if one],
        work.get("volume") or "",
        work.get("pages") or "",
    )
    first, numbers = (
        next(iter(re.findall(r"\d+", pages)), "").lstrip("0"),
        {one.lstrip("0") for one in re.findall(r"\d+", entry)},
    )
    if (
        not (name and volume and page and names and (its or first or work.get("kind") == "article"))
        or work.get("kind") == "preprint"
        or (name[0] < "\u0250") != (names[0][0] < "\u0250")
    ):
        return None
    known = {one for one in (its.lstrip("0"), first) if one}
    if (
        its == volume
        or first == str(page) != "1"
        or known
        and known <= numbers
        or any(may_be_one(name, one) for one in names)
    ):
        return []
    return [f"{names[0]} {its}{':' if its and pages else ''}{pages}".rstrip(), name]


def pages_of(said: str) -> tuple[int, int]:
    """The first page and the last of "345-67", "S12-S19" or "1186"; 0 of what is none."""
    found = re.match(r"\s*[A-Za-z]{0,2}(\d+)(?:\s*[-\u2010-\u2014]+\s*[A-Za-z]{0,2}(\d+))?", said)
    if not found:
        return 0, 0
    first, last = found[1], found[2] or found[1]
    return int(first), max(int(first), int(first[: max(0, len(first) - len(last))] + last))


def misplaced(work: dict, entry: str) -> dict:
    """The volume and the pages that the services have for a paper, "volume" and "page", where a reference that names
    its journal has others. Nothing where the reference may be right as well: with a page inside the paper, with page 1,
    which is that of a copy, with the number of a paper where the other gives a page, and with a volume that is called
    by its year or was counted anew."""
    (name, _), (volume, page), (first, last) = journal_in(entry), place_in(entry), pages_of(work.get("pages") or "")
    names, volumes = (
        [one for one in (work.get("journal") or "").split(" | ") if one],
        re.findall(r"\d+", work.get("volume") or ""),
    )
    if (
        work.get("kind") != "article"
        or not (name and volume and page and volumes and first)
        or any(len(one) > 3 for one in volumes)
        or any(map(COUNTED_ANEW.search, names))
    ):
        return {}
    numbers = {int(one) for one in re.findall(r"\d+", entry)}
    other = {
        **({} if numbers & {*map(int, volumes)} else {"volume": work["volume"]}),
        **({} if first <= page <= last or first in numbers else {"page": work["pages"]}),
    }
    if "page" in other and (min(page, first) < 2 or (page < NUMBERED) != (first < NUMBERED)):
        return {}
    return other if any(may_be_one(name, one, sure="page" in other) for one in names) else {}


def may_be_one(name: str, other: str, sure: bool = False) -> bool:
    """Whether two names may be those of one journal: every word of the one begins a word of the other, "J Phys", or
    most of those that say which it is; or the one is made of the first letters of the other, "PNAS". `sure`: it is that
    journal, and none with a longer name, "Nature" and "Nature Communications", nor another part of it, "Phys. Rev. B"
    and "Phys. Rev. D"."""
    short, long = sorted(
        ([word for word in WORD.findall(plainly(one)) if word not in JOINING] for one in (name, other)), key=len
    )

    def begins(one, another):
        return one.startswith(another) or another.startswith(one)

    at = 0
    for word in long:
        at += at < len(short) and begins(word, short[at])
    if "".join(word[0] for word in long) in short or at == len(short) and not sure:
        return True
    if sure:
        return at == len(short) and (at > 2 or len(long) == at > 0)
    telling = [[word for word in one if word not in GENERAL and len(word) > 2] for one in (short, long)]
    met = sum(any(begins(one, another) for another in telling[1]) for one in telling[0])
    return met > 0.5 * min(map(len, telling))


def same_signers(work: dict, named: list[Person]) -> float:
    """How much says that the people whom a reference names have signed a work, whatever its title: 1 for each whose
    first name is written out, a half for one with an initial, and 1 more if nobody else has signed it; 0 if one of them
    has not, or of many a quarter."""
    people = people_of(work)
    met = [
        min(2, *(len(who.words) for who in (one, other))) / 2
        for one in named
        if (other := next((other for other in people if fits(one, other) in HOW[2:]), None))
    ]
    return (
        sum(met) + (len(people) == len(named))
        if met and (len(met) == len(named) or len(met) > 2 and 4 * len(met) >= 3 * len(named))
        else 0.0
    )


def is_crowd(one: Person, people: list[Person]) -> bool:
    """Whether what was read as one person is several of the authors, with no comma between them: "Roe R. Lee S. Fox G"."""
    return (
        len(one.words) > 2
        and sum(
            any(forms(word) & forms(name) for word in one.words for name in other.family or other.words[-1:])
            for other in people
        )
        > 1
    )


def same_year(work: dict, entry: str) -> bool:
    """Whether a reference may give the year of a work, give or take one: a preprint is printed up to five years later,
    and a book anew at any time; some journals print a paper two years after they have shown it, and the year is right
    where its page is; a year before that of arXiv, which knows the day, is that of the conference or the journal which
    the reference names, or the paper has one of the first numbers of January. True where either has none."""
    years = years_in(entry)
    if not work.get("year") or not years:
        return True
    printed = str(place_in(entry)[1]) == next(iter(re.findall(r"[1-9]\d*", work.get("pages") or "")), "1") != "1"
    last = {"preprint": work["year"] + 5, "book": 2100}.get(work.get("kind", ""), work["year"] + 1 + printed)
    number = (work.get("ids") or {}).get("arxiv") or ""
    first = work["year"] - (
        not number
        or bool(re.match(r"\d\d01\.0[01]", number))
        or any(one.search(entry) for one in (PRINTED, SHORT, NUMBERS))
    )
    return any(first <= year <= last for year in years)


def in_one_alphabet(named: list[Person], people: list[Person]) -> bool:
    def latin(some):
        return sum(word[0] < "\u0250" for one in some for word in one.words) * 2 >= sum(len(one.words) for one in some)

    return latin(named) == latin(people)


def heavy(told: dict) -> bool:
    """Whether so much differs that a slip of the pen is no longer likely: more than a third of the people named are
    none of the authors, or two of up to sixteen, for what a conference prints may have an author more, or less, than
    the preprint had. One of several who has the family name of an author, and another initial, is half a one: "A. Roe"
    may be called Fred. So is one whose first name is written out as another, if he has the place of that author in the
    list, and nobody else is a stranger there."""
    names, short = told.get("names", ()), lambda name: sum(len(word) > 1 for word in WORD.findall(name)) < 2
    slip = len(names) == 1 and not told.get("others") and any(told.get("called", ()))
    others = len(told.get("others", ())) + sum(0.5 if told["of"] > 1 and (short(name) or slip) else 1 for name in names)
    return others >= 2 and 8 * others >= told["of"] or others >= 1 and 3 * others > told["of"]


def same_hands(told: dict) -> bool:
    """Whether at least half of the people whom a reference names are authors of the work."""
    return told.get("met", 0) > 0 and 2 * told["met"] >= told["of"]


def differs(told: dict) -> bool:
    return any(
        told.get(what)
        for what in ("title", "others", "names", "unsigned", "spelt", "missing", "year", "place", "volume", "page")
    )
