# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The rules by which the code is put in order: which package may use which, and how long a function may be."""

import ast
import unittest
from pathlib import Path

from tests.support import ROOT

CODE = ROOT / "sayswhere"
# from the top down: a package uses only those that stand below it
LAYERS = (
    "__main__",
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


class ArchitectureTests(unittest.TestCase):
    def test_a_package_uses_only_those_below_it(self):
        for file, tree in modules().items():
            own = file.relative_to(CODE).with_suffix("").parts[0]
            for path in used(file, tree) if own != "__init__" else ():
                if path[0] != own and path[0] != "__version__":
                    self.assertGreater(LAYERS.index(path[0]), LAYERS.index(own), f"{file.name} uses {'.'.join(path)}")

    def test_a_package_is_used_by_what_it_shows(self):
        """`from ..references import title_in`, and not `from ..references.titles import title_in`."""
        for file, tree in modules().items():
            own = file.relative_to(CODE).parts[0]
            for path in used(file, tree) if own != "__main__.py" else ():
                self.assertTrue(len(path) == 1 or path[0] == own, f"{file.name} reaches into {'.'.join(path)}")


if __name__ == "__main__":
    unittest.main()
