// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (C) 2026 SergeyChere
// One check: a phrase, one of its sources, the places in it, and the keys for an answer.

import { another, untied } from "./another.js";
import { clock } from "./clock.js";
import { copy } from "./copying.js";
import { h, key, link, note, own } from "./elements.js";
import { t } from "./language.js";
import { places } from "./places.js";
import { apart, doubts, openings, reading, unreached } from "./source.js";
import { busy, CONFIRMS, DENIES, glyph, NOWHERE, state } from "./state.js";
import { choiceOfTongue, inTongue, isAnyTurned, turnButton, turnPhrase } from "./translating.js";
import { answer, go, next, putOff, undo } from "./walking.js";

const SHORT = 28; // letters of an entry that has no label
const NO_WORDS = "The manuscript says nothing here in words, so there is nothing to check in the source.";

export function check() {
  const { at, view } = state;
  if (clock.pausedAt) return [h("p", {}, "The clock stands still.")];
  if (!view) return [tabs(), note("\u2026")];
  if (!at.source) return [tabs(), ...claim(), ...untied()];
  if (view.alone) return [...claim(), entry(), h("p", {}, openings()), keys()];
  const found = view.mute ? [note(NO_WORDS)] : [unreached(), apart(), ...places()];
  return [tabs(), ...claim(), entry(), ...doubts(), ...reading(), ...found, keys(), another()];
}

/** The other sources of the same phrase. */
function tabs() {
  const { at, checks, now } = state;
  const own = checks.filter((one) => one.phrase === at.phrase);
  if (own.length < 2) return "";
  const tab = (one, n) => {
    const said = now.answers[one.id];
    const words = `${n + 1}: ${one.source ? labelOf(one.source) : one.written} ${said ? glyph(said) : ""}`;
    return h("button", { class: one.id === at.id ? "on" : "", onclick: () => go(one) }, words);
  };
  return h("div", { class: "tabs" }, own.map(tab));
}

function labelOf(source) {
  const { label, text } = state.paper.sources[source];
  return label ? `[${label}]` : text.slice(0, SHORT) + (text.length > SHORT ? "\u2026" : "");
}

function claim() {
  const { paper, turnedPhrase, view } = state;
  return [
    h(
      "p",
      { class: "claim", translate: "no" },
      view.head && h("span", { class: "head", translate: "no" }, view.head),
      view.text,
    ),
    h(
      "p",
      { class: "tools" },
      link(() => copy(view.text, "The phrase"), "copy"),
      turnButton(turnedPhrase, turnPhrase, "T"),
      isAnyTurned() && choiceOfTongue(),
    ),
    turnedPhrase && inTongue(view.text, paper.language),
  ];
}

function entry() {
  const { label, entry: text, work, called } = state.view;
  return h(
    "p",
    { class: "entry" },
    label && `[${label}] `,
    own(text),
    work && h("div", {}, h("b", {}, "By your choice: "), own(work)),
    called && h("div", {}, t`The work: \u201c${called}\u201d`),
  );
}

function keys() {
  const { at, now, view } = state;
  const one = (name, words, does, said) => {
    const isSaid = said && now.answers[at.id] === said;
    return h("button", { class: isSaid ? "said" : "", onclick: does }, key(name), " ", words);
  };
  const saying = (name, words, said) => one(name, words, () => answer(said), said);
  const answers = [
    saying("1", "Confirms", CONFIRMS),
    saying("2", "Does not confirm", DENIES),
    saying("3", view.places ? "Not among these" : "Not found", NOWHERE),
  ];
  const ways = [
    !at.mute && one("L", now.later.includes(at.id) ? "Not later" : "Later", putOff),
    one("P", "Previous", () => next(true)),
    one("N", "Next", () => next()),
  ];
  return h(
    "div",
    { class: "keys" },
    !at.mute && h("div", { class: "row" }, answers),
    h("div", { class: "row" }, one("U", "Undo", undo), !busy() && ways),
  );
}
