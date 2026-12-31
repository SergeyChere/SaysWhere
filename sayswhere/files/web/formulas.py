# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Formulas of LaTeX and MathML, as a person would type them."""

from __future__ import annotations

import re

from ...text import GAP

# what stands for a formula that is longer than TYPED characters, or has no plain way to be typed
FORMULA = GAP + "\u2026" + GAP
TYPED = 40
SIGNS = {
    "leq": "\u2264",
    "le": "\u2264",
    "leqslant": "\u2264",
    "geq": "\u2265",
    "ge": "\u2265",
    "geqslant": "\u2265",
    "neq": "\u2260",
    "ne": "\u2260",
    "approx": "\u2248",
    "times": "\u00d7",
    "cdot": "\u00b7",
    "pm": "\u00b1",
    "sim": "\u223c",
    "to": "\u2192",
    "rightarrow": "\u2192",
    "infty": "\u221e",
    "in": "\u2208",
    "ldots": "\u2026",
    "dots": "\u2026",
    "cdots": "\u2026",
    "alpha": "α",
    "beta": "β",
    "gamma": "γ",
    "delta": "δ",
    "epsilon": "ε",
    "varepsilon": "ε",
    "lambda": "λ",
    "mu": "μ",
    "pi": "π",
    "rho": "ρ",
    "sigma": "σ",
    "tau": "τ",
    "chi": "χ",
    "omega": "ω",
    "theta": "θ",
    "phi": "φ",
    "varphi": "φ",
    "Delta": "Δ",
    "Omega": "Ω",
    "Theta": "Θ",
    "degree": "\u00b0",
    "circ": "\u00b0",
    "sqrt": "\u221a",
    "sum": "\u2211",
    "prod": "\u220f",
    "int": "\u222b",
}
FUNCTIONS = {"log", "ln", "exp", "min", "max", "sin", "cos", "tan", "Pr", "mod"}
STYLES = re.compile(
    r"\\(?:(?:display|text|script)style\b|(?:left|right|big[lr]?|Big[lr]?)(?![A-Za-z])|(?:quad|qquad)\b|[,;:! ])"
)
FONTS = re.compile(
    r"\\(?:math(?:rm|bf|it|sf|tt|cal|bb|frak|scr)|text(?:rm|it|bf)?|operatorname\*?|mbox|boldsymbol|bm)"
    r"\s*\{([^{}]*)\}"
)
AROUND_SIGNS = re.compile(r"\s*([=<>+\u2260\u2264\u2265\u2248\u223c\u00d7\u00b1/^_-])\s*|(?<=[(\[])\s+|\s+(?=[)\],])")
NO_LINE = "\0"  # in place of a part that no line holds


def typed(tex: str) -> str:
    """A short formula of LaTeX: "0.5n", "n^2", "p\u22640.05", with a gap on either side; FORMULA for another."""
    tex = FONTS.sub(r"\1", STYLES.sub(" ", tex))
    tex = re.sub(r"([_^])\s*\{\s*(-?\w+)\s*\}", r"\1\2", tex)
    tex = re.sub(r"\\[tdc]?frac\s*\{([^{}]*)\}\s*\{([^{}]*)\}", r"\1/\2", tex)
    tex = re.sub(r"\\([A-Za-z]+)", _command, tex)
    tex = tex.replace("\\%", "%").replace("\\{", "(").replace("\\}", ")")
    tex = re.sub(r"[{}$]|~", " ", re.sub(r"([_^])\{([^{}]*)\}", r"\1(\2)", tex))
    return in_a_line(tex.replace("^(\u00b0)", "\u00b0").replace("^\u00b0", "\u00b0"))


def _command(m: re.Match) -> str:
    return SIGNS.get(m[1]) or (f" {m[1]} " if m[1] in FUNCTIONS else NO_LINE)


def in_a_line(said: str) -> str:
    """A formula that was typed, its spaces put right, with a gap on either side; FORMULA for one that is long, or has a
    part that no line holds."""
    said = AROUND_SIGNS.sub(r"\1", " ".join(said.split()))
    return GAP + said + GAP if 0 < len(said) <= TYPED and not re.search(r"[\\\0&]", said) else FORMULA
