[SaysWhere](README.md) › Reporting a hole

# Reporting a hole

> **For** whoever has found a way by which something could reach somebody whom it should not.
>
> **Answers** how to tell of it, which versions get corrections, and what is promised.

## In short

- Please do not open a public issue. Report it here on GitHub in private: the tab "Security" of this repository, then "Report a
  vulnerability".
- Leave real manuscripts out of the report.
- Only the newest version gets corrections.

## What counts

SaysWhere handles manuscripts that are under review. A hole is any way by which a manuscript, its phrases, an answer or a key could
reach anybody else, or by which a web site or another person of the computer could use the window.

## What SaysWhere promises

- Of a manuscript only the entries of its list of references and the numbers of works go out unasked; anything else only after
  the person has seen the words and says so. Without an e-mail nothing goes out at all.
- The person's e-mail goes to Crossref, doi.org, Europe PMC, PubMed Central, arXiv, DataCite, Open Library and OpenAlex, and to no
  site whose pages are read.
- The window answers at 127.0.0.1 only, only to its own page, and only with a key that is made anew at every start. The key goes
  to the browser that SaysWhere opens, and to one that the system says is the same person's (on Windows: that runs in the same
  session); to nobody else on the computer.
- What is kept stays in the person's own folder, `~/.sayswhere`, which nobody else on the computer can open.

It does not protect from programs that run under the person's own name, nor from what comes through such a program (a tunnel that
leads to port 8425, say), nor from an administrator of the computer.

## Next

- [What stays and what leaves](docs/privacy.md): who gets what, and how it is made sure.
- [How it is built](docs/architecture.md): the parts, and what each of them talks to.
