# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""The ways in which journals set a manuscript, and how each is written in LaTeX."""

LISTS = {"[1]": "[#1]", "1.": "#1.", "(1)": "(#1)", "1": "#1"}


def layouts() -> dict[str, dict]:
    """Every layout by its name."""
    out = {}
    for name, label in LISTS.items():
        out[f"numbers, list {name}"] = {"label": label}
        out[f"numbers, list {name}, lines left"] = {"label": label, "lineno": "left"}
    out |= {
        "numbers, double spaced, lines left": {"label": "[#1]", "double": True, "lineno": "left"},
        "numbers, list 1., ragged": {"label": "#1.", "ragged": True},
        "numbers, list 1, double spaced, ragged, lines left": {
            "label": "#1",
            "ragged": True,
            "double": True,
            "lineno": "left",
        },
        "authors, double spaced, lines left": {"style": "authors", "double": True, "lineno": "left"},
        "authors, ragged": {"style": "authors", "ragged": True},
        "authors, given names first, ragged, double spaced": {
            "style": "authors",
            "given": True,
            "ragged": True,
            "double": True,
        },
        "authors, no hanging lines": {"style": "authors", "flat": True},
        "authors, no hanging lines, ragged": {"style": "authors", "flat": True, "ragged": True},
        "numbers, lines right": {"label": "[#1]", "lineno": "right"},
        "numbers, two columns": {"label": "[#1]", "columns": 2},
        "numbers, two columns, lines": {"label": "[#1]", "columns": 2, "lineno": "switch"},
        "numbers, lines right, list 1": {"label": "#1", "lineno": "right"},
        "raised numbers, list 1.": {"label": "#1.", "raised": True},
        "raised numbers, list 1, lines left": {"label": "#1", "raised": True, "lineno": "left"},
        "raised numbers, two columns": {"label": "#1.", "raised": True, "columns": 2},
        "round numbers": {"label": "#1.", "round": True},
        "round numbers, lines left": {"label": "(#1)", "round": True, "lineno": "left"},
        "labels": {"style": "labels"},
        "labels, lines left": {"style": "labels", "lineno": "left"},
        "authors": {"style": "authors"},
        "authors, lines left": {"style": "authors", "lineno": "left"},
        "authors, lines right": {"style": "authors", "lineno": "right"},
        "authors, two columns, lines": {"style": "authors", "columns": 2, "lineno": "switch"},
        "authors, given names first": {"style": "authors", "given": True},
        "authors, given names first, lines left": {"style": "authors", "given": True, "lineno": "left"},
        "authors, square": {"style": "authors", "square": True},
        "authors, Times": {"style": "authors", "font": "times"},
    }
    return out | {
        f"{name}, links": {**how, "links": True}
        for name, how in out.items()
        if name
        in (
            "numbers, list [1]",
            "numbers, list 1, lines left",
            "raised numbers, list 1.",
            "labels",
            "authors",
            "authors, two columns, lines",
            "authors, given names first, lines left",
            "numbers, two columns, lines",
            "authors, double spaced, lines left",
        )
    }
