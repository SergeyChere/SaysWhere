# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Titles, names and abstracts as the services have them, without what is left in them of a file."""

from __future__ import annotations

import html
import re

from ...files import raised
from ...references import LOST, PARTICLES
from ...text import GAP

# "(Revised 2nd Edition)", "(Student Abstract)", "Boats / by Ann Roe"; not "of spin 1 / 2 particles"
PRINT = re.compile(
    r"\s*[\[(][^()\[\]]*\b(?:editions?|ed|vol(?:ume)?|abstract|reprint|paperback|hardcover|revised"
    r"|translated)\b[^()\[\]]*[\])]\s*$|\s+/\s+(?!\d)[^/]{3,80}$",
    re.I,
)
# "Chapter 7. Proof complexity", "7. Proof complexity", as Crossref has the titles of chapters
PART = re.compile(r"^(?:(?:chapter|section|part|kapitel|chapitre|глава)\s+[\dIVXLC]+\W+|\d{1,2}\.\s+)(?=\w)", re.I)
IN_LATEX = "log ln exp sin cos tan max min sup inf lim dim ker det deg mod gcd"  # words that a title may have
OF_SIGNS = {
    **dict(
        zip(
            "alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu nu xi omicron pi rho".split(),
            map(chr, range(0x3B1, 0x3C2)),
        )
    ),
    **dict(zip("sigma tau upsilon phi chi psi omega".split(), map(chr, range(0x3C3, 0x3CA)))),
    "ell": "\u2113",
    "infty": "\u221e",
}
SIGNS = re.compile(rf"\\(?:var|up)?({'|'.join(OF_SIGNS)})(?![a-z])", re.I)  # "\gamma" and "\upgamma" are one letter
# of LaTeX, and names of HTML that nobody knows, "&thinspace;"
LEFT_OVER = re.compile(
    rf"\\(?=(?:{IN_LATEX.replace(' ', '|')})(?![a-z]))|\\[a-zA-Z]+|\\[,;:! ()\[\]]|[${{}}]|&[a-zA-Z]{{2,10}};", re.I
)
FORMULA = re.compile(r"\$\$?([^$]+)\$\$?")
EASTERN = re.compile(r"\s*[\u2e80-\u9fff\uac00-\ud7af]+")  # Chinese, Japanese or Korean letters
RAISED = re.compile(r"<((?:jats:)?sup)\b[^>]*>([^<]*)</\1>")


def without_tags(text: str) -> str:
    """An abstract as a service gives it, with tags of HTML or JATS, as paragraphs."""
    text = re.sub(r"<(?:jats:)?(?:title|h\d)>\s*Abstract\s*</[^>]+>", "", text, flags=re.I)
    text = re.sub(r"</?(?:jats:)?(?:p|title|sec|h\d)\b[^>]*>", "\n\n", text)
    text = re.sub(r"<[^>]+>", "", RAISED.sub(_raised, text))
    return "\n\n".join(" ".join(html.unescape(part).split()) for part in text.split("\n\n") if part.strip())


def _raised(found: re.Match) -> str:
    """A power as a power, and the number of a note as it is."""
    before = found.string[max(0, found.start() - 60) : found.start()]
    mark = raised(before, found[2].strip())
    return GAP + mark + GAP if mark.startswith("^") else found[2]


def with_lost_letters(name: str) -> str:
    """A name in which a space that is none marks where the publisher's file has lost a letter, "Mu oz" for "Muñoz";
    such a space is right in "van der Berg"."""
    return re.sub(r"([^\W\d_]+)\u00a0(?=[a-z])", lambda m: m[0] if m[1].lower() in PARTICLES else m[1] + LOST, name)


def in_one_script(name: str) -> str:
    """A name without the Chinese, Japanese or Korean letters that stand beside the Latin ones, "LU \u8def, Xingqiang
    \u5174\u5f3a"."""
    latin = EASTERN.sub("", name)
    return latin if re.search(r"[A-Za-z]{2}", latin) else name


def in_words(title: str) -> str:
    """The title of a record without the marks of HTML, MathML or LaTeX that are left in it, also those that were
    escaped twice: "&lt;title&gt;Ponds&lt;/title&gt;", "$\\mathcal{O}$-boats"."""
    while (plain := html.unescape(title)) != title:
        title = plain
    title = re.sub(r"</?[a-zA-Z][^<>]*>", " ", re.sub(r"</?(?:\w+:)?su[bp]\b[^<>]*>", "", title))
    title = SIGNS.sub(_sign, title)
    if "\\" in title or "$" in title:
        title = re.sub(r"(?<=\w)[_^]\{?(?=[\w\\])", "", title)  # "u_t"
    return " ".join(LEFT_OVER.sub(" ", _without_doubles(title)).split())


def _sign(found: re.Match) -> str:
    letter = OF_SIGNS[found[1].lower()]
    return letter.upper() if found[1][0].isupper() else letter


def _without_doubles(title: str) -> str:
    """Springer has a formula twice, "$$pp$$ pp": the one with the marks goes."""
    for found in reversed([*FORMULA.finditer(title)]):
        before, behind = title[: found.start()], title[found.end() :]
        said = r"[\W_]*".join(re.escape(letter) for letter in LEFT_OVER.sub(" ", found[1]) if letter.isalnum())
        if said and (re.match(rf"[\W_]*{said}(?!\w)", behind) or re.search(rf"(?<!\w){said}[\W_]*$", before)):
            title = f"{before} {behind}"
    return title
