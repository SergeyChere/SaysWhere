// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (C) 2026 The Minga contributors
// What was read of a source, and why there is no text, or no more of it.

export const PARTS = {
  "full text": "the full text",
  abstract: "only the abstract",
  "web page": "a web page, perhaps not the whole paper",
};
const WHY = {
  closed: "The paper is closed: no open copy is known.",
  "only-pdf": "An open copy exists, a PDF.",
  "no-copy": "No open copy was found.",
  "not-asked": "This does not look like a reference, so nothing of it was sent out. Name the source yourself.",
  address:
    "The manuscript gives a web address. Its owner, who may be the author, would see that somebody reads it; your " +
    "e-mail is not sent there.",
  "not-found": "",
  pdf: "It is a PDF that SaysWhere could not read.",
  "refused-robots": "Its site does not let programs read it (robots.txt).",
  "refused-tdm": "Its site reserves the text against reading by programs.",
  "too-little-text": "Its page holds hardly any text.",
  allowance:
    "OpenAlex keeps its text, but the hundred texts that it gives away a day are used up: open the manuscript again " +
    "tomorrow.",
  "site-busy": "Its site asked to come later.",
  "skipped-site-slow": "Its site asks for pauses of more than a minute.",
};
/** The same of the PDF of an open copy. */
const WHY_NO_PDF = {
  ...WHY,
  pdf: "SaysWhere could not read it.",
  read: "SaysWhere found another text there, or hardly more than the abstract.",
};

export function why(what, { outcome, note, barred }) {
  const text = outcome === "read" ? "Its text" : "The source";
  const more = note ? `: ${note}` : "";
  if (what === "error") return `${text} could not be reached${more}. `;
  const said = WHY[what] ?? `${text} could not be read (${note || what}).`;
  if (!said || !barred) return said && `${said} `;
  return `${said} ${WHY_NO_PDF[barred] ?? `SaysWhere could not get it${more}.`} `;
}
