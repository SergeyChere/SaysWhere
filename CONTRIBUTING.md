# Changing SaysWhere

A fault is best told with a file that shows it. Make it up: a manuscript under review is nobody else's business, and what stands
here is public. Say what you saw, what you expected, your system, and what `python -m sayswhere --version` says.

## The rules that the code keeps

- What the file or the page itself says goes before what SaysWhere would guess.
- It says only what it knows: who was asked, and what the answer was. That a book was not found is no reproach, and there are no
  verdicts.
- It searches in a copy of the text and shows the original, word for word.
- Nothing of a manuscript goes out before the person has seen it and says so.
- No AI, one library, Python's own for all the rest.
- What is said to help is measured: `python -m sayswhere corpus` fails when the right places are found less often, `python
  tests/joss.py` when fewer citations are tied to their sources; `python tests/invented.py` says how many made-up references are
  told of, and how many right ones.

## A change

1. One change for one problem, with a test that fails without it. Tests run on made-up texts and on stand-ins of the services
   (`tests/made.py`, `tests/sites.py`), never on a real manuscript and never on the network.
2. Run what the change touches:

       python -m unittest                          # seconds; always
       python tests/browser.py                     # the window: needs playwright and Chrome
       python tests/latex.py                       # reading PDFs: needs pdflatex
       python tests/joss.py FOLDER                 # citations of published papers: needs git, pandoc and the network
       python -m sayswhere corpus                  # the search for places: downloads 8 MB once
       python tests/invented.py                    # made-up references: needs the network, and hours the first time
       python -m sayswhere services                # whether the real services answer as expected
       python packaging/build.py && python tests/built.py      # the single program: needs pyinstaller

3. If SaysWhere reads files otherwise than before, answers given earlier have to find their phrases again: see `Document._moved` in
   `sayswhere/review/document.py`. If it cuts sources otherwise, raise `CUT` in `sayswhere/sources/cutting.py`.

A good way into the code is [docs/architecture.md](docs/architecture.md): the modules, and the ways through them, in diagrams.

By sending a change you agree that it is published under the licence of SaysWhere, AGPL-3.0-only.
