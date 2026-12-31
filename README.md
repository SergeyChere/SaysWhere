<img src="sayswhere/window/logo.png" alt="SaysWhere" width="400">

# Where's the quote? Shows a reviewer the likeliest places in each cited paper.

SaysWhere is a window for a peer reviewer. Open a manuscript (PDF, Word or text), click a phrase that cites something, and see the
ten places of the cited paper that are closest to it; one more click opens the paper there. Whether the source bears the phrase
out is for you to say: SaysWhere gives no verdicts, and there is no AI in it.

![A manuscript, and beside it the places of the cited paper that are closest to a phrase](docs/check.png)

## Start

Take the file for your system from the [releases](https://github.com/SergeyChere/sayswhere/releases) and open it: the window
appears in your browser, and nothing else is needed. The files are not signed yet, so your system will ask first. Windows: "More
info", then "Run anyway". macOS: "Open Anyway" in System Settings, Privacy & Security. The file for Linux is an archive with one
program.

If there is no file for your system, it takes Python 3.11 or newer, on Windows, macOS or Linux:

    git clone https://github.com/SergeyChere/sayswhere
    cd sayswhere
    python -m sayswhere          # on Windows a double click on sayswhere.cmd does the same

Then it puts the one library it needs (pypdfium2) into `~/.sayswhere` at the first start.

"Quit" at the top right stops SaysWhere. The program from the releases also stops by itself two minutes after its window was
closed. Any browser will do; Chrome jumps to a place in a PDF as well.

At the first start it asks for two things:

- your e-mail, which signs the requests to Crossref, doi.org, Europe PMC, PubMed Central, arXiv, DataCite, Open Library and
  OpenAlex, as they ask for it. The sites where SaysWhere reads the papers do not get it: one of them may be the author's own;
- a key of OpenAlex, free at <https://openalex.org/settings/api>. You can leave it out, but then open copies outside PubMed
  Central and arXiv are hardly ever found. With it SaysWhere finds them and reads them, pages and PDFs, and gets the texts that
  OpenAlex has read out of open PDFs, about a hundred a day.

`python -m sayswhere services` checks that all of them answer.

## What it cannot do

- It compares words, not meanings. The right sentence is among the ten places 77 times of 100, and only 63 times where the
  manuscript has its source wrong, which is where you need it most. That is so for English papers of medicine and biology, which
  it was [measured](#tests) on; what it is in other fields and languages nobody has measured. A source in another language than the
  manuscript shares no words with it.
- It reads only what is open: PubMed Central, arXiv, the pages and the PDFs of open papers, and the texts that OpenAlex keeps. A
  closed paper you open yourself, or you give its file.
- A scanned page is a picture to it, and an old Word file (.doc) it does not open. A table whose cells the file holds column by
  column falls apart into paragraphs.
- It takes some citations for something else, and something else for citations. The number at the top says how many it could not
  tie to a source, and "References" which entries no citation was tied to.

## Check

Drop a manuscript into the window. The sources are read in the background while you read. A check is a phrase and one of its
sources: `1` this place confirms it, `2` the source does not, `3` the place is not among these; `U` takes the last answer back,
`L` puts a phrase off. The arrows pick a place, `Enter` opens the paper there, `C` shows the sentences around it. `Ctrl+C` copies
the phrase, the place and the source, or only the words that you have selected. A row of a table is one phrase, shown with the head
of its table; numbers that stand there without a word are no check.

`T` shows a translation under the phrase and under every place, into the language that you choose. Chrome 138 and Edge 148, or newer
ones, translate by themselves, on your computer; the first time they fetch a dictionary for the two languages, and nothing of the
text goes out. For other browsers, and to compare, "Google Translate" opens the words there: these go to Google, and SaysWhere asks
first where they are the manuscript's. A translation is for reading; answer by the words themselves, for a "not" is easily lost.

In English papers of medicine and biology the right sentence is among the ten places 77 times of 100 (63 times where the manuscript
has its source wrong), and among twenty 85 times. So before you press `3`, `M` shows ten more and `F` finds words of your own in the
whole text of the source. The report says how far it was looked for, never that the source has no such place.

Two hints may stand there; they compare words, and the answer is yours. "Cites another work": the place itself carries a
reference, so the finding may be taken from there; the report says so beside what you confirmed. "The source may be about
something else": of ten or more sources read in the manuscript's language, at least two thirds of the others share more words
with the phrase. It finds 13 of 100 wrong sources in the corpus that `python -m sayswhere corpus` measures it on, so that it is not
there proves nothing. At right ones it hardly ever stands there; but those papers are far from one another, and the sources of one
manuscript are closer, so with yours it will be wrong more often.

At the top stands what could be read of the sources; in the picture it is "full text 4, no text 4". Pale phrases have a source that
could not be opened: open the paper yourself, or give its file, and the places are looked for in it. A book will do
as well: drop its PDF once, and every phrase that cites it has it; one of 800 pages is read in half a minute. A dotted frame is
a citation that could not be tied to a source. You can click any phrase and name its source: a number or a name from the list, a
DOI, an address, a title, or a file. "Report" is your own answers, ready to print or to copy:

![The report: what is wrong with the references, what the source does not confirm, what was not looked at](docs/report.png)

## Is there such a work?

"References" shows what the services that know papers say of the entries themselves, and so does the report:

- **Something is wrong.** The work was retracted. Its DOI does not exist, or it leads to another work. The entry names people who
  are none of the authors. Its journal has printed a paper of other people on that page, which it says also of an entry without a
  title, "Quist et al. 2023, ApJ, 947, 84". Nobody has the paper: neither Crossref nor arXiv, Europe PMC, Open Library, or OpenAlex
  if you have a key. If they have the other papers of its journal and year, SaysWhere looks through them, and says how many there
  are and what stands on the page that the entry gives.
- **A little otherwise than the work itself.** One name, a word of the title, the year, the volume or the page, or the journal: then
  it says where the services have the work.
- **Not found.** That says nothing against a book, a report, a web page, a paper in another language than English, or one of a
  journal and a year of which they have nothing: many are nowhere. Google Scholar is one click away.

What nobody has as it is written is looked for a second time, with more patience: by the title alone, by the people and the year,
and among all that the journal printed in that year. So a paper turns up whose title and names are misspelt, and often one whose
title is told in other words. SaysWhere does not take it by itself, for a language model likes to mix several real papers into one
that never was. It says "Perhaps this one is meant", shows up to three, and you take one of them or none. And if the people, the
journal and pages, or the DOI of an entry are those of another one in the list, it says with which one it may be mixed up.

Of a paper that nobody has, SaysWhere also asks who else cites it, and names the oldest that does. That is a clue where to look
on, and no proof, for a mistake is copied together with a reference. But a paper from before December 2022 has it from no
language model, and then nothing is held against the entry.

A reference that a language model has made up is mostly told in the first two of these. SaysWhere never says that one is made up: it
says who was asked and what the answer was, and you look. When a service does not answer, it says so and asks again.

How often "something is wrong" stands there, and how often it stands there for nothing, was measured on references out of real
papers, each checked by hand (CiteAudit, 2026). Of 100 references each:

| | made-up ones told of | right ones told of | F1 |
|---|---|---|---|
| **SaysWhere**, without AI and without Google | 66 | 3 | 0.71 |
| GPTZero | 72 | 47 | 0.31 |
| GPT-5.2 | 78 | 48 | 0.33 |
| Claude Sonnet 4.5 | 75 | 26 | 0.44 |
| Gemini 3 Pro | 75 | 14 | 0.57 |
| CiteAudit, a language model with Google | 95 | 5 | 0.84 |
| CiteAnchor, a language model with Google | 81 | 2 | 0.84 |

F1 puts both into one number; 1 would be no mistake at all. The numbers of the others are those that the authors of
[CiteAudit](https://arxiv.org/abs/2602.23452) and [CiteAnchor](https://arxiv.org/abs/2610.30355) have published, on all 3,356
references; SaysWhere's are from the 2,446 that its rules were not written on. Where it does worse stands under [Tests](#tests).

## Measure

At the top stands how many checks you answered in the last ten minutes of work. To see what the places are worth, open a
manuscript, wait until its sources are read, and press "Measure": twenty checks are picked at random; in every other one the
places are shown, in the rest you search the source yourself. If nothing moves in the window for more than three minutes, it
asks whether that was a break. At the end you see the usual seconds of an answer in both halves (the geometric mean) and how
many times faster the places made you. The aim is at least twice. A second look at every "not found" and at a few other
answers, with the places and the whole text at hand, tells how many of them stay the same.

Every answer is a line in `~/.sayswhere/answers.jsonl`: the DOI, the quote, the fingerprint of the text, the phrase, the answer,
the hints, when the check was shown and when it was answered.

## What leaves the computer

Only what is needed to find the cited works: the entries of the list of references, or what a reference manager wrote, and the
numbers of works (DOI, PubMed, arXiv, OpenAlex). They go to the services named above, which are asked one after another until one
knows the work. Of the rest of the manuscript nothing goes out unasked. A source that the text or a footnote describes in words, an
interview, say, or the title of another paper, is shown to you first in exactly the words that would go there, and goes only if you
say so. The manuscript, its phrases, your answers and the files that you give stay in `~/.sayswhere`. A translation is made by your
browser on this computer; only if you press "Google Translate" do the words beside it go to Google. A browser that is set to
translate every English page is told to leave this window alone, for it would send the page to its maker.

The window is served to this computer alone, and it opens with a key made anew at every start, so that nobody else with an
account on the computer can look into it. Your own browsers get the key by themselves. If the window says that it is locked, the
system has not said that the browser is yours: start SaysWhere once more, without stopping it.

A web address that the manuscript itself gives may belong to its author, who would see that somebody reads it: SaysWhere opens it
only when you say so. No site gets your e-mail, neither this one nor that of an open copy. robots.txt and TDMRep are kept to; a
site gets one page at a time, with 10 seconds between two. What a site says to the crawlers that train AI is not said to SaysWhere,
which has no AI in it.

## Tests

`python -m unittest` takes seconds and no network; `python tests/browser.py` walks the reviewer's way in Chrome; `python
tests/latex.py` reads a manuscript in 44 layouts and a table in 20.

`python tests/joss.py` reads 200 papers of the Journal of Open Source Software, which says of every citation what it cites. Of
the sources cited, 98 of 100 are tied to the text in its PDFs, which cite by author and year. In Word files of the same papers
it is all of them with numbers in square brackets and 99 of 100 with raised ones. The rest is shown as not resolved, but for one
source of 2,703.

`python -m sayswhere corpus` measures, on 2,441 citations of English biomedical papers that people checked (Citation-Integrity,
Sarol and others, 2024), how often a sentence that they marked is among the first 1, 3, 5, 10 and 20 places: 33, 56, 65, 77 and 85
times of 100. Among the first ten it is 81 times of 100 for a citation that is true to its source, 63 for one with an error, and 58
for one that says the opposite of its source. How much more the beginning of a paper counts was chosen on 70 of its 100 papers; on the
other 30 it is 78 times among the first ten. [Its authors](https://pmc.ncbi.nlm.nih.gov/articles/PMC11231046) let a language model for
medicine sort the sentences (BM25 with MonoT5): of 100 marked sentences it has 40 to 44 among the first ten, with an MRR of 0.31 to
0.33. SaysWhere, on the 20 papers of the test part, has 44, or 53 if every citation counts alike, with an MRR of 0.47.

`python tests/invented.py` measures the check of the references, on six open sets of real and made-up ones, beside what others have
published on the same sets, and on what a program makes of right references. It takes a network and, the first time, some hours.
Besides the table above, and all without a key of OpenAlex:

- Three papers whose 104 references were checked by hand (GESIS, 2026): something is said to be wrong with 28 of the 36 made-up ones
  and with 2 of the 68 right ones. Of six open programs that were tried on them, RefChecker tells of the most, 34 and 34.
- 100 made-up references that GPTZero found in papers of NeurIPS 2025: with 85. AtomGPT tells of 94.
- 341 journal articles that ChatGPT cited: with 126 of the 169 made-up ones and 1 of the 172 right ones; 14 more, and 9 of the right
  ones, are told of as "a little otherwise", and 19 more, and 1 of the right ones, are only "not found". Before SaysWhere asked for
  the other papers of a journal it was 59: that was added after a look at these very totals, so this set is no test on unseen
  references any more.
- References in which a program has changed a word of the title, an author or the year: of 100, 75 are told of, mostly as "a little
  otherwise", and 8 of 100 that it left alone. GPTZero tells of 72 and 17, CiteAudit of 97 and 4.
- 193 right references out of papers of every field from before the language models: something is said to be wrong with 5 of them for
  nothing, 14 have something "a little otherwise" than the services, and 77 are "not found".
- Right references that a program has spoilt as people do, 200 in each way; the rules were finished while looking at half of these.
  With mistakes in every third word of the title and in the names: the services know 180 of the right originals; of these 171 are
  found or offered, 4 more are known by the place where they were printed. With the journal, the volume, the pages and the year of
  another paper: 194 are told of, 178 of them with the journal in which the services have the work. Put together out of three, the
  people of one, the title of another or halves of two, the place of a third: something is said to be wrong with 196, 3 are "not
  found", and 1 passes without a word.

[docs/architecture.md](docs/architecture.md) shows in diagrams how SaysWhere works inside, [CONTRIBUTING.md](CONTRIBUTING.md)
says how to change it, [SECURITY.md](SECURITY.md) how to report a hole, [RELEASE.md](RELEASE.md) how the files for the releases
are made.

SaysWhere began as a part of Minga. Licence: AGPL-3.0-only.
