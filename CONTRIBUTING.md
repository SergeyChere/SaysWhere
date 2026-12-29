# Changing waldoc

A fault is best told with a file that shows it. Make it up: a manuscript under review is nobody else's business, and what stands
here is public. Say what you saw, what you expected, your system, and what `python -m waldoc --version` says.

## The rules that the code keeps

- What the file or the page itself says goes before what waldoc would guess.
- It says only what it knows. "Not found at Crossref" is no reproach, and there are no verdicts.
- It searches in a copy of the text and shows the original, word for word.
- Nothing of a manuscript goes out before the person has seen it and says so.
- No AI, one library, Python's own for all the rest.
- What is said to help is measured: `python -m waldoc corpus` fails when the right places are found less often, `python
  tests/joss.py` when fewer citations are tied to their sources.

## A change

1. One change for one problem, with a test that fails without it. Tests run on made-up texts and on stand-ins of the services
   (`tests/made.py`, `tests/sites.py`), never on a real manuscript and never on the network.
2. Run what the change touches:

       python -m unittest                          # seconds; always
       python tests/browser.py                     # the window: needs playwright and Chrome
       python tests/latex.py                       # reading PDFs: needs pdflatex
       python tests/joss.py FOLDER                 # citations of published papers: needs git, pandoc and the network
       python -m waldoc corpus                     # the search for places: downloads 8 MB once
       python -m waldoc services                   # whether the real services answer as expected
       python packaging/build.py && python tests/built.py      # the single program: needs pyinstaller

3. If waldoc reads files otherwise than before, answers given earlier have to find their phrases again: see `Document._moved` in
   `waldoc/review.py`. If it cuts sources otherwise, raise `CUT` in `waldoc/reader.py`.

A good way into the code: `waldoc/window.py` and `window.html` (what the person sees), `review.py` (what is kept), `reader.py` (the
sources), then `documents.py` and `citations.py`, which hold most of the rules and are the hardest to change.

By sending a change you agree that it is published under the licence of waldoc, AGPL-3.0-only.
