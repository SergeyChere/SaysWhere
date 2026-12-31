// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (C) 2026 SergeyChere
// Translating: the browser does it, on this computer, and nothing goes out.

import { h, key, note } from "./elements.js";
import { language, spoken, t } from "./language.js";
import { say } from "./messages.js";
import { draw, picked, state } from "./state.js";

// those of Chrome and Edge
const TONGUES = (
  "ar bg bn cs da de el en es fi fr he hi hr hu id it ja kn ko lt mr nl no pl pt ro ru sk sl sv ta te th tr uk vi zh " +
  "zh-Hant"
).split(" ");
const nameOf = (tongue, into = tongue) => new Intl.DisplayNames([into], { type: "language" }).of(tongue);
export const named = (tongue) => nameOf(tongue, language()); // in the language of the window
const translators = new Map(); // by their languages
const translations = new Map(); // by their languages and words

// the language into which is translated

const KEPT = "tongue";
let chosen = kept();

function kept() {
  try {
    return localStorage.getItem(KEPT) || "";
  } catch {
    return "";
  }
}

function choose(tongue) {
  chosen = tongue;
  try {
    localStorage.setItem(KEPT, tongue);
  } catch {
    // it is asked again another time
  }
  draw();
}

/** The one that the person has chosen, or the first of the browser's own that is not that of both texts. */
function tongueInto() {
  if (chosen) return chosen;
  const { paper, view } = state;
  const said = [paper.language, view.language || paper.language];
  const own = [language(), ...navigator.languages].map((one) => one.split("-")[0]);
  return own.find((one) => TONGUES.includes(one) && said.some((other) => other !== one)) || "";
}

export function choiceOfTongue() {
  const into = tongueInto();
  const options = TONGUES.map((one) => h("option", { value: one, selected: one === into }, nameOf(one)));
  return h(
    "select",
    { title: "The language to translate into", onchange: (event) => choose(event.target.value) },
    !into && h("option", { value: "" }, "choose a language"),
    options,
  );
}

// what is shown in translation

export const isAnyTurned = () => state.turnedPhrase || state.turnedPlaces.size > 0;

export function turnPhrase() {
  state.turnedPhrase = !state.turnedPhrase;
  draw();
}

export function turnPlace({ n }, on = !state.turnedPlaces.has(n)) {
  if (on) state.turnedPlaces.add(n);
  else state.turnedPlaces.delete(n);
  draw();
}

/** The phrase, if it is in another language, and the place that is picked; both are hidden again if both are shown. */
export function turnBoth() {
  const place = picked();
  const isForeign = (state.paper.language || "en") !== tongueInto();
  const on = (isForeign && !state.turnedPhrase) || Boolean(place && !state.turnedPlaces.has(place.n));
  if (isForeign) state.turnedPhrase = on;
  if (place) turnPlace(place, on);
  else draw();
}

export function turnButton(isTurned, does, name) {
  return h(
    "button",
    { class: "link", title: "Your browser translates it, on this computer: nothing is sent", onclick: does },
    name && [key(name), " "],
    isTurned ? "hide the translation" : "translate",
  );
}

/** The translation of a text, which comes when the browser has it. */
export function inTongue(text, language) {
  const [from, to] = [language || "en", tongueInto()];
  if (!to || !text) return "";
  if (from === to) return note(t`It is in this language already: ${nameOf(to)}.`);
  const out = h("p", { class: "turned", lang: to }, "\u2026");
  translated(text, from, to).then(
    (said) => {
      out.textContent = said;
    },
    (wrong) => {
      out.className = "note";
      out.textContent = spoken(wrong.message);
    },
  );
  return out;
}

// the browser's translator

/** What was asked for once is not asked for again, unless it went wrong. */
function once(known, name, make) {
  if (!known.has(name)) {
    const made = make().catch((wrong) => {
      known.delete(name);
      throw wrong;
    });
    known.set(name, made);
  }
  return known.get(name);
}

export const translated = (text, from, to) =>
  once(translations, `${from} ${to} ${text}`, async () => (await translator(from, to)).translate(text));

const translator = (from, to) => once(translators, `${from} ${to}`, () => made(from, to));

async function made(from, to) {
  if (!("Translator" in self)) {
    throw new Error("This browser has no translator of its own; Chrome and Edge have one.");
  }
  const pair = { sourceLanguage: from, targetLanguage: to };
  try {
    if ((await self.Translator.availability(pair)) !== "unavailable") {
      return await self.Translator.create({ ...pair, monitor: tellOfDictionary });
    }
  } catch (wrong) {
    if (wrong.name !== "NotAllowedError") throw wrong;
    throw new Error(
      "Press \u201ctranslate\u201d once more: the browser fetches a dictionary only for somebody who asks.",
    );
  }
  throw new Error(t`This browser does not translate from ${nameOf(from)} into ${nameOf(to)}.`);
}

function tellOfDictionary(one) {
  one.addEventListener("downloadprogress", ({ loaded }) =>
    say(t`The browser is fetching its dictionary, this once: ${Math.round(100 * loaded)}%`),
  );
}
