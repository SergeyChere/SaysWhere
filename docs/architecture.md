# How SaysWhere works

For whoever wants to change SaysWhere, or to see what it does with a manuscript. How to use it stands in the
[README](../README.md), how to change it in [CONTRIBUTING.md](../CONTRIBUTING.md), what it promises in
[SECURITY.md](../SECURITY.md).

In the diagrams blue is SaysWhere itself, red is the world outside the computer, yellow is what the reviewer sees or has to say,
green is a text that was read, and grey is what is kept on the disk, or has no text.

## What it talks to

![The browser talks to SaysWhere on the same computer; SaysWhere talks to its folder, to eight services and to the sites of papers](diagrams/context.svg)

SaysWhere is one process. Its window is one page, `sayswhere/window/window.html`, which a browser shows and SaysWhere serves at
127.0.0.1. A request is answered only if this page made it and brings the key of this start, so that neither a web site that is
open beside it nor another person of the computer can ask for anything. The reviewer's own browsers get the key when they open
the window: the system says whose program is calling (`window/callers.py`). Where it does not, the address that SaysWhere opens brings
the key.

A page that an earlier start has served, open since before an update, say, is answered nothing either. It loads itself anew, since
the phrases of its manuscript may have other numbers now.

Of a manuscript only the entries of its list of references, or what a reference manager wrote, and the numbers of works go out
unasked. What else reads like a reference, an interview in a footnote, say, is shown to the reviewer first, in the very words that
would go out.

Two more addresses are asked, and neither hears of a manuscript: pypi.org at the first start from the source code, for the one
library that SaysWhere needs (pypdfium2), and GitHub by `python -m sayswhere corpus`, for the citations that it is measured on.

## The modules

![Who uses whom: the commands, the window, the manuscript and the sources](diagrams/modules.svg)

An arrow means "uses".

- `window` and `window.html` are a good beginning: what the reviewer sees, and the requests by which it comes.
- `review` holds a manuscript together: its phrases and sources, what the reviewer chose and answered, and a measurement.
- `documents` and `citations` read the manuscript. They hold most of the rules and are the hardest to change.
- `reader` decides which source is read next and which of its texts is taken. `works` knows the services, `fetch` the sites, and
  `policy` what a site allows.
- `sentences` says for a manuscript and for its sources alike what a sentence is and what a word is, so that the two can be
  compared.

## From a file to its citations

![A PDF, a DOCX or a text becomes one text; its lists of references are cut into sources, its paragraphs into phrases with their citations](diagrams/manuscript.svg)

What the file itself says goes before what SaysWhere would guess: a link of a PDF that leads to an entry, or a source that Zotero,
Mendeley or EndNote wrote into the field of a citation.

Nothing is dropped in silence. A citation that fits several sources, or none, is counted at the top of the window as not resolved,
and the reviewer says what it means. That then holds for every citation written the same way in this manuscript.

`tests/latex.py` and `tests/joss.py` measure this part, on files that LaTeX sets and on published papers.

## From a reference to its text

![The questions in their order, from whether a source may be asked about to whether there is at least an abstract](diagrams/source.svg)

The best kinds of text are asked for first, and the first one that is there is taken.

A work without a number is looked up by the words of its entry at Crossref, and where Crossref has no such work, by its title at
arXiv, at OpenAlex (with a key), at Europe PMC and at Open Library, one after another until one has it. It is taken only if nearly
all the words of its title stand in the entry, together with its first author, or half of the people whom the entry names, and its
year; or, at Crossref, if author, journal, year, volume and first page all agree. Halves of the title are asked for as well as the
whole, for a word of it may be wrong. If nobody has it, arXiv is asked for papers that two of the people have signed, with a title
like this one: a preprint may have been renamed. When arXiv does not answer, as happens on busy days, DataCite is asked instead,
which gives the papers of arXiv their DOIs and so has a record of each. So does PubMed Central itself give the text of a paper when
Europe PMC does not. A service that failed three times in a row is left alone for a minute, then for two, four and eight, and those
that wait for it go on without it (`catalogues.Service`).

What nobody has as it is written is looked for once more, in other ways (`catalogues.Works._look_closer`). Crossref is asked for the
fifty works of that year, or of the one before or after, that are most like the entry, and for what its people have published then;
arXiv for any words of the title; Open Library for the title without its author. `references.is_misspelt` counts the letters in which
the title of each differs from that of the entry (Levenshtein), so that neither a slip of the pen in every other word nor a word
that a PDF has torn in two hides the paper; another word is no slip. Where the titles have nothing in common, for somebody may have
told one in his own words, `catalogues.same_hand` adds up what else agrees: the people, more if their first names are written out and if
nobody else has signed; the journal; single words of the title; the year. None of these works is taken for the one that is meant,
since whoever makes up a reference likes to put it together out of several real ones: up to three are offered (`references.offered`),
and the person says which it is.

`entries` reads the people, the title and the kind of the work out of the entry, by its form alone: there are as many ways of
writing one as there are journals. `references.compare` puts it beside the record of the work, and `doubts` says in one of three
places what comes of it:

- something is wrong (`references.wrong_with`): the work was retracted; its number leads to another work or nowhere; the entry names
  people who are none of its authors, two or more, or over a third of those named; or nobody has a work that the entry says is a paper;
- a little is otherwise (`references.slips`): one name, a word of the title, the year, authors left out, the journal, if neither its name
  nor the volume nor the first page is that of the work (`references.elsewhere`), or the volume and the page in the same journal, unless
  both may be right (`references.misplaced`);
