# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""What stands behind a list of references, by its name: sections, figures, tables and appendices."""

from __future__ import annotations

import re

from .reading import CELLS

# the names of sections, one a line, by their language; WORDS stands for a few more words
_NAMES = {
    "en": r"""
        acknowledge?ments?(?: and WORDS)?
        (?:about the |corresponding |credit )?authors?['’]?s?['’]?(?: and contributors?['’]?)?(?: contributions?)?
        authors?['’]?s?['’]?(?: (?:information|details|notes?|affiliations?|addresses|biograph(?:y|ies)|disclosures?))
        (?:authorship |credit authorship )?contributions?(?: statement| WORDS)?
        contribut(?:ors?|orship)(?: statement)?
        biograph(?:y|ies)
        affiliations?
        (?:present |current )?address(?:es)?(?: for WORDS)?
        (?:sources? of |study |role of the )?funding(?: \w+)?
        (?:financial |grant )?support
        financial disclosures?
        (?:declarations? of |potential )?(?:competing|conflicting|conflicts? of) (?:financial )?interests?(?: \w+)?
        (?:declarations?|disclosures?)(?: of WORDS| statements?)?
        (?:data|code|software)(?:,? and (?:data|code|materials?|software))* (?:availability|sharing|access)(?: \w+)?
        availability(?: of WORDS)?
        ethic(?:s|al)(?: WORDS)?
        (?:informed )?consent(?: WORDS)?
        institutional review board(?: WORDS)?
        (?:(?:online|star|supplementary|supplemental|extended|key|additional) )?methods?(?: and materials?| summary)?
        (?:materials?|patients|subjects|participants|data)(?:,? and |, )methods?
        experimental (?:section|procedures?)
        (?:supporting|supplementa(?:ry|l)|additional|further) (?:information|materials?|data|files?|text)(?: \w+)?
        extended data(?: \w+)?
        list of WORDS
        abbreviations(?: used)?
        nomenclature
        glossary
        captions?
        keywords
        correspondence(?: to| and WORDS)?
        e-?mails?
        orcid(?: ids?)?
        peer review(?: WORDS)?
        publisher['’]s note
        reprints?(?: and permissions?)?
        highlights
        graphical abstract
        key ?points
        transparency
        provenance(?: WORDS)?
    """,
    "ru": r"""
        благодарност[ьи]
        вклад автор(?:а|ов)
        (?:источники? )?финансировани[ея]
        конфликты? интересов
        (?:сведения|информация) об авторах
        об авторах
        для корреспонденции
        (?:материалы и )?метод(?:ы|ика)
        подписи к рисункам
        (?:список )?сокращени[йя]
        доступность данных
        соблюдение этических (?:норм|стандартов)
        этическ(?:ая|ие) \w+
        поступила(?: WORDS)?
    """,
    "uk": r"""
        подяк[аи]
        внесок автор(?:а|ів)
        (?:джерел[ао] )?фінансування
        конфлікт інтересів
        (?:відомості|інформація|дані) про авторів
        про авторів
        для листування
        (?:матеріали (?:і|та) )?методи
        підписи до рисунків
        (?:список )?скорочен(?:ня|ь)
        доступність даних
        надійшла(?: WORDS)?
    """,
    "de": r"""
        danksagung(?:en)?
        (?:interessenkonflikte?|finanzierung|anhang|abkürzungen|korrespondenz(?:adresse)?)
    """,
    "fr": r"""
        remerciements
        (?:financement|annexes?|abréviations|correspondance)
        conflits? d['’]intérêts?
    """,
    "es, pt, it, pl": r"""
        agradecimientos|agradecimentos|ringraziamenti|podziękowania
        financiación|financiamiento|financiamento|finanziament[io]|finansowanie
        conflictos? de inter[eé]s(?:es)?|conflitos? de interesses?|conflitt[io] di interess[ei]|konflikt interesów
        anexos?|apéndices?|apêndices?|appendice|aneks
        contribuci[oó]n de los autores|contribuições dos autores|wkład autorów
    """,
}
_NAMED = "|".join(
    line.strip().replace("WORDS", r"[\w ,]{3,40}")
    for names in _NAMES.values()
    for line in names.splitlines()
    if line.strip()
)
# a heading, or a paragraph that begins with one, "Funding. None."; and the days of a paper, "Received 3 May"
SECTION = re.compile(
    r"^\s{0,3}(?:#{1,6}\s*)?[\s*_†‡§¶∗]{0,4}(?:(?:\d{1,2}|[IVX]{1,5}|[A-H])[.)]?\s+)?"
    rf"(?:{_NAMED})\s*(?:\*\*|__)?\s*(?:$|[:.–—-])"
    r"|^\W{0,3}(?:received|accepted|submitted|revised|published)(?: online)?:?\s+\d|^\W*\d{4}-\d\d-\d\d\W*$",
    re.I,
)
LEGEND = re.compile(
    r"^\s*(?:(?:supplementary |supporting |extended data |online )?"
    r"(?:fig(?:ure)?s?|tables?|appendi(?:x|ces)|supplement\w*|legends?)\b"
    r"|S\d{1,2}\s+(?:appendix|data|fig|file|movie|protocol|table|text|video)\b|(?:box|scheme|plate|listing)\s+\d"
    r"|рисун(?:ок|ки)\b|рис\.|табл(?:иц[аыі]|\.)|таблиц[яі]|приложени[ея]\b|додат(?:ок|ки)\b)",
    re.I,
)
# where an author works, with the mark by which he is known above: "2 Ponds and Lakes, University of the Bay"
AFFILIATION = re.compile(
    r"\W*(?:[\da-z]\W?\s+(?:[\w'’-]+,?\s+){0,9}?)?(?:department|dept|institut\w*|universit\w+|faculty|school|hospital"
    r"|division|laborator\w+|cent(?:er|re)|кафедра|институт|университет|факультет|інститут|університет)\b",
    re.I,
)
MAIL = re.compile(r"\S@\S+\.\w|\be-?mail:", re.I)


def is_outside(line: str) -> bool:
    """Whether a line begins as no entry does: with the name of a section or a figure; or it has somebody's e-mail
    address, or the cells of a table."""
    return bool(SECTION.match(line) or LEGEND.match(line) or MAIL.search(line)) or line.count(CELLS) > 1
