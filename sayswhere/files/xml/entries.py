# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 SergeyChere
"""The list of references of a paper in XML."""

from __future__ import annotations

import re

from .elements import Element, inside, name_of, parsed_xml, plain


def listed(xml: bytes) -> list[dict]:
    """Each reference as a record of its work, as far as its parts are marked; "said", its words; and "cut", whether it
    is marked that there are more authors. What is not marked has to be read out of the words."""
    lists = [one for one in parsed_xml(xml).iter() if name_of(one) in ("ref-list", "listbibl")]
    readers = {"ref": Jats, "biblstruct": Tei}
    records = [readers[name_of(one)](one).record() for place in lists for one in place if name_of(one) in readers]
    return [record for record in records if record["said"]]


class Entry:
    """A reference; what its format calls the parts is known to the classes for each."""

    def __init__(self, element: Element):
        self.element = element

    def titles(self) -> tuple[str, str]:
        """The title of the work, and the journal or the book in which it stands."""
        raise NotImplementedError

    def people(self) -> list[str]:
        """Each as "Family, Given"."""
        raise NotImplementedError

    def place(self) -> tuple[str, str, str]:
        """The year, the volume and the pages."""
        raise NotImplementedError

    def numbers(self) -> dict[str, str]:
        raise NotImplementedError

    def words(self) -> str:
        """The reference as it is printed, if the file has it so."""
        raise NotImplementedError

    def record(self) -> dict:
        (title, journal), (year, volume, pages), numbers = self.titles(), self.place(), self.numbers()
        known = {
            "title": title.rstrip(" ."),
            "people": [*dict.fromkeys(filter(None, self.people()))],
            "year": int(year[:4]) if year[:4].isdecimal() else None,
            "journal": journal.rstrip(" ."),
            "volume": volume,
            "pages": pages,
            "ids": {kind: numbers[kind] for kind in ("doi", "pmid", "pmcid", "arxiv") if numbers.get(kind)},
        }
        return {**known, "said": self.words() or _written(known), "cut": bool(inside(self.element, "etal"))}

    def _said(self, *names: str) -> str:
        """The words of the first of these parts that has any."""
        return next((text for name in names for one in inside(self.element, name) if (text := plain(one))), "")

    @staticmethod
    def _signed(who: Element, *parts: str) -> str:
        return ", ".join(filter(None, (" ".join(map(plain, inside(who, part))) for part in parts)))


class Jats(Entry):
    def titles(self) -> tuple[str, str]:
        title, source = self._said("article-title", "chapter-title"), self._said("source")
        return (title, source) if title else (source, "")  # a book

    def people(self) -> list[str]:
        groups = [one for one in inside(self.element, "person-group") if one.get("person-group-type") == "editor"]
        editors = {who for group in groups for who in group.iter()}
        names = [who for who in self.element.iter() if name_of(who) in ("name", "string-name") and who not in editors]
        return [self._signed(who, "surname", "given-names") for who in names]

    def place(self) -> tuple[str, str, str]:
        pages = "-".join(filter(None, (self._said("fpage", "elocation-id"), self._said("lpage"))))
        return self._said("year"), self._said("volume"), pages

    def numbers(self) -> dict[str, str]:
        return {one.get("pub-id-type", ""): plain(one) for one in inside(self.element, "pub-id")}

    def words(self) -> str:
        return self._said("mixed-citation", "citation", "nlm-citation")


class Tei(Entry):
    def titles(self) -> tuple[str, str]:
        # of the article, the book ("m") or the journal
        levels = {one.get("level", ""): plain(one) for one in reversed(inside(self.element, "title"))}
        title = next((levels[level] for level in ("a", "m", "") if levels.get(level)), "")
        return title, next((levels[level] for level in ("j", "m") if levels.get(level, title) != title), "")

    def people(self) -> list[str]:
        return [self._signed(who, "surname", "forename") for who in inside(self.element, "persname")]

    def place(self) -> tuple[str, str, str]:
        scope = {
            one.get("unit", ""): one.get("from") or plain(one) for one in reversed(inside(self.element, "biblscope"))
        }
        year = next((one.get("when", "") for one in inside(self.element, "date") if one.get("when")), "")
        return year, scope.get("volume", ""), scope.get("page", "")

    def numbers(self) -> dict[str, str]:
        return {one.get("type", "").lower(): plain(one) for one in inside(self.element, "idno")}

    def words(self) -> str:
        notes = (one for one in inside(self.element, "note") if one.get("type") == "raw_reference")
        return plain(first) if (first := next(notes, None)) is not None else ""


def _written(record: dict) -> str:
    """A record as a reference is written: "Smith J, Lee B. Title. Journal. 2010;12:3-9"."""
    people = []
    for family, _, given in (who.partition(", ") for who in record["people"]):
        initials = "".join(name[0] for name in re.findall(r"[^\W\d_]+", given))
        people.append(f"{family} {initials}".strip())
    volume, pages = f";{record['volume']}" if record["volume"] else "", f":{record['pages']}" if record["pages"] else ""
    parts = ", ".join(people), record["title"], record["journal"], f"{record['year'] or ''}{volume}{pages}"
    return " ".join(f"{part}." for part in parts if part)
