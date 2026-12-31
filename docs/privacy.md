[SaysWhere](../README.md) › What stays and what leaves

# What stays and what leaves

> **For** a reviewer who answers for a confidential manuscript, and for an editor who has to allow the tool.
>
> **Answers** what goes out of the computer, to whom, and how it is made sure that nothing else does.

## In short

- The manuscript, its phrases, your answers and the files that you give stay on your computer.
- What goes out is what is needed to find the cited works: the entries of the list of references and the numbers of works. Any other
  words go out only when you have seen them and say yes.
- Without an e-mail nothing goes out at all: you give the cited papers as files.
- There is no server of ours. SaysWhere runs on your computer and speaks only to the services and sites named here.

![The manuscript, its phrases and the answers stay; the entries of the list and numbers of works go to the services that know papers; anything else only after a yes](diagrams/privacy.svg)

## Who gets what

| who | gets | does not get |
|---|---|---|
| Crossref, doi.org, Europe PMC, PubMed Central, arXiv, DataCite, Open Library, OpenAlex | an entry of the list of references, or a part of it, or the number of a work; your e-mail, as they ask for it; OpenAlex also your key | any phrase of the manuscript, its title, who sent it to you |
| the sites of open papers | the address of a page of theirs, and that SaysWhere asks for it | your e-mail, or for which manuscript it is |
| the site of a paper that you open with a click | what any site sees of a browser | the words of the place: they stand behind the `#` of the address, which the browser keeps |
| Google and Google Scholar | the title of a reference that nobody has, if you press the link to look for it there | anything else |
| us | nothing: there is no such address in the program | |

"References" names works that several of the cited papers cite, and the manuscript does not. Crossref is asked for their titles, up to
fifteen at a time, by numbers that it has given out itself.

pypi.org and GitHub are asked as well, and neither hears of a manuscript: the first for the one library that SaysWhere needs, at the
first start from the source code, the second by `python -m sayswhere corpus`, for the citations that it is measured on. A link on the first
page leads to GitHub too, for whoever wants to tell of a fault. What is written there is public.

## What goes out only after a yes

- **Words of the text that describe a source**: an interview in a footnote, the title of another paper. You see the very words first.
- **A web address that the manuscript gives.** It may belong to the author, who would see that somebody reads it.

A translation is made by your browser, on this computer: nothing of it goes out. A browser that is set to translate every English page
by itself is told to leave the window and the report alone, for it would send them to its maker.

## Without the network

Leave the e-mail empty on the first page, or delete it there. From then on nobody is asked for anything: you give the cited papers as
files, and the places in them are shown as always. What was read before stays. Whether a cited work exists SaysWhere cannot tell you
then, and the report says that it was not looked up.

A link still opens in your browser when you click it, and the first start from the source code fetches the one library that SaysWhere
needs.

## How it is made sure

- **Without an e-mail** the part of the program that asks is not even there (`sayswhere/review/home.py`). A test runs a whole review so
  and counts the connections: none (`tests/integration/review/test_without_email.py`).
- **The window** answers at 127.0.0.1 only, only to its own page, and only with a key that is made anew at every start. Its page may
  load nothing from anywhere else, and run nothing but its own files, so that no words of a manuscript can ever act as a program.
- **Three places** in the code can speak to the outside: `net/request.py` (sites), `catalogues/services/service.py` (services) and
  `commands/corpus.py` (the measurement). A test fails when a fourth one appears, or a service that is not named here
  (`tests/rules/test_outgoing.py`).
- **Where the list ends**, the text goes on: thanks, methods, the addresses of the authors. So a line is more of the last entry only
  if something says so: a comma left open, half an address, the place on the page, more entries below. With paragraphs of real papers
  right behind real lists, this went wrong in 1 trial of 1,000: then a line or two of the text went out with the last entry
  ([how it was measured](accuracy.md#where-a-list-of-references-ends)).
- **Other tests** open manuscripts, such texts behind their lists as well, and read every request that goes out: each holds an entry
  of the list or a number, and nothing else (`tests/integration/review/test_review.py`).
- **What is kept** stands in `~/.sayswhere`, which nobody else on the computer can open. "Remove" on the first page deletes a
  manuscript there with all that was kept of it: the file, your answers in it, the files that you gave and what was read of its
  sources. The report is yours to keep, if you have printed or copied it.
- **The browser** is told to keep nothing of what the window shows. The title of its tab does not name the manuscript, for browsers
  keep titles in their history, and one that you are signed in to may copy them to its maker.
- **What a site forbids** to programs is not read: robots.txt and TDMRep are kept to, and a site gets one page at a time, with ten
  seconds between two.

You can see it for yourself: the code is open, and a program that watches the network, such as Wireshark, shows whom SaysWhere asks.

## What it does not protect from

Programs that run under your own name, an administrator of the computer, and a tunnel that leads from outside to the window.

Now and then a line behind the list of references will be taken for more of its last entry, and go out with it. Where not even that
may happen, work without an e-mail.

## Next

- [Reporting a hole](../SECURITY.md): what to do if you find one.
- [How it is built](architecture.md): the parts, and what each of them talks to.
- [Checking a manuscript](using.md): the window and its keys.
