# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 SergeyChere
"""The texts that the window can show, read out of the code. What stands in the place of {0}, {1} is not known here."""

from __future__ import annotations

import ast
import json
import re
from collections.abc import Iterator
from pathlib import Path

from sayswhere.window.handler import PAGE
from tests.support import ROOT

SCRIPTS = sorted((PAGE / "scripts").glob("*.js"))
CODE = ROOT / "sayswhere"
REFUSING = [CODE / name for name in ("files", "review", "window")]  # what is raised here is told in the window
COMMENT = re.compile(r"^\s*(?://|/?\*).*$|(?<=\s)// .*$", re.M)
LITERAL = re.compile(r'"(?:[^"\\\n]|\\.)*"')


def _template(script: str, at: int) -> str:
    """The one that begins at `at`, behind its first backtick."""
    said, n = "", 0
    while script[at] != "`":
        if script.startswith("${", at):
            said, n, at = f"{said}{{{n}}}", n + 1, _closing(script, at + 2)
        else:
            said, at = said + script[at], at + 1
    return re.sub(r"\s+", " ", re.sub(r"\\u(\w{4})", lambda one: chr(int(one[1], 16)), said))


def _closing(script: str, at: int) -> int:
    depth = 1
    while depth:
        depth += {"{": 1, "}": -1}.get(script[at], 0)
        at += 1
    return at


def templates() -> set[str]:
    """t`${n} answered` as "{0} answered"."""
    scripts = [COMMENT.sub("", one.read_text(encoding="utf-8")) for one in SCRIPTS]
    return {_template(script, one.end()) for script in scripts for one in re.finditer(r"(?<![\w$])t`", script)}


def literals() -> set[str]:
    """Everything between quotes, whether a person sees it or not; "a" + "b" is one."""
    scripts = [re.sub(r'"\s*\+\s*"', "", COMMENT.sub("", one.read_text(encoding="utf-8"))) for one in SCRIPTS]
    return {json.loads(one) for script in scripts for one in LITERAL.findall(script)}


def _first_words(call: ast.Call) -> Iterator[str]:
    if call.args and isinstance(call.args[0], ast.Constant) and isinstance(call.args[0].value, str):
        yield call.args[0].value


def _in(file: Path) -> Iterator[str]:
    tree = ast.parse(file.read_text(encoding="utf-8"))
    is_told = any(folder in file.parents for folder in REFUSING)
    for one in ast.walk(tree):
        if isinstance(one, ast.Call) and getattr(one.func, "id", "") in ("Worded", "Refusal"):
            yield from _first_words(one)
        if is_told and isinstance(one, ast.Raise) and isinstance(one.exc, ast.Call):
            yield from _first_words(one.exc)


def of_the_program() -> set[str]:
    """What Python says: every `Worded`, and why something is refused."""
    return {said for file in CODE.rglob("*.py") for said in _in(file)}
