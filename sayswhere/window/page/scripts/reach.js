// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (C) 2026 SergeyChere
// How far the manuscript can be checked: what there is to read for its phrases, and which of them rest on nothing sure.

import { h, link, note } from "./elements.js";
import { t } from "./language.js";
import { state } from "./state.js";
import { through } from "./walking.js";

/** The kinds of phrases, by the best that could be read of their sources: how each is called, what to do about it, and
 * whether the person may want to see them one by one. */
const READ = [
  ["whole", "the whole text of a source"],
  ["part", "an abstract or a page of the web alone", "The paper itself may say more."],
  ["nothing", "nothing", "Open the papers yourself, or give their files.", true],
  ["coming", "a source is still looked for"],
  ["untied", "a citation that is tied to no source", "", true],
];
const UNSURE = [
  ["wrong", "a reference with something wrong", "bad"],
  ["unfound", "works that were not found"],
];

export function reach() {
  const found = state.now.reach;
  const citing = READ.reduce((sum, [kind]) => sum + found[kind].length, 0);
  if (!citing) return [];
  return [
    h("h3", {}, "How far it can be checked"),
    h("p", {}, t`${citing} phrases cite something. What SaysWhere could read for them:`),
    h("ul", { class: "reach" }, READ.map(read)),
    ...UNSURE.map(unsure),
  ];
}

const shown = (phrases) => link(() => through(phrases), phrases.length);

function read([kind, what, advice, isShown]) {
  const phrases = state.now.reach[kind];
  if (!phrases.length) return "";
  return h("li", {}, what, ": ", isShown ? shown(phrases) : `${phrases.length}`, advice && note(advice));
}

function unsure([kind, what, look]) {
  const phrases = state.now.reach[kind];
  return phrases.length > 0 && h("p", { class: look }, t`Phrases that rest on nothing but ${what}: `, shown(phrases));
}
