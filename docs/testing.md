[SaysWhere](../README.md) › How it is tested

# How it is tested

> **For** whoever changes SaysWhere.
>
> **Answers** which tests there are, what each kind is for, how to run them, and how to write one.

## In short

- `python -m unittest` runs everything that needs neither a browser nor a network, in less than a minute.
- Every correction comes with a test that fails without it. All texts in the tests are made up.
- GitHub runs the tests on Windows, macOS and Linux for every pull request, and wants 95 of 100 lines of the program to be run by them.

## The kinds of tests

| folder | what it tests | how to run it | it needs |
|---|---|---|---|
| `tests/unit` | one package at a time | `python -m unittest` | nothing |
| `tests/integration` | several packages together, against stand-ins of the services and small sites on this computer | the same | nothing |
| `tests/rules` | the repository itself: who may use whom, how long a function may be, that no pattern tries for ever, that these documents say what is there | the same | nothing |
| `tests/end_to_end/browser` | the reviewer's way through the window, from the first start to Quit | `python -m tests.end_to_end.browser` | playwright, Chrome, a screen; `--firefox` for the other one |
| `tests/end_to_end/latex` | a manuscript in 44 layouts and a table in 20, as LaTeX sets them | `python -m tests.end_to_end.latex` | pdflatex |
| `tests/end_to_end/built.py` | the program as one file | `python -m tests.end_to_end.built` | `python packaging/build.py` before it |
| `tests/measurements` | how good it is, on real papers and references: see [How good it is](accuracy.md) | `python -m tests.measurements.joss FOLDER`, `python -m tests.measurements.behind FOLDER`, `python -m tests.measurements.missing FOLDER`, `python -m tests.measurements.invented` | the network, and time |

One folder, file or test alone:

    python -m unittest discover -s tests/unit/references -t .
    python -m unittest tests.unit.references.test_titles
    python -m unittest tests.unit.references.test_titles.TitleTests.test_a_volume_of_a_series

What the tests run of the program, line by line:

    python -m pip install coverage
    python -m coverage run -m unittest && python -m coverage report

## What they are made of

`tests/support` holds what several tests need.

- `files.py` writes PDFs, Word files and EPUBs by hand, line by line, so that a test says exactly what stands where.
- `sites.py` is a small web site on this computer, and `stand_ins` has one module for each service. They know a few works, and a test may
  fill their shelves: `self.services.known["10.1000/x"] = record("A title", "Roe", 2020)`.
- `cases.py` has what stands ready before a test: a reader, a manuscript under review, a window.

No test asks the network, and none waits for it: the pauses between requests are shortened there.

## Writing one

1. Find the folder of the package that you change: `tests/unit/references` for `sayswhere/references`.
2. Name the test by what it says of the program, `test_a_name_that_has_lost_a_letter`, and tell in its first line why that matters.
3. Make the texts up. A sentence of a real manuscript is nobody else's business, and a real reference may change.
4. See it fail, and then make it pass.

## Next

- [Changing SaysWhere](../CONTRIBUTING.md): the whole way of a change.
- [Where things are](repository.md): which package does what.
- [How good it is](accuracy.md): what the measurements say.
