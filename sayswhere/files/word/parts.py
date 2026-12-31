# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The parts of a Word file, which is a zip of XML."""

from __future__ import annotations

import xml.etree.ElementTree as ElementTree
import zipfile

from ..reading import MAX_TEXT


class Parts:
    """Word on the web names the parts document2.xml, footnotes2.xml: each of them says where the others are."""

    def __init__(self, archive: zipfile.ZipFile):
        self.archive = archive
        first = [(one.get("Type", ""), one.get("Target", "")) for one in self._read("_rels/.rels")]
        documents = (target.lstrip("/") for kind, target in first if kind.endswith("/officeDocument"))
        main = next(documents, "word/document.xml")
        folder, _, name = main.rpartition("/")
        related = list(self._read(f"{folder}/_rels/{name}.rels".lstrip("/")))
        self.main = self._read(main)
        self.links = {one.get("Id"): one.get("Target", "") for one in related}  # the addresses of the web among them
        self.names = {
            one.get("Type", "").rsplit("/", 1)[-1]: self._inside(folder, one.get("Target", ""))
            for one in related
            if one.get("TargetMode") != "External"
        }

    def part(self, kind: str) -> ElementTree.Element:
        """ "numbering", "styles", "footnotes" or "endnotes"; an empty one if the file has none."""
        return self._read(self.names.get(kind, f"word/{kind}.xml"))

    @staticmethod
    def _inside(folder: str, target: str) -> str:
        return target.lstrip("/") if target[:1] == "/" else f"{folder}/{target}"

    def _read(self, name: str) -> ElementTree.Element:
        if name not in self.archive.namelist() or self.archive.getinfo(name).file_size > 4 * MAX_TEXT:
            return ElementTree.Element("none")
        return ElementTree.fromstring(self.archive.read(name))
