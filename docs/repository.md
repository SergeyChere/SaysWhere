[SaysWhere](../README.md) › Where things are

# Where things are

> **For** whoever opens the repository for the first time, or comes back to it.
>
> **Answers** what stands in which folder, and where to go for a typical change.

## In short

- `sayswhere` is the program, `tests` keeps it right, `docs` says how it works, `packaging` makes one file of it for each system.
- A package answers one question, a module one part of it, and its first line says which. A function does one thing, in 30 lines at
  most.
- To find something, begin with the table [below](#where-to-go-for-a-change).

## The repository

    README.md            what SaysWhere is, how to start it, and the way to all other documents
    CONTRIBUTING.md      how to change it
    RELEASE.md           how a release is made
    SECURITY.md          how to report a hole, and what is promised
    docs                 the documents; docs/diagrams holds the pictures and what they are drawn from
    sayswhere            the program
    sayswhere.cmd        starts it with a double click on Windows
    tests                unit, integration, end_to_end, rules, measurements, and support, what the tests are made of
    packaging            one file for each system, without Python
    .github/workflows    what GitHub runs for every pull request, and for a release

## The program

From the top down; each package uses only those below it.

    __main__.py          python -m sayswhere, and its commands
    api.py               what other programs may call, and what stays as it is
    window               the page in the browser, and the server behind it
      page                 all that the reviewer sees; its parts stand below
      routes               what the page may ask: a table for each kind of request
      handler, guard       a request and its answer; who may ask
      server, start        the server at 127.0.0.1, and how it begins
      showing              in what the person sees the window: one of its own, or a tab
      callers              whose program is calling
    commands             what the terminal can do beside the window
      corpus, services     how often the right place is found; whether the services answer
    review               a manuscript under review
      home, document       all manuscripts; one of them, and everything that is done with it
      paper, checks        its phrases and what they cite; what is to be checked
      choices, answers     what the person has said of a source; what they answered
      shelf, library       what was read of the sources; what is told of each
      vocabulary, hints    the words of all sources; whether one may be about something else
      view, page, report   a check, a manuscript and the report, as they are shown
      reach                how far a manuscript can be checked
      opening              the address that opens a source right at a place
      measurement          how many times faster it goes with the places
      moving               answers that an older version has kept
    sources              the cited papers, read ahead
      reader, finder       all of them, in their order; one of them, and where its text is
      cutting, places      a source as its sentences; those closest to a phrase
      jumping              the words by which a browser finds a sentence
      unread               why there is no text of a source
    catalogues           the services that know papers, and the search for a work among them
      works                the door of the package
      registered, lookup   the work of a number; the work of the words of a reference
      loose_search         the second look, in loose words
      missing              what several sources cite, and the manuscript does not
      weighing, judging    which record is the work, and which come near
      journals, clues      what a journal has printed in a year; who else cites it
      texts, questions     the text of a work, if it is open; the words that go out
      services             one module for each service, all with the same face
    manuscript           what a text cites, and where
      parser               the whole way, step by step
      text, lists          the text line by line; the lists of references in it
      entries, folding     one list, entry by entry, up to its end; one whose lines are broken, as in an e-mail
      sources, entry       the entries, and what else describes a source
      citing               how a text cites: numbers, names and years, notes, addresses, titles
      patterns             how all this is written, by what it is about
      phrases              the sentences, and what each of them cites
      second_look          the entries that no citation was tied to
      links, dashes        links of a PDF; the dash for the authors of the entry before
      describing, names    whether a text describes a source; the names by which it cites
    references           one reference
      reading              what it says: people, title, journal, volume, page, kind
      comparing            what differs from the record of a work, and how much may differ
      telling              what the person is told of it
    net                  pages of the web, asked for politely
      fetch, request       a page; one request
      site, policy, gate   what a site allows, and when it may be asked
      addresses            addresses of the web
    files                any file as text
      opening, formats     the door, and the kinds of files
      reading              what a file has said, with its places, links and notes
      pdf                  from characters to lines, columns, tables, paragraphs and entries
      word, web, xml       DOCX, HTML, and the papers of PubMed Central
      book                 EPUB, with the pages of the printed book
      plain                text files
      powers, listing      raised numbers; how a list of references looks
      ending               where such a list ends, and the text goes on
      speaking, sections   whether a line is a sentence; the names of what stands behind a list
    home.py              the person's folder, and the one library
    text                 words and sentences
      words, forms         words as they are compared, whatever their endings
      sentences, citing    where a sentence ends; whether it carries a reference
      ranking              how near a sentence is to a phrase
      worded               sentences for the person, which the window can say in another language
      letters, distance    texts letter by letter; how far one is from another
      naming, trimming     names of people; addresses without the marks around them
      languages, marks     the language of a text; the signs for what was left out

## The page

`sayswhere/window/page` is what the browser shows: `index.html`, empty but for its head and three places, `style.css`, `scripts`,
which fill it, and `languages`, which have every text of the window in another language. The scripts from the top down; each uses only
those below it.

    main                   how the page begins
    panel                  the head, and the panel at the right, drawn anew after every change
    beginning, manuscript  the first page; a manuscript opens
    references, check      the whole list; one check
    missing                what several sources cite, and the manuscript does not
    reach                  how far the manuscript can be checked
    another, source        the way by hand; what is known of a source, and of its text
    keys, places           what the keys do; the places of a source that are shown
    measuring, naming      how many times faster it goes with them; a source that the person names
    walking                from check to check, and the answers on the way
    loading                what the server knows, and what has changed since
    closing, copying       "Quit"; Ctrl+C
    translating            the browser's own translator
    pages                  the pages of the manuscript, and the phrases on them
    server, messages       requests to SaysWhere; what the person is told
    clock                  how long the person works
    state, elements        what the page knows, in one object; elements of HTML
    parts                  what was read of a source, in words
    language               which language the window speaks, and each text in it

## Where to go for a change

| you want to | go to | and look at |
|---|---|---|
| ask one more service about works | a new module in `sayswhere/catalogues/services`, added to `Services.catalogues` | `openlibrary.py`, the shortest; the interface is `catalogue.py`; a stand-in in `tests/support/stand_ins` |
| read one more kind of file | a class in `sayswhere/files/formats.py`, added to `FORMATS` | `plain.py`, the shortest |
| compare the words of one more language | a class in `sayswhere/text/forms.py`, added to `FORMS`, and its little words in `languages.py` | `python -m sayswhere corpus` says whether English got worse |
| find a list of references by one more heading | `sayswhere/files/listing.py`, by its language; what stands behind a list is in `sections.py` | `tests/unit/manuscript/test_lists.py` |
| read a citation that is written in another way | `sayswhere/manuscript/citing`, and its pattern in `sayswhere/manuscript/patterns` | the tests in `tests/unit/manuscript` |
| read a reference that is written in another way | `sayswhere/references/reading` | the tests in `tests/unit/references` |
| tell the person something of a reference | `sayswhere/references/telling/doubts.py` | `wording.py`, where all the words stand |
| change how much may differ | `sayswhere/references/comparing/limits.py` | measure it: `python -m tests.measurements.invented` |
| rank the places otherwise | `sayswhere/text/ranking.py` | measure it: `python -m sayswhere corpus` |
| change what the window shows | the script in `sayswhere/window/page/scripts` that draws it, and `style.css` | the walk in `tests/end_to_end/browser` |
| add a language to the window, or mend one | `sayswhere/window/page/languages`: a file for each, English on the left, and its name in `scripts/language.js` | `tests/rules/test_languages.py` says what is missing |
| let another program use SaysWhere | `sayswhere/api.py`: what stands there may be added to, and not changed | `tests/integration/test_api.py` |
| let the page ask for something new | a line in a table of `sayswhere/window/routes.py`, and a method of `review.Document` | `tests/integration/window` |
| change what is kept | `sayswhere/review/home.py`, `choices.py`, `shelf.py` | `moving.py`: old answers have to find their phrases |

## Next

- [How it is built](architecture.md): how these parts work together.
- [Changing SaysWhere](../CONTRIBUTING.md): the way of a change.
- [How it is tested](testing.md): where a test belongs.
