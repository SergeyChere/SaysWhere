# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The documents say what is there: each has the same form and is one click from the README, a link leads somewhere, a
picture is drawn from the source beside it, and what is named is in the code. No PlantUML is needed; instant."""

import ast
import base64
import re
import unittest
import zlib
from pathlib import Path

from sayswhere.catalogues.services.addresses import Addresses
from tests.rules.test_architecture import CODE, used
from tests.support import ROOT

DIAGRAMS = ROOT / "docs" / "diagrams"
README = ROOT / "README.md"
DOCUMENTS = sorted([*(ROOT / "docs").glob("*.md"), *(one for one in ROOT.glob("*.md") if one != README)])
EVERYWHERE = {"home", "text"}  # the diagram of the packages leaves out the arrows to these
ITS_LETTERS = str.maketrans(
    "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz-_",
    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/",
)
FORM = re.compile(  # of every document but the README
    r"\[SaysWhere\]\((?:\.\./)?README\.md\) \u203a (?P<title>[^\n]+)\n\n# (?P=title)\n\n> \*\*For\*\* .+?\.\n"
    r">\n> \*\*Answers\*\* .+?\n\n## In short\n\n- .+\n## Next\n\n(?:- \[[^\]]+\]\([^)]+\): [^\n]+\n)+",
    re.S,
)


def drawn_from(picture: str) -> str:
    """The source that PlantUML writes into a picture that it draws."""
    said = re.search(r"(?:plantuml-src |SRC=\[)([\w-]+)", picture)[1]
    packed = base64.b64decode((said + "0" * (-len(said) % 4)).translate(ITS_LETTERS))
    return zlib.decompress(packed, -15).decode("utf-8")


def packages() -> dict[str, list[Path]]:
    """The packages of SaysWhere, and the two modules that stand alone, each with its files."""
    return {
        one.stem: sorted(one.rglob("*.py")) if one.is_dir() else [one]
        for one in sorted(CODE.iterdir())
        if one.name not in ("__init__.py", "__pycache__")
    }


def anchors(text: str) -> set[str]:
    """The names by which GitHub leads to the headings of a document."""
    headings = re.findall(r"^#+ (.+)$", text, re.M)
    return {re.sub(r"[^\w\- ]", "", one.lower()).replace(" ", "-") for one in headings}


class FormTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.said = {file: file.read_text(encoding="utf-8") for file in (README, *DOCUMENTS)}

    def test_every_document_has_the_same_form(self):
        """Where it stands, whom it is for, what it answers, "In short", and at the end the ways on."""
        for file in DOCUMENTS:
            self.assertTrue(FORM.fullmatch(self.said[file]), file.name)

    def test_the_readme_leads_to_all_of_them(self):
        listed = re.findall(r"^\| [^|]+ \| \[([^\]]+)\]\(([^)]+)\) \|$", self.said[README], re.M)
        titles = {file: re.search(r"^# (.+)$", said, re.M)[1] for file, said in self.said.items()}
        self.assertEqual({ROOT / link: title for title, link in listed}, {file: titles[file] for file in DOCUMENTS})

    def test_links_lead_somewhere(self):
        for file, said in self.said.items():
            for link, anchor in re.findall(r"\]\((?!https?:)([^)#]*)(?:#([^)]+))?\)", said):
                there = (file.parent / link).resolve() if link else file
                self.assertTrue(there.is_file(), f"{file.name}: {link}")
                if anchor:
                    self.assertIn(anchor, anchors(there.read_text(encoding="utf-8")), f"{file.name}: {link}#{anchor}")

    def test_a_link_has_the_title_of_its_document(self):
        """At the end of a document, so that one knows where one gets to."""
        for file, said in self.said.items():
            for title, link in re.findall(r"^- \[([^\]]+)\]\(([^)#]+)\): ", said, re.M):
                there = (file.parent / link).resolve().read_text(encoding="utf-8")
                self.assertIn(f"\n# {title}\n", there, f"{file.name}: {link}")


class NamesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.documents = {file.name: file.read_text(encoding="utf-8") for file in (README, *DOCUMENTS)}
        cls.diagrams = {file.stem: file.read_text(encoding="utf-8") for file in sorted(DIAGRAMS.glob("*.puml"))}

    def test_every_picture_is_drawn_from_its_source(self):
        self.assertEqual({name.stem for name in DIAGRAMS.glob("*.svg")}, set(self.diagrams))
        for name, source in self.diagrams.items():
            lines = drawn_from((DIAGRAMS / f"{name}.svg").read_text(encoding="utf-8")).strip().split("\n")
            anew = f"draw it anew: plantuml -tsvg docs/diagrams/{name}.puml"
            self.assertEqual(lines, source.strip().split("\n")[1:-1], anew)
            self.assertTrue(any(f"](diagrams/{name}.svg)" in said for said in self.documents.values()), name)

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
            listed = said.split("----")[1] if "----" in said else ""
            self.assertEqual(set(re.findall(r"\w+", listed.replace("\\n", " "))), self._inside(name), name)

    def test_the_map_of_the_program(self):
        """docs/repository.md names every package, and every part of each."""
        said = self.documents["repository.md"].split("## The program")[1].split("## Where")[0]
        packages_there = dict.fromkeys(re.findall(r"^    (\w+)(?:\.py)?\s", said, re.M))
        self.assertEqual(set(packages_there), set(packages()))
        for name in packages():
            part = re.search(rf"^    {name}(?:\.py)?\s.*?(?=^    \w|\Z)", said, re.M | re.S)[0]
            named = {one for line in re.findall(r"^      (\S.*?)  ", part, re.M) for one in re.findall(r"\w+", line)}
            self.assertEqual(named - {"html"}, self._inside(name) | ({"window"} if name == "window" else set()), name)

    def test_what_is_named_is_there(self):
        """package.name is a class or a function of this package; a path is a file or a folder; ""name"" and the name of
        a kept file are words of the code."""
        code = {
            name: "\n".join(file.read_text(encoding="utf-8") for file in files) for name, files in packages().items()
        }
        for name, said in {**self.diagrams, **self.documents}.items():
            for package, what in re.findall(
                r"(?<![\w/.])(" + "|".join(code) + r")\.(?!json|html|svg|puml|md\b|py\b)(\w+)", said
            ):
                there = re.search(rf"^(?:class|def) {what}\b", code[package], re.M)
                self.assertTrue(there, f"{name}: {package}.{what}")
            for word in re.findall(r'""([a-z-]+)""|\b([a-z]+\.jsonl?)\b', said):
                self.assertTrue(any(f'"{"".join(word)}"' in text for text in code.values()), f"{name}: {word}")
            for path in re.findall(r"`((?:sayswhere|tests|docs|packaging|\.github)/[\w./]+)`", said):
                self.assertTrue((ROOT / path).exists(), f"{name}: {path}")
            for module in re.findall(r"python -m (tests[\w.]*)", said):
                there = ROOT / module.replace(".", "/")
                self.assertTrue(there.is_dir() or there.with_suffix(".py").is_file(), f"{name}: {module}")

    def test_who_is_asked_is_told(self):
        """Every service of the code stands in docs/privacy.md and in its picture."""
        services = {
            "crossref": "Crossref",
            "europepmc": "Europe PMC",
            "ncbi": "PubMed Central",
            "arxiv": "arXiv",
            "datacite": "DataCite",
            "openalex": "OpenAlex",
            "openalex_texts": "OpenAlex",
            "openlibrary": "Open Library",
            "handles": "doi.org",
        }
        self.assertEqual(set(services), set(Addresses.__dataclass_fields__))
        for name in services.values():
            self.assertIn(name, self.documents["privacy.md"])
            self.assertIn(name, self.diagrams["privacy"])

    @staticmethod
    def _inside(package: str) -> set[str]:
        """The modules and the parts of a package."""
        folder = CODE / package
        inside = folder.iterdir() if folder.is_dir() else ()
        return {one.stem for one in inside if one.suffix == ".py" or one.is_dir()} - {"__init__", "__pycache__"}


if __name__ == "__main__":
    unittest.main()
