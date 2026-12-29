# Where's the quote? Shows a reviewer the likeliest places in each cited paper.

waldoc is a window for a peer reviewer. Open a manuscript (PDF, Word or text), click a phrase that cites something, and see the
ten places of the cited paper that are closest to it. One more click opens the paper at that place. Whether the source bears the
phrase out is yours to decide: waldoc gives no verdicts and has no AI in it.

**In progress: the window is not here yet.** What works today is the reading of manuscripts and of sources, with its tests, and the
commands `services` and `corpus`.

## Start

It needs Python 3.11 or newer, on Windows or Linux.

    git clone https://github.com/SergeyChere/waldoc
    cd waldoc
    python -m waldoc          # on Windows a double click on waldoc.cmd does the same

At the first start it puts the one library it needs (pypdfium2) into `~/.waldoc` and asks for two things:

- your e-mail. It signs the requests to Crossref, Europe PMC, arXiv, OpenAlex and the sites of open papers, as they ask;
- a key of OpenAlex, free at <https://openalex.org/settings/api>. You can leave it out, but then open copies outside PubMed
  Central and arXiv are hardly ever found.

`python -m waldoc services` checks that all of them answer.

## What leaves the computer

Only what is needed to find the cited works: their identifiers, titles and entries of the list of references. The manuscript,
its phrases, your answers and the files that you give stay in `~/.waldoc`, and the window is served to this computer alone.
robots.txt and TDMRep are kept to; a site gets one page at a time, with 10 seconds between two.

## Tests

`python -m unittest` runs in seconds, without a network. `python -m waldoc corpus` measures, on 2,441 citations that people
checked (Citation-Integrity, Sarol and others, 2024), how often a sentence they marked is among the first 1, 3, 5, 10 and 20
places: 24, 39, 48, 61 and 76 of 100.

waldoc began as a part of Minga. Licence: AGPL-3.0-only.
