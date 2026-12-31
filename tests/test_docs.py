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

from tests.test_architecture import used

ROOT = Path(__file__).resolve().parents[1]
CODE, DIAGRAMS = ROOT / "sayswhere", ROOT / "docs" / "diagrams"
EVERYWHERE = {"home", "text"}  # the diagram of the packages leaves out the arrows to these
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


def packages() -> dict[str, list[Path]]:
    """The packages of SaysWhere, and the two modules that stand alone, each with its files."""
    return {
        one.stem: sorted(one.rglob("*.py")) if one.is_dir() else [one]
        for one in sorted(CODE.iterdir())
        if one.name not in ("__init__.py", "__pycache__")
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

    def test_the_diagram_of_the_packages(self):
        """An arrow between two of them is an import, and each names what it holds."""
        diagram, arrows = self.diagrams["modules"], set()
        for name, files in packages().items():
            for file in files:
                for path in used(file, ast.parse(file.read_text(encoding="utf-8"))):
                    arrows |= {(name, path[0])} if path[0] not in (name, "__version__", *EVERYWHERE) else set()
        self.assertEqual(set(re.findall(r"^(\w+) --> (\w+)$", diagram, re.M)), arrows)
        shown = {name: said for said, name in re.findall(r'^\s*component "(.*)" as (\w+) \$own$', diagram, re.M)}
        self.assertEqual(set(shown), set(packages()))
        for name, said in shown.items():
            inside = (CODE / name).iterdir() if (CODE / name).is_dir() else ()
            modules = {one.stem for one in inside if one.suffix == ".py" or one.is_dir()} - {"__init__", "__pycache__"}
            listed = said.split("----")[1] if "----" in said else ""
            self.assertEqual(set(re.findall(r"\w+", listed.replace("\\n", " "))), modules, name)

    def test_what_is_named_is_there(self):
        """package.name is a class or a function of this package; ""name"" and the name of a kept file are words of the
        code."""
        code = {
            name: "\n".join(file.read_text(encoding="utf-8") for file in files) for name, files in packages().items()
        }
        for name, said in {**self.diagrams, "architecture.md": self.text}.items():
            for package, what in re.findall(r"\b(" + "|".join(code) + r")\.(?!json|html|svg|py)(\w+)", said):
                there = re.search(rf"^(?:class|def) {what}\b", code[package], re.M)
                self.assertTrue(there, f"{name}: {package}.{what}")
            for word in re.findall(r'""([a-z-]+)""|\b([a-z]+\.jsonl?)\b', said):
                self.assertTrue(any(f'"{"".join(word)}"' in text for text in code.values()), f"{name}: {word}")

    def test_links_lead_to_files(self):
        for file in (ROOT / "README.md", ROOT / "CONTRIBUTING.md", ROOT / "docs" / "architecture.md"):
            for link in re.findall(r"\]\(([^)#:]+)\)", file.read_text(encoding="utf-8")):
                self.assertTrue((file.parent / link).is_file(), f"{file.name}: {link}")
