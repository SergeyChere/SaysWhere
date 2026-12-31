# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""python -m sayswhere: the window, in the browser. See README.md."""

from __future__ import annotations

import argparse
import os
import sys

if sys.version_info < (3, 11):
    raise SystemExit("SaysWhere needs Python 3.11 or newer; this is " + sys.version.split()[0])

from . import __version__, home


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="python -m sayswhere",
        description="Where's the quote? Shows a reviewer the likeliest places in each cited paper.",
    )
    parser.add_argument(
        "command",
        nargs="?",
        default="window",
        choices=("window", "services", "corpus"),
        help="window: open a manuscript in the browser (as without a command); services: ask Crossref, doi.org, "
        "Europe PMC, "
        "PubMed Central, arXiv, DataCite, Open Library and OpenAlex for a few known works; corpus: how often the "
        "right place is shown, on 2,441 checked citations",
    )
    parser.add_argument(
        "--port", type=int, default=0, help="the port of the window; 8425, or the next free one, if none is named"
    )
    parser.add_argument("--no-browser", action="store_true", help="only say the address")
    parser.add_argument("--version", action="version", version=f"SaysWhere {__version__}")
    args = parser.parse_args()
    # on Linux the built program has libraries of its own, and the browser that it starts must not get them
    if home.BUILT and os.environ.pop("LD_LIBRARY_PATH", ""):
        if was := os.environ.pop("LD_LIBRARY_PATH_ORIG", ""):
            os.environ["LD_LIBRARY_PATH"] = was
    home.library()
    if args.command == "corpus":
        from .commands import corpus

        return corpus.main(home.folder() / "corpus")
    if args.command == "services":
        from .commands import services

        return services.main()
    from .window import server

    return server.main(args.port, not args.no_browser)


if __name__ == "__main__":
    sys.exit(main())
