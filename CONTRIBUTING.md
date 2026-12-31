[SaysWhere](README.md) › Changing SaysWhere

# Changing SaysWhere

> **For** whoever has found a fault, or wants to add something.
>
> **Answers** how to tell of a fault, which rules the code keeps, and what a change has to bring.

## In short

- A fault is best told with a file that shows it. Make it up: a manuscript under review is nobody else's business, and what stands
  here is public.
- One change for one problem, with a test that fails without it.
- By sending a change you agree that it is published under the licence of SaysWhere, AGPL-3.0-only, and that SergeyChere may use it
  under other terms as well, in a paid version, say. The change stays yours, and you say that it is yours to give.

## Telling of a fault

The page for a [new issue](https://github.com/SergeyChere/SaysWhere/issues/new/choose) asks for what is needed: what you saw, what you
expected, your system, and what `python -m sayswhere --version` says. If a manuscript could reach somebody through it, do not open an
issue: see [Reporting a hole](SECURITY.md).

## The rules that SaysWhere keeps

- What the file or the page itself says goes before what SaysWhere would guess.
- It says only what it knows: who was asked, and what the answer was. That a book was not found is no reproach, and there are no
  verdicts.
- It searches in a copy of the text and shows the original, word for word.
- Nothing of a manuscript goes out before the person has seen it and says so.
- No AI, one library, Python's own for all the rest.
- What is said to help is measured.

## The rules that the code keeps

- A package uses only those below it, and only what they show in their `__init__`. The order is in `tests/rules/test_architecture.py`.
- A function does one thing, in 30 lines at most and with 10 branches at most. A class has one task.
- A name says what a thing is, so that few comments are needed. A comment says why, not what.
- Numbers and patterns that decide something have a name, and stand beside others that decide the same.
- ruff keeps the form: `python -m pip install ruff`, then `ruff format` and `ruff check`.

## A change

1. Look where it belongs: [Where things are](docs/repository.md#where-to-go-for-a-change).
2. Write a test that fails, on made-up texts: [How it is tested](docs/testing.md#writing-one).
3. Run what the change touches:

       ruff format && ruff check                           # the form of the program
       npx @biomejs/biome@2.6.12 check --write             # that of the page in the browser: needs Node
       python -m unittest                                  # always
       python -m tests.end_to_end.browser                  # the window
       python -m tests.end_to_end.latex                    # reading PDFs
       python -m tests.measurements.joss FOLDER            # which citations are tied to their sources
       python -m tests.measurements.behind FOLDER          # whether a list ends where the text goes on
       python -m tests.measurements.missing FOLDER         # whether a work that is not cited is named
       python -m tests.measurements.invented               # which references are told of
       python -m sayswhere corpus                          # which places are shown
       python -m sayswhere services                        # whether the real services answer as expected
       python packaging/build.py && python -m tests.end_to_end.built    # the single program

4. If SaysWhere reads files otherwise than before, answers given earlier have to find their phrases again: see
   `sayswhere/review/moving.py`. If it cuts sources otherwise, raise `CUT` in `sayswhere/sources/cutting.py`.
5. If something is no longer as a document says, change the document as well.

## A language of the window

The words of the window stand in `sayswhere/window/page/languages`, a file for each language: English on the left, as the code has it,
the other language on the right. An AI has translated them; whoever speaks the language is welcome to mend them, by changing what
stands on the right. To add a language, copy a file under its code, translate the right side, and add its own name to `LANGUAGES` in
`sayswhere/window/page/scripts/language.js`.

`{0}` and `{1}` are what the program puts in: a number, a name, another of these sentences. They may stand in another order, and all of
them have to be there. Since `{0}` may be one or many, "Sources: {0}" is easier than a form for each number. A space at an end stays, for
something else stands beside it. `python -m unittest tests.rules.test_languages` says what is missing.

Who changes a text in the code changes it in every language, or asks for the translation in the pull request.

## A document

Every document has the same form: where it stands, whom it is for and what it answers, "In short", then the rest, and at the end "Next"
with the ways on. `tests/rules/test_docs.py` keeps it so, and sees to it that what they name is there.

The diagrams are written in [PlantUML](https://plantuml.com), as `docs/diagrams/*.puml`. GitHub does not draw them, so each has its
picture beside it. After a change:

    plantuml -tsvg docs/diagrams/*.puml

That takes a PlantUML of 2024 or later, and Graphviz. The two pictures of the window and of the report in the README are taken anew
by `python -m tests.end_to_end.pictures`.

## Next

- [How it is built](docs/architecture.md): the parts and the patterns.
- [Where things are](docs/repository.md): folder by folder.
- [Making a release](RELEASE.md): what comes after a change.
