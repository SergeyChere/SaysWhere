[SaysWhere](../README.md) › How good it is

# How good it is

> **For** whoever wants to know how far to trust SaysWhere.
>
> **Answers** how often the right place is shown, how often a made-up reference is told of, how often a right one is suspected for
> nothing, and what others reach on the same data.

## In short

- **Places**: the right sentence is among the first ten 77 times of 100, and 63 times where the manuscript has its source wrong.
- **References**: of 100 made-up ones 66 are told of as wrong, and of 100 right ones 3 for nothing.
- **Citations**: of the sources that a paper cites, 98 to 100 of 100 are tied to its text.
- All of it was measured on open data, and anybody can measure it again.

## Made-up references

Measured on references out of real papers, each checked by hand (CiteAudit, 2026). Of 100 references each:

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
references; SaysWhere's are from the 2,446 that its rules were not written on. None of the numbers here needs a key of OpenAlex.

On other sets:

| set | made-up or spoilt ones told of | right ones told of for nothing | others |
|---|---|---|---|
| 104 references of three papers, checked by hand (GESIS, 2026) | 28 of 36 | 2 of 68 | RefChecker, the best of six open programs: 34 and 34 |
| 100 made-up ones that GPTZero found in papers of NeurIPS 2025 | 85 | | AtomGPT: 94 |
| 341 journal articles that ChatGPT cited | 126 of 169 | 1 of 172 | |
| a word of the title, an author or the year changed by a program | 75 of 100 | 8 of 100 | GPTZero: 72 and 17; CiteAudit: 97 and 4 |
| 193 right ones, from before the language models | | 5 | |

Of the 341, 14 more, and 9 of the right ones, are "a little otherwise", and 19 more, and 1 of the right ones, are "not found".
Before SaysWhere asked for the other papers of a journal it was 59: that was added after a look at these very totals, so this set is no
test on unseen references any more. Of the 193, 14 have something "a little otherwise", and 77 are "not found".

Right references that a program has spoilt as people do, 200 in each way; the rules were finished while looking at half of these:

- **Mistakes in every third word of the title, and in the names.** The services know 180 of the right originals; of these 171 are
  found or offered, and 4 more are known by the place where they were printed.
- **The journal, volume, pages and year of another paper.** 194 are told of, 178 of them with the journal in which the services have
  the work.
- **Put together out of three**: the people of one, the title of another or halves of two, the place of a third. Something is said to
  be wrong with 196, 3 are "not found", and 1 passes without a word.
- **The DOI or the arXiv number of another one in the same list**, in 853 references out of papers of arXiv. 851 are told of. Before
  0.2.1 it was 785, and the rules were finished while looking at these.

## Places in a source

Measured on 2,441 citations of English biomedical papers that people checked (Citation-Integrity, Sarol and others, 2024): how often a
sentence that they marked is among the first places.

| places shown | 1 | 3 | 5 | 10 | 20 |
|---|---|---|---|---|---|
| times of 100 | 33 | 56 | 65 | 77 | 85 |

Among the first ten it is 81 times of 100 for a citation that is true to its source, 63 for one with an error, and 58 for one that says
the opposite of its source. How much more the beginning of a paper counts was chosen on 70 of its 100 papers; on the other 30 it is 78
times among the first ten.

[Its authors](https://pmc.ncbi.nlm.nih.gov/articles/PMC11231046) let a language model for medicine sort the sentences (BM25 with
MonoT5): of 100 marked sentences it has 40 to 44 among the first ten, with an MRR of 0.31 to 0.33. SaysWhere, on the 20 papers of the
test part, has 44, or 53 if every citation counts alike, with an MRR of 0.47.

What it is in other fields and languages nobody has measured, nor what it is where the browser has translated the phrase first, for a
source in another language than the manuscript. For other languages there is only a small check that words are told apart at all: a
sentence of the Declaration of Human Rights, looked for in another version of it in the same language, found its article first in 95
to 100 cases of 100 (Chinese, Japanese, Persian, Portuguese, Romanian, Tamil, Thai, Urdu).

## Citations of a manuscript

Measured on 200 papers of the Journal of Open Source Software, which says of every citation what it cites. Of the sources cited, 98 of
100 are tied to the text in its PDFs, which cite by author and year. In Word files of the same papers it is all of them with numbers in
square brackets, and 99 of 100 with raised ones. The rest is shown as not resolved, but for one source of 2,703.

A manuscript that LaTeX sets in 44 layouts, and a table in 20, are read without a fault.

## Where a list of references ends

What stands behind a list is the text of the manuscript, and [may not go out](privacy.md). Measured on the lists of the same papers,
each with six paragraphs of another paper right behind it, as plain text, so that only the words tell where it ends: in 7,915 of 7,920
trials the list was read as it is without them. In the other 5 a line or two were taken for more of the last entry, or for one more.

## Works that the manuscript does not cite

"References" names up to ten works that at least three of the cited papers cite, and the manuscript does not. Measured on 71 papers of
arXiv from all its fields: each of their 2,700 references that are at Crossref was taken out in its turn, and 15 of 100 came back among
the ten. Of those that three others of the cited papers cite, 50 of 100 did.

So a work that stands there is one that the cited papers lean on. That none stands there proves nothing: of the cited works that Crossref
knows it has the lists of 83 of 100, and on these the numbers of 79 of 100 references.

## How much faster one is with it

There is no such number yet, for it takes reviewers with manuscripts of their own. Whoever wants to know it starts SaysWhere with `python -m sayswhere --measure`. Then a button "Measure" stands at the top: it picks twenty checks at random; in every
other one the places are shown, in the rest one searches the source oneself. At the end stand the usual seconds of an answer in both
halves (the geometric mean), and how many times faster the places made one. The aim is at least twice.

A second look at every "not found" and at a few other answers tells how many of them stay the same. If nothing moves in the window for
more than three minutes, it asks whether that was a break. The numbers stay on the computer.

## Measuring it again

    python -m sayswhere corpus                  # places: downloads 8 MB once, then takes seconds
    python -m tests.measurements.joss FOLDER    # citations: needs git, pandoc and the network
    python -m tests.measurements.behind FOLDER  # where a list ends: needs git and the network
    python -m tests.measurements.missing FOLDER # what is not cited: needs a hundred PDFs, the network, and an hour or two
    python -m tests.measurements.invented       # references: needs the network, and hours the first time

## Next

- [Is there such a work?](references.md): what the words "wrong", "otherwise" and "not found" stand for.
- [How it is tested](testing.md): the tests that keep it so.
- [How it decides](decisions.md): the rules behind the numbers.