- it is to be looked up by hand (`references.unfound`): a book, a report, a page of the web or a paper in another language than English
  that nobody has, which is no reproach.

That nobody has a paper tells something only if a service has the others of its journal and year. So Crossref is asked for the
journal that the entry names, and how many works of it each year has; and if it has them, for all the papers of that year, in one
answer, or, where they are more than a thousand, for the hundred that are most like the entry; Europe PMC the same, for it knows the
short names of the journals of medicine (`catalogues.Works.has_journal`). The paper is looked for among them as well, for no search may
have found its title, and if it is not there, what stands on the page that the entry gives is told.
If the journal is known, and that year is not, the paper is to be looked up by hand; and so it is if none of the services has heard of
the journal, which is told. A short name says nothing, for they may know the journal by its long one. Then the year decides: before
2010 many a paper was not registered anywhere (`references.seldom_listed`).

Whatever the title, a journal, a volume, a year and a first page lead to one paper, and if that is by others and has another title,
it is told, whether the work itself was found or not (`catalogues.stands_there`, `catalogues.another`). Crossref does not find the papers of
the American Physical Society by their pages, but their DOIs are made of the place (`references.of_physics`).

An entry without a title, "Quist, P., et al. 2023, ApJ, 947, 84", is all place (`references.place_alone`). The letters by which
astronomers call their journals go out as the names of these (`references.in_full`), and if no search finds the work, its journal
is asked for all that it has printed in that volume. The work is the one whose place the entry gives and whose first author it names;
or, if it names two people or more, the only one of the volume that all of them have signed, and then the page is told. One in
another journal with the same author, year, volume and page is offered.

Europe PMC also searches the lists of references of its papers, so it is asked who else cites what nobody has
(`catalogues.Works.who_cites`). How many do, and the oldest of them, is told as a clue. If that one can be read, its list tells whether
it gives the work the same authors (`files.listed`). One from before December 2022 with the same authors speaks for the reference:
then it is to be looked up by hand (`references.cited_before`).

Whoever writes a list by hand may mix up two of its entries. So what one has otherwise than its work, the people, the journal and
the pages, or the work to which its number leads, is looked for in all the others (`references.mixed_up`): no service is asked for that.

None of these says that a reference was made up. `tests/invented.py` measures how often one that was is told of, and how often a
right one.

An open copy that is a PDF is read by `documents`, as a file that the reviewer gives is, so that its places have pages. It is taken
only if its first sentences hold the title of the work: what a site offers as the PDF of a paper may be its annex, or a cover.

What a site does not let programs read (robots.txt, TDMRep) is not taken by another door either, unless its licence is open.

![A source waits, is read, and is done in one of four ways](diagrams/states.svg)

Up to 64 sources are in work at once, each in a thread, but every service and every site is asked at the pace it allows: a site
gets one page at a time, with ten seconds between two. `net.Gate` lets those through first that are needed soonest: the
sources go by the order of the manuscript, and one that the reviewer is looking at goes before them all.

What was read is kept, and taken from the disk at the next start. An error is not kept, nor is the answer that a day's allowance
is used up. When a newer SaysWhere looks for sources or cuts them otherwise, `CUT` in `sayswhere/sources/cutting.py` goes up by one, and
all of them are asked for anew.

## From a click to an answer

![The reviewer opens a manuscript, its sources are read in the background, a phrase is clicked and answered](diagrams/check.svg)

The places are found by words alone. The phrase, without its citations, and each sentence of the source become sets of words, the
commonest ones left out: an English word stands there without its ending, a Russian or a Ukrainian one with its first four letters.
For each word that it shares with the phrase a sentence gets ln((N + 1) / n), where N is the number of sentences in the source and
n the number of those that have the word: a rare word tells more than one that stands everywhere. It counts less if the other sources
of the manuscript have it as well (`text.scores`), for "result" says nothing of a paper, even where it stands only once. The
first sentences of a source count up to three times as much as the others, since what is cited of a paper mostly stands in its title
and its abstract (`text.nearness`). Sentences on the page that the author names come first. `python -m sayswhere corpus` measures
how often the right sentence is among the first.

A place opens in a tab of its own, at its words, which stand at the end of its address (`#:~:text=`). PubMed Central loses them where
it checks the browser first, so a paper that was read there opens at its publisher's if the page there keeps them (`KEEPS` in
`sayswhere/review/document.py`).

An answer is written down with what it rested on: the phrase, the entry, the quote, the fingerprint of the source's text, how many
places were shown, and when.

## What is kept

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

The program was called waldoc until the end of 2026. At the first start under the new name its folder, `~/.waldoc`, gets the new
name as well (`home.folder`), unless waldoc is still open: then SaysWhere says so and begins nothing beside it.

To remove a manuscript is to remove its folder. Its answers stay, in `answers.jsonl`.

![A manuscript has phrases, citations and sources; a check is a phrase and one of its sources, and gets an answer](diagrams/data.svg)

Phrases and sources go by the fingerprints of their words, not by their numbers. When a newer SaysWhere reads a file a little
otherwise, `Document._moved` looks for the closest text, so that an answer finds its check again. The report names those that fit
none.

## Changing a diagram

The diagrams are written in [PlantUML](https://plantuml.com), as `docs/diagrams/*.puml`. GitHub does not draw them, so each has its
picture beside it. After a change:

    plantuml -tsvg docs/diagrams/*.puml

That takes a PlantUML of 2024 or later, and Graphviz. `tests/test_docs.py` fails when a picture was not drawn from the source
beside it, when an arrow between two modules is no import of the code, or when a diagram names something that the code does not
have.
