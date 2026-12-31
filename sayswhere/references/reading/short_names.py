# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The journals of astronomy, as its papers write them and as the services do."""

from __future__ import annotations

import re

# The journals of astronomy, as its papers write them and as the services do.
SHORT_NAMES = dict(
    pair.split("=")
    for pair in (
        "AJ=The Astronomical Journal;ApJ=The Astrophysical Journal;ApJL=The Astrophysical Journal "
        "Letters;ApJS=The Astrophysical Journal Supplement Series;A&A=Astronomy & Astrophysics;"
        "A&AS=Astronomy and Astrophysics Supplement Series;A&ARv=The Astronomy and Astrophysics Review;A&A "
        "Rv=The Astronomy and Astrophysics Review;ARA&A=Annual Review of Astronomy and Astrophysics;"
        "MNRAS=Monthly Notices of the Royal Astronomical Society;QJRAS=Quarterly Journal of the Royal "
        "Astronomical Society;PASP=Publications of the Astronomical Society of the Pacific;"
        "PASJ=Publications of the Astronomical Society of Japan;PASA=Publications of the Astronomical Society of "
        "Australia;AcA=Acta Astronomica;RMxAA=Revista Mexicana de Astronomia y Astrofisica;"
        "NatAs=Nature Astronomy;Natur=Nature;Sci=Science;SSRv=Space Science Reviews;Ap&SS=Astrophysics and Space "
        "Science;NewA=New Astronomy;NewAR=New Astronomy Reviews;AN=Astronomische Nachrichten;"
        "JCAP=Journal of Cosmology and Astroparticle Physics;JHEP=Journal of High Energy Physics;SoPh=Solar "
        "Physics;RNAAS=Research Notes of the AAS;RAA=Research in Astronomy and Astrophysics;"
        "OJAp=The Open Journal of Astrophysics;PhRvL=Physical Review Letters;PhRvD=Physical Review D;PhR=Physics "
        "Reports;Icar=Icarus;PNAS=Proceedings of the National Academy of Sciences"
    ).split(";")
)
SHORTENED = re.compile(
    r"(?<![\w&.])(" + "|".join(sorted(map(re.escape, SHORT_NAMES), key=len, reverse=True)) + r")(?![\w&])"
)


def written_out(text: str) -> str:
    """A text with the full names of such journals."""
    return SHORTENED.sub(lambda found: SHORT_NAMES[found[1]], text)
