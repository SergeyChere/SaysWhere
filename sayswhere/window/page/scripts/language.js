// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (C) 2026 SergeyChere
// The language of the window. English stands in the scripts and in what SaysWhere says; languages/*.json have each of
// these texts in another one.

const KEPT = "language";
export const LANGUAGES = { en: "English", de: "Deutsch", es: "Español", fr: "Français", ru: "Русский", zh: "中文" };

let now = "en";
let words = new Map();

export const language = () => now;

/** The one that the person has chosen, or the first of the browser's own that there is. */
export function likely() {
  const own = navigator.languages.map((one) => one.split("-")[0]);
  return [kept(), ...own].find((one) => Object.hasOwn(LANGUAGES, one)) ?? "en";
}

function kept() {
  try {
    return localStorage.getItem(KEPT);
  } catch {
    return null;
  }
}

/** From now on the window speaks this one; what is drawn already stays as it is. */
export async function speak(one) {
  words = new Map(one === "en" ? [] : Object.entries(await (await fetch(`/languages/${one}.json`)).json()));
  now = one;
  document.documentElement.lang = one;
}

export function choose(one) {
  try {
    localStorage.setItem(KEPT, one);
  } catch {
    // it is asked again another time
  }
  return speak(one);
}

/** A text in the language of the window; anything that is no text of the window's own is left as it is. */
export const spoken = (text) => words.get(text) ?? text;

/** A sentence with something in it that changes: `parts` in the place of its {0}, {1}. */
export const worded = (text, parts) => spoken(text).replace(/\{(\d+)\}/g, (_, n) => spoken(String(parts[n])));

/** The same as a template: t`${n} answered`. */
export const t = (pieces, ...parts) =>
  worded(pieces.reduce((said, piece, n) => `${said}{${n - 1}}${piece}`).replace(/\s+/g, " "), parts);
