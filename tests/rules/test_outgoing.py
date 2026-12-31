# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""Nothing leaves the computer but where docs/privacy.md says so: which modules can speak to the outside, and which
addresses the program names. What the requests hold is tested in tests/integration/review/test_review.py."""

import ast
import re
import unittest

from sayswhere.catalogues.services.addresses import Addresses
from tests.rules.test_architecture import CODE, modules

SPEAKS = {
    "asyncio",
    "ftplib",
    "http.client",
    "smtplib",
    "socket",
    "socketserver",
    "ssl",
    "urllib.request",
    "webbrowser",
}
OUTSIDE = {"net/request.py", "catalogues/services/service.py", "commands/corpus.py"}  # as docs/privacy.md names them
ON_THIS_COMPUTER = {  # these serve the window, or ask it
    "home.py",
    "window/callers.py",
    "window/handler.py",
    "window/server.py",
    "window/start.py",
}
READ = {"arxiv.org", "raw.githubusercontent.com"}  # beside the services: papers, and the corpus
SHOWN = {  # links that the person may press, and names of XML
    "doi.org",
    "github.com",
    "openalex.org",
    "openlibrary.org",
    "pmc.ncbi.nlm.nih.gov",
    "pubmed.ncbi.nlm.nih.gov",
    "scholar.google.com",
    "schemas.openxmlformats.org",
    "www.google.com",
    "www.idpf.org",
    "www.w3.org",
}


def imported(tree: ast.Module) -> set[str]:
    out = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            out |= {one.name for one in node.names}
        elif isinstance(node, ast.ImportFrom) and not node.level:
            out |= {node.module, *(f"{node.module}.{one.name}" for one in node.names)}
    return out


class OutgoingTests(unittest.TestCase):
    def test_three_modules_can_speak_to_the_outside(self):
        able = {file.relative_to(CODE).as_posix() for file, tree in modules().items() if imported(tree) & SPEAKS}
        self.assertEqual(able, OUTSIDE | ON_THIS_COMPUTER)

    def test_the_others_speak_to_this_computer_alone(self):
        for name in ON_THIS_COMPUTER:
            for address in re.findall(r"https?://[^\s\"']+", (CODE / name).read_text(encoding="utf-8")):
                self.assertRegex(address, r"^http://127\.0\.0\.1", name)

    def test_every_address_is_known(self):
        """A new one has to be told in docs/privacy.md before it is put here."""
        known = READ | SHOWN | {re.match(r"https://([^/]+)", one)[1] for one in vars(Addresses()).values()}
        for file in sorted(one for one in CODE.rglob("*") if one.suffix in (".py", ".js", ".html", ".css")):
            for host in re.findall(r"https?://([a-z0-9-]+(?:\.[a-z0-9-]+)+)", file.read_text(encoding="utf-8")):
                self.assertIn(host, {*known, "127.0.0.1"}, file.name)


if __name__ == "__main__":
    unittest.main()
