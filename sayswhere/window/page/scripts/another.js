// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (C) 2026 SergeyChere
// The way by hand: which entry a citation means, or another source.

import { button, h, key, note, own } from "./elements.js";
import { t } from "./language.js";
import { askForFile, choose, forget } from "./naming.js";
import { state } from "./state.js";
import { next, putOff } from "./walking.js";

const ADDRESS = /^(https?:|10\.\d)/i;
const SHORT = 2; // letters: with so few only the label of an entry is looked at
const MOST = 8; // entries that are shown

function entry(source) {
  const { label, text } = state.paper.sources[source];
  return button(() => choose({ entry: source }), label && `[${label}] `, own(text));
}

/** The entries of the list that hold every word typed. */
function fitting() {
  const typed = state.typed.trim().toLowerCase();
  if (!typed || ADDRESS.test(typed)) return [];
  const words = typed.split(/\s+/);
  const fits = ({ label, text }) =>
    label.toLowerCase() === typed || (typed.length > SHORT && words.every((word) => text.toLowerCase().includes(word)));
  const all = Object.entries(state.paper.sources).filter(([, one]) => one.listed && fits(one));
  return all.slice(0, MOST).map(([source]) => source);
}

/** The field for a source of the person's own, and the entries that fit what stands in it. */
export function another() {
  const { at, view } = state;
  const under = h("div", { class: "fits" }, (state.fits ?? fitting()).map(entry));
  const field = h("input", {
    type: "text",
    id: "other",
    placeholder: "a number or a name from the list, a DOI, an address, a title",
    spellcheck: "false",
    value: state.typed,
    oninput: () => {
      Object.assign(state, { typed: field.value, fits: null });
      under.replaceChildren(...fitting().map(entry));
    },
    onkeydown: (event) => {
      if (event.key === "Enter" && state.typed.trim()) choose({ said: state.typed });
      if (event.key === "Escape") field.blur();
    },
  });
  const isChosen = at.source && (at.mine || view.given || view.work);
  const label = at.source ? "Another source, or the right DOI of this one" : "Its source";
  return h(
    "div",
    { class: "other" },
    h("label", { for: "other" }, label),
    field,
    under,
    note(
      button(askForFile, at.source ? "Give the source as a file" : "Give it as a file"),
      " or drop a PDF, an EPUB, a Word file or text here",
      at.source ? ", a whole book as well: all phrases that cite it will use it. " : ". ",
      isChosen && button(forget, view.given ? "Take the file back" : "Forget my choice"),
    ),
  );
}

function question({ bare, choose: fit, written }) {
  if (bare) return "This phrase cites nothing that SaysWhere has seen. Name its source, if it needs one.";
  const quoted = `\u201c${written}\u201d`;
  if (!fit?.length) return t`${quoted} looks like a citation and fits no entry of the list. Which source is it?`;
  if (fit.length > 1) return t`More than one entry fits ${quoted}. Which one is it?`;
  if (/\^\d+$/.test(written)) return t`${quoted} may be a power, or cite this entry. Is it the one? If not, go on.`;
  return t`This entry fits ${quoted}, though not in everything the text says. Is it the one?`;
}

/** A citation that fits no entry of the list, or several; or a phrase that cites nothing. */
export function untied() {
  const { at } = state;
  const one = (name, words, does) => button(does, key(name), " ", words);
  return [
    h("p", { class: at.bare ? "note" : "bad" }, question(at)),
    at.choose?.length > 0 && h("div", { class: "fits" }, at.choose.map(entry)),
    another(),
    h(
      "div",
      { class: "keys" },
      h(
        "div",
        { class: "row" },
        !at.bare && one("L", "Later", putOff),
        one("P", "Previous", () => next(true)),
        one("N", "Next", () => next()),
      ),
    ),
  ];
}
