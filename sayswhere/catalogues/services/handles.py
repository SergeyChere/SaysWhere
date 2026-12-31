# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""doi.org, which knows whether a DOI exists, whoever has given it out."""

from __future__ import annotations

from urllib.parse import quote

from .addresses import Manners
from .service import Client, Service

NOT_FOUND = 100  # what it says of a DOI that does not exist


class Handles(Client):
    name = "doi.org"

    def __init__(self, address: str, manners: Manners):
        self.service = Service(self.name, manners, at_once=3)
        self.services = (self.service,)
        self.address = address

    def is_unknown(self, doi: str) -> bool:
        """Whether nobody has given out a DOI; False as well where it does not answer."""
        status, data = self.service.json(f"{self.address}/{quote(doi, safe='/')}", "responseCode")
        return status == 404 or data.get("responseCode") == NOT_FOUND
