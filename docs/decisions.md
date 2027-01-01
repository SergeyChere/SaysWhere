[SaysWhere](../README.md) › How it decides

# How it decides

> **For** whoever wants to know why SaysWhere says what it says, or wants to change a rule.
>
> **Answers** every question that it asks itself between a file and the report, and where the reviewer decides.

## In short

- Four questions, one after another: what does the manuscript cite, is there such a work, what does the work say, and does it bear the
  phrase out? The last one is the reviewer's alone.
- Every rule is a rule: words, letters, names and numbers are compared. There is no model of a language in it.
- Where two readings are possible, SaysWhere shows both and asks. It takes nothing in silence.

![From the file to the report: what the manuscript cites, whether there is such a work, what it says, and the reviewer's answer](diagrams/decisions.svg)

Yellow is where the reviewer decides, red is what is told as wrong, green is what is settled, grey is what is kept.

## 1. What does the manuscript cite?

What the file itself says goes before what SaysWhere would guess: a link of a PDF that leads to an entry, or a source that Zotero,
Mendeley or EndNote wrote into the field of a citation. Only then the text is read: numbers in brackets or raised, names and years,
labels, notes, titles in quotation marks. A second look goes through the entries that no citation was tied to.

Nothing is dropped in silence. A citation that fits several sources, or none, is counted at the top of the window as not resolved.
What the reviewer says of it holds for every citation that is written the same way.

## 2. Is there such a work?

**Who is asked.** A number (DOI, PubMed, arXiv) leads to a work, or to none, and then doi.org says whether it exists at all. A work
without a number is looked up by the words of its entry at Crossref, and where Crossref has no such work, by its title at arXiv, at
OpenAlex (with a key), at Europe PMC and at Open Library, one after another until one has it (`catalogues.Works`). Open Library is asked
for the ISBN as well, where an entry gives one. When arXiv does not answer, DataCite is asked, which has a record of each of its papers;
and it says what stands under a DOI that Crossref has not given out, a report or a set of data.

**When it is the work.** Nearly all the words of its title stand in the entry, together with its first author, or half of the people
whom the entry names, and its year; or author, journal, year, volume and first page all agree. If the service names no author, the
whole title has to be there, for many works share its first half. Halves of the title are asked for as well as the whole, for a word
of it may be wrong.

**A title and no more**, as a person or another program gives it. All the services are asked, for the first one that has a work with
this title may not have the one that is meant. Its words have to stand in their order, and only what stands behind a colon may be left
out. What the same people have under it is one work, and the first print counts. If others have a work with this very title as well,
SaysWhere takes none of them, and offers them, the most cited first.

**The second look** (`catalogues.LooseSearch`). Crossref is asked for the fifty works of that year, or of the one before or after, that
are most like the entry, and for what its people have published then; arXiv for any words of the title; Open Library for the title
without its author. The letters in which two titles differ are counted (Levenshtein), so that neither a slip of the pen in every other
word nor a word that a PDF has torn in two hides the paper; another word is no slip (`references.is_misspelt`). Where the titles have
nothing in common, it adds up what else agrees: the people, the journal, single words of the title, the year. None of these works is
taken for the one that is meant, since whoever makes up a reference likes to put it together out of several real ones: up to three are
offered, and the reviewer says which it is (`references.offered`).

**The place.** Whatever the title, a journal, a volume, a year and a first page lead to one paper. If that is by others and has another
title, it is told, whether the work itself was found or not. Crossref does not find the papers of the American Physical Society by their
pages, but their DOIs are made of the place (`references.of_physics`). An entry without a title, "Quist, P., et al. 2023, ApJ, 947, 84",
is all place: its journal is asked for all that it has printed in that volume.

**What is told** (`references.wrong_with`, `references.slips`, `references.unfound`):

- *something is wrong*: the work was retracted; its number leads to another work or nowhere; the entry names people who are none of its
  authors, two or more, or over a third of those named; or nobody has a work that the entry says is a paper;
- *a little is otherwise*: one name, a word of the title, the year, authors left out, the journal, or the volume and the page in the
  same journal, unless both may be right (`references.misplaced`);
- *to be looked up by hand*: a book, a report, a page of the web or a paper in another language than English that nobody has, which is no
  reproach.

**When "nobody has it" means something.** Only if a service has the others of its journal and year. So Crossref and Europe PMC are asked
how many papers of that journal and year they have, and for these papers themselves. If the journal is known and that year is not, the
paper is to be looked up by hand; and so it is if none of the services has heard of the journal, which is told. A short name says
nothing, for they may know the journal by its long one. Then the year decides: before 2010 many a paper was not registered anywhere
(`references.seldom_listed`).

**Clues.** What nobody has is looked for on the lists of references of the other sources, which come from Crossref with their records:
the same first author, and three in four words of the title (`references.with_neighbours`). Of 231 such entries of a hundred papers of
arXiv 42 stood there. Europe PMC searches the lists of its papers as well, and is asked who else cites it. One from before December 2022
with the same authors speaks for the reference (`references.cited_before`). Whoever writes a list by hand may mix up two
of its entries, so what one has otherwise than its work is looked for in all the others (`references.mixed_up`).

None of these says that a reference was made up.

## 3. What does the work say?

![The questions in their order, from whether a source may be asked about to whether there is at least an abstract](diagrams/source.svg)

The best kinds of text are asked for first, and the first one that is there is taken. An open copy that is a PDF is taken only if its
first sentences hold the title of the work: what a site offers as the PDF of a paper may be its annex, or a cover. What a site does not
let programs read is not taken by another door either, unless its licence is open.

**The ten places** are found by words alone. The phrase, without its citations, and each sentence of the source become sets of words,
the commonest ones left out: an English word stands there without its ending, a Russian or a Ukrainian one with its first four letters.
For each word that it shares with the phrase a sentence gets ln((N + 1) / n), where N is the number of sentences in the source and n
the number of those that have the word: a rare word tells more than one that stands everywhere. Three things change that:

- a word counts less if the other sources of the manuscript have it as well (`text.scores`), for "result" says nothing of a paper;
- the first sentences of a source count up to three times as much as the others, since what is cited of a paper mostly stands in its
  title and its abstract (`text.nearness`);
- sentences on the page that the author names come first.

## 4. Does it bear the phrase out?

Only the reviewer says. An answer is written down with what it rested on: the phrase, the entry, the quote, the fingerprint of the
source's text, how many places were shown, and when.

## Next

- [How good it is](accuracy.md): what these rules reach, in numbers.
- [How it is built](architecture.md): the parts that ask these questions.
- [Is there such a work?](references.md): the same for a reviewer, in short.
