// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (C) 2026 SergeyChere
// The first page: the manuscripts, the e-mail and the key.

import { quitButton } from "./closing.js";
import { AWAY, byId, h, LOGO, link, own } from "./elements.js";
import { choose, LANGUAGES, language, t } from "./language.js";
import { droppable, open } from "./manuscript.js";
import { say, tried } from "./messages.js";
import { ask } from "./server.js";
import { state } from "./state.js";

const CODE = "https://github.com/SergeyChere/sayswhere";
const KEY = "https://openalex.org/settings/api";
const KINDS = ".pdf,.docx,.txt,.md";

export const start = tried(async () => {
  Object.assign(state, { paper: null, now: null, at: null, view: null });
  location.hash = "";
  const known = await ask("state");
  const isFirst = !known.email && !known.documents.length;
  const shelf = h("div", { class: "box" }, dropping(), manuscripts(known.documents));
  const settings = settingsOf(known, isFirst);
  byId("top").replaceChildren(
    h("b", {}, LOGO),
    h("span", { class: "name" }, "Where's the quote?"),
    h("div", { class: "rest" }, choiceOfLanguage(), quitButton()),
  );
  byId("main").className = "start";
  byId("main").replaceChildren(...(isFirst ? [settings, shelf] : [shelf, settings]), program(known));
});

function choiceOfLanguage() {
  const options = Object.entries(LANGUAGES).map(([one, name]) =>
    h("option", { value: one, selected: one === language(), translate: "no" }, name),
  );
  const onchange = tried(async (event) => {
    await choose(event.target.value);
    await start();
  });
  return h("select", { title: "The language of this window", onchange }, options);
}

const program = ({ version, folder }) =>
  h(
    "p",
    { class: "note about" },
    t`SaysWhere ${version}, free software under AGPL-3.0: `,
    h("a", { href: CODE, ...AWAY }, CODE.replace("https://", "")),
    t`. Your manuscripts and answers are in ${folder}. Something does not work? `,
    h("a", { href: `${CODE}/issues/new/choose`, ...AWAY }, "Tell of it"),
    ", without a word of a manuscript that is under review: what stands there is public.",
  );

// the manuscripts

const add = tried(async (file) => {
  say("Reading the file\u2026", 600);
  const { id } = await ask("documents", file, file.name);
  say("");
  await open(id);
});

function dropping() {
  const field = h("input", {
    type: "file",
    hidden: true,
    accept: KINDS,
    onchange: () => field.files[0] && add(field.files[0]),
  });
  const box = h(
    "div",
    { class: "drop" },
    h("p", {}, "Drop a manuscript here: a PDF, a Word file (.docx) or text"),
    h("button", { class: "main", onclick: () => field.click() }, "Choose a file"),
    field,
  );
  droppable(box, add);
  return box;
}

const remove = tried(async ({ id, name }) => {
  const sure = confirm(
    t`Remove \u201c${name}\u201d? It is deleted here for good, with your answers in it and the files that you gave. The
      report, printed or copied, is yours to keep.`,
  );
  if (!sure) return;
  await ask(`documents/${id}/remove`, { sure });
  await start();
});

function manuscripts(all) {
  if (!all.length) return "";
  const title = "Delete the manuscript, what was read for it, and your answers in it";
  const row = (one) =>
    h(
      "div",
      {},
      link(() => open(one.id), own(one.name)),
      h("span", { class: "note" }, t`${one.answers} answered`),
      h("button", { title, onclick: () => remove(one) }, "Remove"),
    );
  return h("div", { class: "papers" }, h("h3", {}, "Manuscripts on this computer"), all.map(row));
}

// the e-mail and the key

const WHAT_GOES_OUT =
  "SaysWhere looks up the cited works at Crossref, doi.org, Europe PMC, PubMed Central, arXiv, DataCite, Open Library " +
  "and OpenAlex and reads open papers at their sites. These services ask that every request carry an e-mail; the sites " +
  "do not get it. What goes out is the entries of the list of references; of the rest of the manuscript nothing does, " +
  "unless you have seen the words and say so.";
const WITHOUT = "Or leave the e-mail empty: then nothing goes out at all, and you give the cited papers as files.";
const WHY_A_KEY =
  ". Without it, open copies outside PubMed Central and arXiv are hardly ever found; with it, SaysWhere finds them and " +
  "reads them, pages and PDFs, and gets the texts that OpenAlex has read out of open PDFs, a hundred a day.";

function summaryOf({ email, key }, isFirst) {
  if (isFirst) return "Before the first manuscript";
  if (!email) return "Without an e-mail: nobody is asked for anything";
  return t`Requests are signed ${email}; OpenAlex key: ${key ? "saved" : "none"}`;
}

function settingsOf(known, isFirst) {
  const email = emailField(known.email);
  const key = keyField(known.key);
  const save = tried(async (event) => {
    event.preventDefault();
    await ask("settings", { email: email.value, key: key.value });
    await start();
    say("Saved on this computer");
  });
  const address = h("a", { href: KEY, ...AWAY }, KEY.replace("https://", ""));
  const form = h(
    "form",
    { onsubmit: save },
    h("label", {}, "Your e-mail", email),
    h("label", {}, "OpenAlex key, free at ", address, WHY_A_KEY, key),
    h("button", { class: "main", type: "submit" }, "Save"),
  );
  const summary = h("summary", {}, summaryOf(known, isFirst));
  return h("details", { class: "box", open: isFirst }, summary, h("p", {}, WHAT_GOES_OUT), h("p", {}, WITHOUT), form);
}

function emailField(value) {
  const placeholder = "empty: nobody is asked for anything";
  return h("input", { type: "email", value, placeholder, autocomplete: "email", id: "email" });
}

/** `value`: of a key that is kept, dots and its last letters. */
function keyField(value) {
  const placeholder = "you can leave it out";
  const onfocus = (event) => event.target.select();
  const typed = { type: "text", autocomplete: "off", spellcheck: "false" };
  return h("input", { ...typed, value, placeholder, id: "key", onfocus });
}
