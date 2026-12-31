# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The formulas of a paper in XML."""

from __future__ import annotations

import re

from ..web import NO_LINE, in_a_line, typed
from .elements import Element, name_of

BETWEEN = {"msup": "^", "msub": "_", "mfrac": "/"}  # what stands between two parts of a formula in one line
UNSEEN = dict.fromkeys((0x2061, 0x2062, 0x2063))  # the signs of MathML that nobody sees


def formula(element: Element) -> str:
    """A formula, if it is short: as its author typed it, or as MathML has it, or in plain letters."""
    inside = {name_of(child): child for child in reversed(list(element.iter()))}
    if "tex-math" in inside:
        said = "".join(inside["tex-math"].itertext())
        said = said.split("\\begin{document}")[-1].split("\\end{document}")[0]
        return typed(re.sub(r"\\[()\[\]]", " ", said))
    return in_a_line(mathml(inside["math"]) if "math" in inside else "".join(element.itertext()))


def mathml(element: Element) -> str:
    """A formula of MathML as a person would type it; NO_LINE for a part of it that no line holds."""
    name = name_of(element)
    if name in ("mi", "mn", "mo", "mtext", "ms"):
        said = " ".join("".join(element.itertext()).translate(UNSEEN).split())
        return f" {said} " if len(said) > 1 and said.isalpha() else said
    inside = [mathml(child) for child in element if name_of(child) not in ("annotation", "annotation-xml")]
    if name in BETWEEN and len(inside) == 2:
        return BETWEEN[name].join(map(_in_brackets, inside))
    if name == "msqrt":
        return f"\u221a({''.join(inside)})"
    if name in ("math", "mrow", "mstyle", "mpadded", "semantics"):
        return "".join(inside)
    return " " if name == "mspace" else NO_LINE


def _in_brackets(part: str) -> str:
    part = part.strip()
    return part if re.fullmatch(r"[-\u2212]?\w+|\(.*\)|\S", part) else f"({part})"
