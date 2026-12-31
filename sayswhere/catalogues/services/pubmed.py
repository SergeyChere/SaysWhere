# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""PubMed Central itself, for the days on which Europe PMC gives no text."""

from __future__ import annotations

from urllib.parse import urlencode

from .addresses import Manners
from .service import Client, Service


class PubMedCentral(Client):
    name = "PubMed Central"

    def __init__(self, address: str, manners: Manners):
        self.service = Service(self.name, manners, pauses=3)
        self.services = (self.service,)
        self.address, self.signed = address, {"email": manners.mail} if manners.mail else {}

    def text(self, number: str) -> tuple[int, bytes]:
        """The file of an open paper, in JATS."""
        params = {"db": "pmc", "id": number.removeprefix("PMC"), "tool": "SaysWhere", **self.signed}
        address = f"{self.address}/efetch.fcgi?{urlencode(params)}"
        return self.service.get(address, accept="application/xml", none=(400, 404))
