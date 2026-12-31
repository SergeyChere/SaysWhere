# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""No pattern of the program may try for ever: some can cut a text in so many ways that thirty letters take days."""

import ast
import importlib
import re
import time
import unittest
from pathlib import Path

import sayswhere

PIECES = (
    "A",
    "a",
    "1",
    "A ",
    "a ",
    "1 ",
    ". ",
    ", ",
    "A.",
    "A. ",
    "a, ",
    "1-",
    "1, ",
    "Aa ",
    "Aa, ",
    "Aa A. ",
    "Aa and ",
    "of ",
    "(",
    "[",
    "\t",
    "\u201c",
    "-",
    "/",
    "J. ",
    "et al. ",
    "2001 ",
)


def patterns():
    """Every pattern: those that a module keeps by a name, alone or among others, and those that stand where they are
    used."""
    root = Path(sayswhere.__file__).parent
    for file in sorted(root.rglob("*.py")):
        module = ".".join(["sayswhere", *file.relative_to(root).with_suffix("").parts])
        if file.stem not in ("__main__", "__init__"):
            for name, value in vars(importlib.import_module(module)).items():
                for found in (
                    value.values()
                    if isinstance(value, dict)
                    else value
                    if isinstance(value, (tuple, list))
                    else (value,)
                ):
                    if isinstance(found, re.Pattern) and isinstance(found.pattern, str):
                        yield f"{file.stem}.{name}", found
            for node in ast.walk(ast.parse(file.read_text(encoding="utf-8"))):
                if (
                    isinstance(node, ast.Call)
                    and isinstance(node.func, ast.Attribute)
                    and getattr(node.func.value, "id", "") == "re"
                    and node.args
                    and isinstance(getattr(node.args[0], "value", None), str)
                ):
                    yield f"{file.stem}:{node.lineno}", re.compile(node.args[0].value)


class PatternTests(unittest.TestCase):
    def test_none_tries_for_ever(self):
        """26 pieces in a row, and an end that does not fit: a careless pattern takes seconds for it, and twice as long
        for each more."""
        for name, pattern in patterns():
            for text in (f"{lead}{piece * 26}{end}" for piece in PIECES for lead, end in (("", "!"), (", ", " 5 a"))):
                started = time.perf_counter()
                pattern.search(text)
                self.assertLess(time.perf_counter() - started, 1, (name, text))


if __name__ == "__main__":
    unittest.main()
