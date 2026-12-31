# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Elements of XML, whatever their namespace."""

from __future__ import annotations

import html
import re
import xml.etree.ElementTree as ElementTree
from xml.sax.saxutils import escape

Element = ElementTree.Element


def parsed_xml(data: bytes) -> Element:
    """A document may have a type with named characters, such as &nbsp;, which XML alone does not know."""
    try:
        return ElementTree.fromstring(data)
    except ElementTree.ParseError:
        text = re.sub(r"<!DOCTYPE[^>\[]*(?:\[[^\]]*\])?[^>]*>", "", data.decode("utf-8", "replace"), count=1)
        return ElementTree.fromstring(re.sub(r"&([A-Za-z][A-Za-z0-9]*);", _character, text).encode("utf-8"))


def _character(named: re.Match) -> str:
    if named[1] in ("amp", "lt", "gt", "quot", "apos"):
        return named[0]
    character = html.unescape(named[0])
    return escape(character) if character != named[0] else " "


def name_of(element: Element) -> str:
    """The name of an element without its namespace, in small letters; "" of a comment."""
    return element.tag.rsplit("}", 1)[-1].lower() if isinstance(element.tag, str) else ""


def inside(element: Element, name: str) -> list[Element]:
    return [one for one in element.iter() if name_of(one) == name]


def plain(element: Element) -> str:
    return " ".join("".join(element.itertext()).split())
