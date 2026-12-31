[SaysWhere](../README.md) › How it is built

# How it is built

> **For** whoever wants to change SaysWhere, or to judge how it is made.
>
> **Answers** what the parts are, how they speak to each other and to the world, and which patterns they follow.

## In short

- One process on the reviewer's computer: a small web server at 127.0.0.1, whose one page is the window.
- Ten packages in layers, and three modules beside them. Each uses only those below it, and only what they show in their `__init__`; tests
  keep it so.
- One library, pypdfium2, which reads PDFs. All the rest is Python's own.

In the diagrams blue is SaysWhere itself, red is the world outside the computer, yellow is what the reviewer sees or has to say, green
is a text that was read, and grey is what is kept on the disk, or has no text.

## What it talks to

![The browser talks to SaysWhere on the same computer; SaysWhere talks to its folder, to eight services and to the sites of papers](diagrams/context.svg)

A request to the window is answered only if its own page made it and brings the key of this start, so that neither a web site that is
open beside it nor another person of the computer can ask for anything (`window.Guard`). The reviewer's own browsers get the key when
they open the window: the system says whose program is calling (`window.whose`). Where it does not, the address that SaysWhere opens
brings the key. A page that an earlier start has served is answered nothing either, and loads itself anew, since the phrases of its
manuscript may have other numbers now.

## The packages

![Who uses whom: the commands, the window, the manuscript and the sources](diagrams/modules.svg)

An arrow means "uses". What stands in each of them is told in [Where things are](repository.md).

| package | what it answers | its door |
|---|---|---|
| `api` | what other programs may call, and what stays as it is for them | `api.References`, `api.Source` |
| `window` | what the page may ask, and who may ask it | `window.make_server`, `window.main` |
| `commands` | is it as good as it was, do the services answer | `commands.Corpus`, `commands.Check` |
| `review` | what is checked, chosen and answered in a manuscript | `review.Home`, `review.Document` |
| `sources` | what the text of a cited paper is, and which places are the closest | `sources.Reader`, `sources.places` |
| `catalogues` | which work a reference means | `catalogues.Works` |
| `manuscript` | what a text cites, and where | `manuscript.parse` |
| `references` | what a reference says, and what differs from the record of its work | `references.compare`, `references.wrong_with` |
| `net` | how a page is asked for politely | `net.Web`, `net.Gate` |
| `files` | what a file says, as text | `files.read` |
| `text` | what a sentence is, and what a word is | `text.sentence_spans`, `text.keys` |
| `home` | what is kept in the person's folder | `home.folder` |

## A manuscript is read

![A PDF, a DOCX or a text becomes one text; its lists of references are cut into sources, its paragraphs into phrases with their citations](diagrams/manuscript.svg)

## Its sources are read ahead

![A source waits, is read, and is done in one of four ways](diagrams/states.svg)

Up to 64 sources are in work at once, each in a thread, but every service and every site is asked at the pace it allows: a site gets
one page at a time, with ten seconds between two. `net.Gate` lets those through first that are needed soonest: the sources go by the
order of the manuscript, and one that the reviewer is looking at goes before them all. A service that failed three times in a row is
left alone for a minute, then for two, four and eight, and those that wait for it go on without it (`catalogues.Service`).

What was read is kept, and taken from the disk at the next start. An error is not kept, nor is the answer that a day's allowance is
used up. When a newer SaysWhere looks for sources or cuts them otherwise, `CUT` in `sayswhere/sources/cutting.py` goes up by one, and
all of them are asked for anew.

## A phrase is clicked and answered

![The reviewer opens a manuscript, its sources are read in the background, a phrase is clicked and answered](diagrams/check.svg)

A place opens in a tab of its own, at its words, which stand at the end of its address (`#:~:text=`). PubMed Central loses them where
it checks the browser first, so a paper that was read there opens at its publisher's if the page there keeps them (`KEEPS` in
`sayswhere/review/opening.py`).

## The patterns, and where they stand

| pattern | where | what it is good for |
|---|---|---|
| **Strategy**: one task, several ways, picked by the data | `files.Format` (PDF, Word, text), `text.Form` (English, Slavic, letters that no space parts, numbers), `catalogues.Catalogue` | one more file format, language or service is one more small class in a list; they keep no state |
| **Adapter**: foreign answers in one form | `record_of` in each module of `sayswhere/catalogues/services` | whatever a service says becomes the same `catalogues.Record`; the rest of the code knows no service |
| **Facade**: a few methods before many parts | `catalogues.Works`, `review.Document`, and the `__init__` of each package | who uses a package need not know what is in it |
| **Chain of responsibility**: the first that can answers | `catalogues.Lookup` (which service knows the work), `sources.Finder` (which text is open), `manuscript.Brackets` (what a pair of brackets cites) | a new step is one more link of the chain |
| **Command**: a request is a name and a function | the tables SHOWN, DONE and OF_WINDOW in `sayswhere/window/routes.py` | a new request is one more line of a table |
| **Dependency injection**: who is asked is given from outside | `catalogues.Works` gets the addresses, `net.Web` its limits, `sources.Reader` both of them | the tests put servers of their own in their places |

What is left out on purpose: factories, builders and deep inheritance. Data are plain dictionaries with a declared shape
(`catalogues.Record`, `references.Differences`) or small tuples with names; numbers that decide something stand in one place, by what
they decide (`references.Title` and its neighbours in `sayswhere/references/comparing/limits.py`).

## What is kept

![A manuscript has phrases, citations and sources; a check is a phrase and one of its sources, and gets an answer](diagrams/data.svg)

    ~/.sayswhere               or the folder that SAYSWHERE_HOME names
    ├── settings.json          the e-mail and the key of OpenAlex
    ├── window.json            the port and the key of the window, while it is open
    ├── answers.jsonl          every answer, a line each
    ├── documents
    │   └── 1f0c4be27a9d3e58   a manuscript, by the fingerprint of its file
    │       ├── original       the file itself
    │       ├── meta.json      its name, and when it was added
    │       ├── mine.json      what the reviewer chose and put off, and a measurement
    │       ├── sources        KEY.json: what was read of each source
    │       └── given          KEY.file and KEY.json: the files that the reviewer gave
    ├── lib                    pypdfium2, for a start from the source code
    └── corpus                 what python -m sayswhere corpus has downloaded

To remove a manuscript is to delete its folder, and its answers out of `answers.jsonl`.

Phrases and sources go by the fingerprints of their words, not by their numbers. When a newer SaysWhere reads a file a little
otherwise, `sayswhere/review/moving.py` looks for the closest text, so that an answer finds its check again. The report names those that
fit none.

The program was called waldoc until the end of 2026. At the first start under the new name its folder, `~/.waldoc`, gets the new name
as well (`home.folder`), unless waldoc is still open: then SaysWhere says so and begins nothing beside it.

## Next

- [Where things are](repository.md): folder by folder, and where to go for a change.
- [How it decides](decisions.md): the rules that these parts carry out.
- [How it is tested](testing.md): what keeps all this in order.
