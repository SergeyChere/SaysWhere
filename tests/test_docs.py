# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""docs/architecture.md and its diagrams say what the code does: a picture is drawn from the source beside it, an arrow between
two modules is an import, and what they name is there. No PlantUML is needed; instant."""

import ast
import base64
import re
import unittest
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CODE, DIAGRAMS = ROOT / "sayswhere", ROOT / "docs" / "diagrams"
EVERYWHERE = {"home", "sentences"}  # the diagram of the modules leaves out the arrows to these
ITS_LETTERS = str.maketrans(
    "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz-_",
    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/",
)


def drawn_from(picture: str) -> str:
    """The source that PlantUML writes into a picture that it draws."""
    said = re.search(r"(?:plantuml-src |SRC=\[)([\w-]+)", picture)[1]
    return zlib.decompress(base64.b64decode((said + "0" * (-len(said) % 4)).translate(ITS_LETTERS)), -15).decode(
        "utf-8"
    )


def imports(module: Path) -> set[str]:
    """The modules of SaysWhere that one of them uses."""
    nodes = [
        node
        for node in ast.walk(ast.parse(module.read_text(encoding="utf-8")))
        if isinstance(node, ast.ImportFrom) and node.level == 1
    ]
    return {
        name
        for node in nodes
        for name in ([node.module] if node.module else [one.name for one in node.names])
        if (CODE / f"{name}.py").is_file()
    }


class DocsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = (ROOT / "docs" / "architecture.md").read_text(encoding="utf-8")
        cls.diagrams = {file.stem: file.read_text(encoding="utf-8") for file in sorted(DIAGRAMS.glob("*.puml"))}

    def test_every_picture_is_drawn_from_its_source(self):
        self.assertEqual({name.stem for name in DIAGRAMS.glob("*.svg")}, set(self.diagrams))
        for name, source in self.diagrams.items():
            lines = drawn_from((DIAGRAMS / f"{name}.svg").read_text(encoding="utf-8")).strip().split("\n")
            self.assertEqual(
                lines, source.strip().split("\n")[1:-1], f"draw it anew: plantuml -tsvg docs/diagrams/{name}.puml"
            )
            self.assertIn(f"](diagrams/{name}.svg)", self.text)

    def test_an_arrow_between_modules_is_an_import(self):
        arrows = set(re.findall(r"^(\w+) --> (\w+)$", self.diagrams["modules"], re.M))
        modules = {file.stem: imports(file) for file in CODE.glob("*.py") if file.stem != "__init__"}
        self.assertEqual(arrows, {(one, other) for one, used in modules.items() for other in used - EVERYWHERE})
        self.assertEqual(set(re.findall(r" as (\w+) \$own$", self.diagrams["modules"], re.M)), set(modules))

    def test_what_is_named_is_there(self):
        """module.name is a class or a function of this module, or a file; ""name"" and the name of a kept file are
        words of the code."""
        code = {file.stem: file.read_text(encoding="utf-8") for file in CODE.glob("*.py")}
        for name, said in {**self.diagrams, "architecture.md": self.text}.items():
            for module, what in re.findall(r"\b(" + "|".join(code) + r")\.(?!json)(\w+)", said):
                self.assertTrue(
                    (CODE / f"{module}.{what}").is_file() or re.search(rf"^(?:class|def) {what}\b", code[module], re.M),
                    f"{name}: {module}.{what}",
                )
            for word in re.findall(r'""([a-z-]+)""|\b([a-z]+\.jsonl?)\b', said):
                self.assertTrue(any(f'"{"".join(word)}"' in text for text in code.values()), f"{name}: {word}")

    def test_links_lead_to_files(self):
        for file in (ROOT / "README.md", ROOT / "CONTRIBUTING.md", ROOT / "docs" / "architecture.md"):
            for link in re.findall(r"\]\(([^)#:]+)\)", file.read_text(encoding="utf-8")):
                self.assertTrue((file.parent / link).is_file(), f"{file.name}: {link}")
