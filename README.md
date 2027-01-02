<img src="sayswhere/window/page/logo.png" alt="SaysWhere" width="400">

# Where's the quote? Shows a reviewer the likeliest places in each cited paper.

SaysWhere is a window for a peer reviewer. Open a manuscript (PDF, Word or text), click a phrase that cites something, and see the
ten places of the cited paper that are closest to it; one more click opens the paper there. It also says which references lead to no
work, or to another one. Whether a source bears a phrase out is for you to say: SaysWhere gives no verdicts, and there is no AI in it.

> [!NOTE]
> SaysWhere is still under review. Go ahead and use it, but small bugs are possible! If you meet one,
> [tell me](https://github.com/SergeyChere/sayswhere/issues).

![A manuscript, and beside it the places of the cited paper that are closest to a phrase](docs/check.png)

## What stays on your computer

| of a manuscript | where it goes |
|---|---|
| its text, its title, the name of its file | nowhere |
| your answers and the report | nowhere |
| the cited papers that you give as files | nowhere |
| a translation of a phrase | nowhere: your browser makes it, on your computer |
| the entries of its list of references | to services such as Crossref, so that the cited works can be found |
| words of the text that describe a source, a web address in it | nowhere, unless you have seen them and say yes |

**Without an e-mail nothing goes out at all.** Leave it empty and give the cited papers as files: the places are shown without one
connection to the network. There is no account and no server of ours. "Remove" deletes a manuscript together with your answers in it.
Tests keep it so: [what stays and what leaves](docs/privacy.md).

## Start

Take the file for your system from the [releases](https://github.com/SergeyChere/sayswhere/releases) and open it. The window appears,
and nothing else is needed: on Windows it is one of its own if you use Chrome or Edge, otherwise a tab of your browser. The files are
not signed yet, so your system will ask first. Windows: "More info", then "Run anyway". macOS: "Open Anyway" in System Settings,
Privacy & Security. The file for Linux is an archive with one program, and nothing is asked there:

    tar xzf SaysWhere-*-linux-x64.tar.gz
    sayswhere/sayswhere

If there is no file for your system, it takes Python 3.11 or newer, on Windows, macOS or Linux:

    git clone https://github.com/SergeyChere/sayswhere
    cd sayswhere
    python -m sayswhere          # on Windows a double click on sayswhere.cmd does the same

Then it puts the one library it needs (pypdfium2) into `~/.sayswhere` at the first start. At the first start it asks for two things:

- your e-mail, which signs the requests to the services that know papers, as they ask for it. The sites where SaysWhere reads the
  papers do not get it: one of them may be the author's own. Without it nobody is asked for anything;
- a key of OpenAlex, free at <https://openalex.org/settings/api>. You can leave it out, but then open copies outside PubMed
  Central and arXiv are hardly ever found.

`python -m sayswhere services` checks that all of them answer. "Quit" at the top right stops SaysWhere; the program from the releases
also stops by itself two minutes after its window was closed. Any browser will do; Chrome jumps to a place in a PDF as well, and
Chrome and Edge translate a phrase and its places on your computer. The window itself speaks English, German, Spanish, French, Russian
and Chinese.

## A minute with it

1. Drop a manuscript into the window. The cited works are looked up and read while you read.
2. Click a phrase, or press `N`. `Enter` opens the paper at the place that is picked.
3. `1` this place confirms the phrase, `2` the source does not, `3` the place is not among these.
4. "References" says what is wrong with the references themselves, and which works the cited papers lean on, though the manuscript does
   not cite them. "Report" is your own answers, ready to print or to copy:

![The report: what is wrong with the references, what the source does not confirm, what was not looked at](docs/report.png)

All the keys, and what to do where it is stuck: [Checking a manuscript](docs/using.md).

## How good it is

| | of 100 |
|---|---|
| the right sentence is among the ten places shown | 77 |
| the same, where the manuscript has its source wrong | 63 |
| made-up references that are told of as wrong | 66 |
| right references that are told of as wrong, for nothing | 3 |

Measured on open data, English papers for the most part, and anybody can measure it again: [how, and on what](docs/accuracy.md).

## What it cannot do

- It compares words, not meanings. Where a source is in another language than the manuscript, your browser has to translate the phrase
  first: Chrome and Edge do, on your computer.
- It reads only what is open: PubMed Central, arXiv, the pages and the PDFs of open papers, and the texts that OpenAlex keeps. A
  closed paper you open yourself, or you give its file.
- A scanned page is a picture to it, and it opens neither an old Word file (.doc) nor a protected e-book. A table whose cells the
  file holds column by column falls apart into paragraphs.
- It takes some citations for something else, and something else for citations. The number at the top says how many it could not
  tie to a source, and "References" which entries no citation was tied to.

## Documents

| if you want to | read |
|---|---|
| check a manuscript | [Checking a manuscript](docs/using.md) |
| know what is said of the references | [Is there such a work?](docs/references.md) |
| know who gets to see what | [What stays and what leaves](docs/privacy.md) |
| know how far to trust it | [How good it is](docs/accuracy.md) |
| know why it says what it says | [How it decides](docs/decisions.md) |
| know what it is made of | [How it is built](docs/architecture.md) |
| find something in the code | [Where things are](docs/repository.md) |
| run the tests, or write one | [How it is tested](docs/testing.md) |
| change something | [Changing SaysWhere](CONTRIBUTING.md) |
| make a release | [Making a release](RELEASE.md) |
| tell of a hole | [Reporting a hole](SECURITY.md) |

SaysWhere began as a part of Minga. Licence: AGPL-3.0-only.
