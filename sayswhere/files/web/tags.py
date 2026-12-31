# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 The Minga contributors
"""What the tags of a page tell of the text in them."""

# what a page marks as no text of its own: its list of references, by LaTeXML (arXiv) or in DPUB-ARIA, and a command of
# LaTeX that the conversion did not know
APART = {"ltx_bibliography", "ltx_ERROR", "doc-bibliography"}
# the role of a part that is what the tags aside, nav, header and footer are: PubMed Central has its disclaimer so
BESIDE = {"complementary", "navigation", "banner", "contentinfo", "search"}
SKIP = frozenset(
    "script style noscript template svg head nav header footer aside form button select iframe math".split()
)
HEADS = frozenset("h1 h2 h3 h4 h5 h6".split())
BLOCK = HEADS | set("p div section article main li ul ol tr table blockquote pre hr dd dt figcaption caption".split())
# tags that nothing closes
EMPTY = frozenset("img br hr input link source wbr col area embed track base meta".split())
# what is not written in one line
STACKED = frozenset("msup msub msubsup mfrac msqrt mroot munder mover munderover mtable".split())


def is_apart(tag: str, attributes: dict[str, str]) -> bool:
    """Whether a tag holds no text of the page."""
    names = {*attributes.get("class", "").split(), attributes.get("role", "")}
    return bool(APART & names) and tag not in EMPTY or attributes.get("role") in BESIDE and tag in ("div", "section")
