// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (C) 2026 SergeyChere
// The places of a source that are closest to the phrase, and the field for words of the person's own.

import { copy, selected } from "./copying.js";
import { AWAY, button, byId, h, key, link, note, own } from "./elements.js";
import { t } from "./language.js";
import { lookInItsTongue } from "./loading.js";
import { state } from "./state.js";
import { inTongue, named, turnButton, turnPlace } from "./translating.js";
import { further, search } from "./walking.js";

const MOST = 50; // sentences that are shown of those with the person's words

/** The list anew, and no more of the panel: another place was picked, or its neighbours are shown. */
export function redraw() {
  const list = byId("panel").querySelector("ol.places");
  if (!list) return;
  list.replaceChildren(...state.view.places.map(shown));
  list.children[state.place].scrollIntoView({ block: "nearest" });
}

export function step(by) {
  const { places } = state.view ?? {};
  if (!places?.length) return;
  state.place = Math.min(Math.max(state.place + by, 0), places.length - 1);
  redraw();
}

export function showNeighbours() {
  state.near = !state.near;
  redraw();
}

function pick(n, event) {
  if (selected()) {
    event.preventDefault(); // these words are to be copied, and nothing opened
    return;
  }
  state.place = n;
  redraw();
}

/** Its words, those marked that the phrase has as well. */
function marked({ text, words }) {
  let done = 0;
  const pieces = words.flatMap(([from, to]) => {
    const both = [text.slice(done, from), h("mark", { translate: "no" }, text.slice(from, to))];
    done = to;
    return both;
  });
  return [...pieces, text.slice(done)];
}

function opening(one, n) {
  const onclick = (event) => pick(n, event);
  if (!one.opens) return h("span", { class: "say", onclick }, own(marked(one)));
  const title = "Open the source at this place";
  return h("a", { href: one.opens, ...AWAY, title, draggable: "false", onclick }, own(marked(one)));
}

function pageOf({ page, number, named }) {
  if (page == null && !number) return "";
  const printed = number && Number(number) !== page + 1 ? t` (printed ${number})` : "";
  const said = page == null ? number : `${page + 1}${printed}`; // an EPUB has none but those of the printed book
  return t`page ${said}${named ? ", which the author names" : ""}`;
}

function tools(one, n, isNear, isTurned) {
  const neighbours = () => {
    Object.assign(state, { near: !(state.near && state.place === n), place: n });
    redraw();
  };
  const turn = () => {
    state.place = n;
    turnPlace(one);
  };
  const title = "It carries a reference: the finding may be taken from there";
  return h(
    "small",
    {},
    pageOf(one),
    one.relays && h("span", { class: "hint", title }, "cites another work"),
    link(neighbours, isNear ? "hide the neighbours" : "its neighbours"),
    link(() => copy(one.text, "The place"), "copy"),
    turnButton(isTurned, turn),
  );
}

function shown(one, n) {
  const isOn = n === state.place;
  const isNear = state.near && isOn;
  const isTurned = state.turnedPlaces.has(one.n);
  const turned = (words) => isTurned && inTongue(words, state.view.language);
  const beside = (words) => isNear && words && [h("p", { class: "near", translate: "no" }, words), turned(words)];
  const [before, behind] = one.around;
  return h(
    "li",
    { class: isOn ? "on" : "", "data-place": n },
    beside(before),
    opening(one, n),
    turned(one.text),
    beside(behind),
    tools(one, n, isNear, isTurned),
  );
}

export function places() {
  const { view } = state;
  if (!view.places) return [];
  const none = view.said
    ? "No sentence has all these words; try fewer, or their beginnings."
    : "No sentence of the source shares a word with the phrase.";
  const list = h("ol", { class: "places" }, view.places.map(shown));
  return [view.foreign && inItsTongue(), !view.places.length && h("p", {}, none), list, ...looking()];
}

/** What is told of a source in another language. */
function inItsTongue() {
  const { unturned, view } = state;
  const its = t`The source is in ${named(view.language)}. `;
  if (view.turned) {
    return note(
      its,
      t`The places are those closest to the phrase as your browser translates it: \u201c${view.turned}\u201d`,
    );
  }
  if (!unturned) return note(its, "Your browser is translating the phrase\u2026");
  const words = "SaysWhere compares words, so without a translation of the phrase these places may be anything. ";
  return h("p", { class: "hint" }, its, words, unturned, " ", link(lookInItsTongue, "Try again"));
}

/** What there is to do before "not among these": further places, and the whole text. */
function looking() {
  const field = h("input", {
    type: "text",
    id: "find",
    value: state.sought,
    placeholder: "words to find in its whole text",
    spellcheck: "false",
    onkeydown: (event) => {
      if (event.key === "Enter") search(field.value);
      if (event.key === "Escape") field.blur();
    },
  });
  return [state.view.said ? foundNote() : closestNote(), h("div", { class: "find" }, key("F"), field)];
}

function foundNote() {
  const { places: found, size } = state.view;
  const many = found.length === MOST ? t`The first ${MOST}` : found.length;
  const back = link(() => search(""), "Back to the closest places");
  return note(t`${many} of its ${size} sentences have these words. `, back);
}

function closestNote() {
  const { places: found, size, likely, more, foreign } = state.view;
  if (found.length < state.count && size > found.length) {
    return note(t`Of its ${size} sentences no other shares a word with the phrase.`);
  }
  const odds = t`In English papers of medicine and biology the right one is among the first ten about ${likely[10]} times of
      100, but ${likely.wrong} where the manuscript has its source wrong; among the first twenty ${likely[20]}.`;
  return note(
    t`The ${found.length} closest of its ${size} sentences. ${size > found.length && !foreign ? odds : ""} `,
    more && button(further, key("M"), " Show ten more"),
  );
}
