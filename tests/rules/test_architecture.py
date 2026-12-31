# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The rules by which the code is put in order: which package may use which, and how long a function may be."""

import ast
import unittest
from collections.abc import Iterator
from pathlib import Path

from tests.support import ROOT

CODE = ROOT / "sayswhere"
# from the top down: a package uses only those that stand below it
LAYERS = (
    "__main__",
    "api",
    "window",
    "commands",
    "review",
    "sources",
    "catalogues",
    "manuscript",
    "references",
    "net",
    "files",
    "text",
    "home",
)
WITHIN = {  # the same for the parts of a package
    "catalogues": ("judging", "services"),
    "manuscript": ("citing", "patterns"),
    "references": ("telling", "comparing", "reading"),
}
LONGEST = 30  # lines of a function, its docstring left out


def modules() -> dict[Path, ast.Module]:
    return {file: ast.parse(file.read_text(encoding="utf-8")) for file in sorted(CODE.rglob("*.py"))}


def used(file: Path, tree: ast.Module) -> list[tuple[str, ...]]:
    """The modules and packages of SaysWhere that a module imports from, each as its path from the root."""
    here, out = file.relative_to(CODE).parts[:-1], []
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.level:
            path = (*here[: len(here) - node.level + 1], *(node.module.split(".") if node.module else ()))
            out += [path] if path else [(one.name,) for one in node.names]
    return out


def functions(tree: ast.Module) -> Iterator[tuple[str, int]]:
    """Each with the number of its lines."""
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            first = node.body[0]
            said = first.end_lineno - first.lineno + 1 if ast.get_docstring(node, clean=False) is not None else 0
            yield node.name, node.end_lineno - node.lineno + 1 - said


class ArchitectureTests(unittest.TestCase):
    def test_a_package_uses_only_those_below_it(self):
        for file, tree in modules().items():
            own = file.relative_to(CODE).with_suffix("").parts[0]
            for path in used(file, tree) if own != "__init__" else ():
                if path[0] != own and path[0] != "__version__":
                    self.assertGreater(LAYERS.index(path[0]), LAYERS.index(own), f"{file.name} uses {'.'.join(path)}")

    def test_so_do_the_parts_of_a_package(self):
        for file, tree in modules().items():
            package, part, *_ = (*file.relative_to(CODE).with_suffix("").parts, "")
            order = WITHIN.get(package, ())
            for path in used(file, tree) if part in order else ():
                if path[0] == package and len(path) > 1 and path[1] in order and path[1] != part:
                    self.assertGreater(order.index(path[1]), order.index(part), f"{file.name} uses {'.'.join(path)}")

    def test_a_package_is_used_by_what_it_shows(self):
        """`from ..references import title_in`, and not `from ..references.titles import title_in`."""
        for file, tree in modules().items():
            own = file.relative_to(CODE).parts[0]
            for path in used(file, tree) if own != "__main__.py" else ():
                self.assertTrue(len(path) == 1 or path[0] == own, f"{file.name} reaches into {'.'.join(path)}")

    def test_a_function_is_short(self):
        """What it does can be said in its name. How many ways lead through it is checked by ruff (pyproject.toml)."""
        for file, tree in modules().items():
            for name, lines in functions(tree):
                self.assertLessEqual(lines, LONGEST, f"{name} in {file.relative_to(CODE)}")


if __name__ == "__main__":
    unittest.main()
