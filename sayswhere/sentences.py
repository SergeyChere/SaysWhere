# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Sentences and words, by one rule for the manuscript and for its sources: where a sentence ends, which words of it
count, and how close two sentences are."""

from __future__ import annotations

import math
import re
import unicodedata
from collections import Counter

GAP = "\ue001"  # stands in a source's text where something was left out: a formula, the number of a reference
REF = "\ue002"  # stands for a gap where a reference was, until the text is cut into sentences
CITED = "\ue000"  # stands in the manuscript's text, while it is cut, for each character of a citation
OPENING = "\"'\u00ab\u201c\u201e(["
SENTENCE_END = re.compile(r"[.!?\u2026][\"'\u00bb\u201d)\]]*(?:[\s" + GAP + REF + "]*" + CITED + r"++[.]?)*[\s" + GAP + REF + r"]+")
POINT = re.compile(r"(?<=\s)[\u2022\u25e6\u25aa\u2023\u25cf\u25a0](?=\s)")
WORD = re.compile(r"\w+")
MIDDLE = "\u00b7\u2219\u22c5"  # the point of a number that stands in the middle of the line, as in The Lancet
TOKEN = re.compile(r"\d{1,3}(?:,\d{3})+(?!\d)|\d+(?:(?:[.,]|[" + MIDDLE + "](?!10" + GAP + r"?\^))\d+)?|\w+")  # a number is one word: 0.5, 0,5, 0\u00b75, 1,200; 2\u00b710^6 is more
# After these a full stop ends no sentence, whatever follows: a name does, a number, or what the word speaks of.
NEVER_ENDS = frozenset("""mr mrs ms dr prof st mt ft gen col lt sgt capt sen rep gov rev hon fig figs eq eqs ref refs p pp cf
vs viz approx ca resp e.g i.e op suppl \u0441\u043c \u0441\u0442\u0440 \u0440\u0438\u0441 \u0442\u0430\u0431\u043b \u0441\u0440 \u043d\u0430\u043f\u0440 \u0446\u0438\u0442 \u0443\u043a \u0434\u0438\u0432""".split())
COUNTED = frozenset("""no nos n\u00b0 wt vol vols ch chap sec art tab jan feb mar apr jun jul aug sep sept oct nov dec
\u0441 \u0442 \u0433\u043b \u0438\u0437\u0434 \u0432\u044b\u043f \u0442\u043e\u043c""".split())  # and before a number neither does it after these
LETTERS_WITH_DOTS = re.compile(r"(?:[^\W\d_]\.)+|Ph\.D\.")  # J. or U.S. or a.m.
# The words that often begin an English sentence: after letters with dots, one of them says that the sentence has ended
# ("in the U.S. The Senate"), and a name says that it goes on ("the U.S. Senate").
STARTERS = frozenset("""a an and are as at be been being but by can could did do does for from had has have he her his i if in
into is it its may might no not of on or our she should so than that the their them then there these they this those to was we
were what when where which while who whom why will with would you your also after before about over under between during than
such very more most other some any each both all only own same just how however since because although according many several
another""".split())
# The commonest words of English, Russian and Ukrainian: they join sentences of any subject. The English ones are whole words,
# for "ther" is the beginning of "therapy" as well; the others are as keys(), their first four letters.
STOP = frozenset("""the and was were for with within without that this these those from are his her its their them they has have
had been being also into not but one who which whichever while whilst when whenever where wherever whereas whereby wherein after afterwards
then than there thereby therefore therein thereafter such some somewhat sometimes other others otherwise only over many most mostly more
moreover both about during would could
\u044d\u0442\u043e \u043a\u0430\u043a \u0447\u0442\u043e \u0442\u0430\u043a \u0434\u043b\u044f \u0431\u044b\u043b \u0431\u044b\u043b\u0430 \u0431\u044b\u043b\u0438 \u0431\u044b\u043b\u043e \u0435\u0433\u043e \u043e\u043d\u0430 \u043e\u043d\u0438 \u043f\u043e\u0434 \u043f\u0440\u0438 \u0431\u0435\u0437 \u043d\u0430\u0434 \u0438\u043b\u0438 \u0432\u0441\u0435 \u0432\u0441\u0451 \u0443\u0436\u0435 \u0435\u0449\u0451 \u0442\u0430\u043a\u0436
\u043a\u043e\u0442\u043e \u044f\u0432\u043b\u044f \u044d\u0442\u043e\u0442 \u044d\u0442\u0430 \u044d\u0442\u0438 \u0442\u043e\u0433\u043e \u0447\u0442\u043e\u0431 \u0431\u0443\u0432 \u0431\u0443\u043b\u0430 \u0431\u0443\u043b\u0438 \u0431\u0443\u043b\u043e \u0439\u043e\u0433\u043e \u0432\u043e\u043d\u0430 \u0432\u043e\u043d\u0438 \u043f\u0456\u0434 \u0430\u0431\u043e \u0432\u0436\u0435 \u044f\u043a\u0438\u0439 \u044f\u043a\u0430 \u044f\u043a\u0456 \u044f\u043a\u0435 \u0446\u0435\u0439 \u0449\u043e\u0431
\u043f\u0456\u0441\u043b""".split())
QUOTED = (12, 1500)  # the characters of a source's sentence that is worth showing, at least and at most
PART = 500  # and of a part of what is longer


def ends_sentence(text: str, stop: int, nxt: int) -> bool:
    """Whether the mark that ends at `stop` ends a sentence, when the word after it begins at `nxt` with a capital or a
    digit. A full stop does not end one after an initial ("George W. Bush"), after letters with dots ("the U.S. Senate",
    "5 a.m. Monday"), unless a word that often begins a sentence follows, after a shortened word ("Dr. Smith", "Fig. 2",
    "et al. (2020)"), and between a shortened word and its number ("vol. 55", "Dec. 5")."""
    if text[stop - 1] != ".":
        return True
    words = text[max(0, stop - 60):stop].split()
    word = words[-1].lstrip(OPENING) if words else ""
    bare, before = word.rstrip(".").lower(), words[-2].strip(OPENING + ")],;:") if len(words) > 1 else ""
    after = WORD.match(text, nxt)
    follows = after.group().lower() if after else ""
    if bare in NEVER_ENDS or (bare in ("al", "\u0434\u0440", "\u0456\u043d") and before.lower() in ("et", "\u0438", "\u0442\u0430")):
        return False
    if bare in COUNTED and re.search(r"\d", follows):
        return False
    if not LETTERS_WITH_DOTS.fullmatch(word):
        return True
    if len(word) == 2 and word[0].isupper() and "\u0400" <= word[0] <= "\u04ff":
        return False  # an initial of a Russian or a Ukrainian name
    if words[-1][0] in OPENING and len(word) == 2 and word[0].isupper():
        return False  # "(T. Schirmer, private communication)"
    if len(word) == 2 and (not word[0].isupper() or before.lower() in ("war", "part", "chapter", "act", "type", "phase")
                           or (before[:1].islower() and before.lower() not in STARTERS)):
        return True  # "World War I. Germany", "vitamin C. Oranges": a letter that is no initial
    return follows in STARTERS


def sentence_spans(text: str) -> list[tuple[int, int]]:
    """Where the sentences of a paragraph begin and end: a full stop, a question or an exclamation mark, with the
    citations that stand right after it, then a capital letter or a digit, in any alphabet. A point of a list is a sentence
    of its own, whatever stands before its mark."""
    points = [m.start() for m in POINT.finditer(text) if text[:m.start()].strip()]
    if points:
        return [(a + s, a + e) for a, b in zip([0, *points], [*points, len(text)]) for s, e in sentence_spans(text[a:b])]
    spans, start = [], 0
    for end in SENTENCE_END.finditer(text):
        nxt = end.end()
        while nxt < len(text) and text[nxt] in OPENING:
            nxt += 1
        if nxt < len(text) and (text[nxt].isupper() or text[nxt].isdecimal() or text[nxt] == CITED) \
                and ends_sentence(text, end.start() + 1, nxt):
            spans.append((start, end.end()))
            start = end.end()
        elif CITED in end.group() and nxt < len(text) and text[nxt].islower():  # "... state. [1] showed that ..."
            spans.append((start, text.index(CITED, end.start())))
            start = spans[-1][1]
    spans.append((start, len(text)))
    out = []
    for s, e in spans:
        while s < e and text[s].isspace():
            s += 1
        while e > s and text[e - 1].isspace():
            e -= 1
        if e > s:
            out.append((s, e))
    return out


def in_parts(text: str, start: int, end: int) -> list[tuple[int, int]]:
    """A sentence as it is; and what is too long for one, a table or a list that a file gives without its stops, in parts that
    end with a piece of it, or at least with a word, so that nothing of a source is left out in silence."""
    out = []
    while end - start > (PART if out else QUOTED[1]):
        near = text[start:start + PART]
        cut = start + (max(near.rfind(mark, PART // 2) for mark in ("; ", "\t", "| ")) + 1 or near.rfind(" ", PART // 2) + 1 or PART)
        out.append((start, cut))
        start = cut
    return [*out, (start, end)]


# A sentence of a source that itself carries a reference, in the forms that journals print one.
MONTH = r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?|Sept?(?:ember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)"
_YEAR, _NAME = r"(?:19|20)\d{2}[a-z]?", r"[A-Z\u00c0-\u00de\u0410-\u042f\u0404\u0406\u0407\u0490][\w'\u2019-]+"
_NUMBERS = r"\d{1,3}(?:\s*[,;\u2013\u2014-]\s*\d{1,3})*"
CARRIES = re.compile("|".join((
    r"(?<!\b[A-Z])\[" + _NUMBERS + r"\]",  # [12], [3, 5-7]; not F[1, 97]
    r"\((?=[^()]*\b(?!" + MONTH + r"\b)[A-Z][\w'\u2019-])[^()]*\b" + _YEAR + r"\)",  # (Seo et al., 1998); not (May 2015 to June 2019)
    r"\(refs?\.?\s*\d",  # (refs 1, 6)
    r"\b" + _NAME + r"(?:\s+et\s+al\.?|\s+(?:and|&)\s+" + _NAME + r")?,?\s*\(" + _YEAR + r"\)")))  # Seo et al. (1998)
NUMBERS = re.compile("|".join((  # what may be a reference, and as well a range of ages or the number of a formula
    r"(?<!\b[A-Za-z])\(\d{1,3}(?:\s*[,;\u2013\u2014-]\s*\d{1,3})+\)",  # (2, 3), (12-14); not F(1, 97) = 1.8
    r"\(\d{1,3}\)(?=\s*(?:[.,;:]|$))",  # (9) before a stop or a comma; not "(1) the first, (2) the second"
    # a number printed above the line comes out of a file glued to what it follows: "each day.12,13", "tissue18."
    r"(?<=[A-Za-z)\]\"\u201d])(?<!\bFig)(?<!\bFigs)(?<!\bNo)(?<!\bEq)(?<!\bTab)[.,;]" + _NUMBERS + r"(?=\s|$)",
    r"\b[a-z]{5,}" + _NUMBERS + r"(?![\w-])")))


def relays(sentence: str, marked: bool = False) -> bool:
    """Whether a sentence itself carries a reference, and so may pass on what another work found. In a source that marks its
    references otherwise (`marked`), a number in round brackets or at the end of a word is none."""
    said = sentence.replace(GAP, "")
    return REF in sentence or bool(CARRIES.search(said)) or not marked and bool(NUMBERS.search(said))


def marks(text: str) -> bool:
    """Whether a source marks its references by more than bare numbers, as most of what looks like one there tells."""
    said = text.replace(GAP, "")
    return text.count(REF) + len(CARRIES.findall(said)) > len(NUMBERS.findall(said))


# The little words that join the others, by which a language is told: of 806 pieces of 150 words in eleven languages 802 were.
LITTLE = {name: frozenset(said.split()) for name, said in {
    "en": "the of and to in is that for with as are was were be by on from this which we an it have has at not our their",
    "de": "der die und den von zu das mit sich des auf f\u00fcr ist im dem nicht ein eine als auch es an werden aus er hat dass sie nach wird bei einer um am sind noch wie einem \u00fcber so zum haben nur oder aber",
    "fr": "le de la les et des en un du une que est pour qui dans par plus pas au sur ne se ce il sont avec ou son aux cette ont ses mais comme nous vous \u00eatre",
    "es": "de la que el en y los del se las por un para con no una su al lo como m\u00e1s pero sus le ha o este s\u00ed porque esta entre cuando muy sin sobre es son",
    "it": "di e il la che in un per \u00e8 una sono con non del da si le i al dei come pi\u00f9 della nel alla gli ma anche su lo o questo se ha",
    "pt": "de a o que e do da em um para \u00e9 com n\u00e3o uma os no se na por mais as dos como mas ao ele das \u00e0 seu sua ou quando muito nos j\u00e1 tamb\u00e9m s\u00f3 pelo pela s\u00e3o",
    "nl": "de het een van en in is dat op te zijn met voor niet aan er om ook als bij door maar naar dan of uit nog worden deze wordt hebben heeft je",
    "pl": "i w na z do nie si\u0119 to jest \u017ce o jak za po przez dla od s\u0105 ale czy co lub oraz kt\u00f3ry kt\u00f3re by\u0107 mo\u017ce tym tego",
    "ru": "\u0438 \u0432 \u043d\u0435 \u043d\u0430 \u0447\u0442\u043e \u0441 \u043f\u043e \u043a\u0430\u043a \u044d\u0442\u043e \u0434\u043b\u044f \u0438\u0437 \u043a \u043e\u0442 \u043e \u0443 \u0437\u0430 \u0431\u044b \u043d\u043e \u0438\u043b\u0438 \u0435\u0441\u043b\u0438 \u043e\u043d\u0438 \u0438\u0445 \u0431\u044b\u0442\u044c \u043c\u043e\u0436\u0435\u0442 \u0442\u0430\u043a \u0436\u0435 \u0435\u0433\u043e \u0431\u044b\u043b\u0438",
    "uk": "\u0456 \u0432 \u043d\u0435 \u043d\u0430 \u0449\u043e \u0437 \u0434\u043e \u0442\u0430 \u044f\u043a \u0446\u0435 \u0434\u043b\u044f \u0432\u0456\u0434 \u0443 \u0437\u0430 \u0430\u043b\u0435 \u0430\u0431\u043e \u0432\u043e\u043d\u0438 \u0457\u0445 \u0431\u0443\u0442\u0438 \u043c\u043e\u0436\u0435 \u0442\u0430\u043a\u043e\u0436 \u0439\u043e\u0433\u043e \u0431\u0443\u043b\u0438 \u043f\u0440\u0438",
    "tr": "ve bir bu i\u00e7in ile da de \u00e7ok daha olarak gibi en kadar sonra ne olan var ya veya ama her de\u011fil",
    "id": "yang dan di dengan untuk dari ini pada tidak dalam adalah itu akan atau juga ke karena dapat oleh mereka sebuah"}.items()}


def language(text: str) -> str:
    """The language of a text, "en" or "de"; "" where its little words do not tell."""
    said = Counter(word.lower() for word in re.findall(r"[^\W\d_]+", text))
    known = {name: sum(said[word] for word in little) for name, little in LITTLE.items()}
    second, first = sorted(known, key=known.__getitem__)[-2:]
    return first if known[first] >= max(3, 0.1 * said.total()) and known[first] > 1.2 * known[second] else ""


ENDING = re.compile(r"(?:at(?:ions?|ing|e[ds]?)|ings?|ions?|ments?|ness|[eo]rs?|ed|[ei]s|ly|(?:ic)?al|ive|ic|(?<!s)s|e)$")


def key_of(word: str) -> str:
    """A word as it is compared, "" for one that says nothing: an English one without its ending, so that "lowers" and
    "lowered" are one, one of Russian or Ukrainian by its first four letters; a number stays whole, however it is written:
    1,200 and 1200, 0,5 and 0.50 and 0\u00b75."""
    word = word.lower()
    if word[:1].isdecimal():
        word = on_the_line(word.replace(",", "" if re.fullmatch(r"\d{1,3}(?:,\d{3})+", word) else "."))
        return (word.rstrip("0").rstrip(".") if "." in word else word) if word.replace(".", "").isdecimal() else word
    if len(word) < 3 or (word if word[0] < "\u0400" else word[:4]) in STOP:
        return ""
    if word[0] >= "\u0400":
        return word[:4]
    if len(word) == 4 and word[3] == "s" != word[2]:
        return word[:3]
    ending = ENDING.search(word, 4)
    return (word[:ending.start()] if ending else word)[:7]


def on_the_line(text: str) -> str:
    """A text whose numbers have their points on the line, 0.5 for 0\u00b75, each character in its place."""
    return re.sub(f"[{MIDDLE}]", ".", text)


def keys(text: str) -> set[str]:
    return {key for key in map(key_of, TOKEN.findall(text)) if key}


FIRST, FADES = 2, 12  # so many times more the first sentence of a source counts, and after how many a third of that is left (corpus.py)
KNOWN = 0.7  # so much less a word counts that all the other sources have


def scores(want: set[str], sentences: list[set[str]], common: dict[str, float] | None = None) -> list[float]:
    """How much each sentence shares with the words wanted, a shared word counting the more the fewer of the sentences
    have it: a word that every sentence of a text has tells them apart by nothing. `common`: the share of other texts that have a word, "result"
    or "particular", which counts the less for it, though it may stand only once here. The sum is the same in whatever order the words
    come, so that two sentences which share as much are equal."""
    total = len(sentences)
    seen = {k: sum(k in s for s in sentences) for k in want}
    weight = {k: math.log((total + 1) / n) * (1 - KNOWN * (common or {}).get(k, 0)) for k, n in seen.items() if n}
    return [math.fsum(weight[k] for k in want & s if k in weight) for s in sentences]


def nearness(want: set[str], sentences: list[set[str]], common: dict[str, float] | None = None) -> list[float]:
    """How near each sentence of a source is to a phrase: by the words that they share (`scores`), and the nearer the earlier it stands, for
    what others cite of a paper is said in its title and its abstract most often."""
    return [score * (1 + FIRST * math.exp(-n / FADES)) for n, score in enumerate(scores(want, sentences, common))]


def shares(want: set[str], texts: list[set[str]]) -> dict[str, float]:
    """The share of some texts that have each of the words wanted; {} if there are none."""
    return {word: sum(word in text for text in texts) / len(texts) for word in want} if texts else {}


def plainly(text: str) -> str:
    """A text in lower case without accents, so that "M\u00fcller" is found where "Muller" is written; the letters of formulas are letters."""
    return "".join(c for c in unicodedata.normalize("NFKD", text).lower() if not unicodedata.combining(c))


def short(text: str, limit: int = 300) -> str:
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    return (text[:limit].rsplit(" ", 1)[0] or text[:limit]) + "\u2026"
