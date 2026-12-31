// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (C) 2026 The Minga contributors
// What the page knows of the manuscript and of the check that is open. Whoever changes it calls `draw`.

export const CONFIRMS = "confirms";
export const DENIES = "does not confirm";
export const NOWHERE = "place not found";
export const LOOKS = { [CONFIRMS]: "confirms", [DENIES]: "denies", [NOWHERE]: "none" }; // the class of each in the styles
const GLYPHS = { [CONFIRMS]: "\u2713", [DENIES]: "\u2717", [NOWHERE]: "?", later: "\u2026" };

export const state = {
  paper: null, // the manuscript as the server shows it
  now: null, // what changes: the sources, the answers, the pace
  checks: [], // every check in the order of the manuscript: {id, phrase, source, cite, choose, page, mine, mute}
  at: null, // the check that is open
  view: null, // what the server says of it
  place: 0, // the place that is picked in it
  near: false, // whether the neighbours of that place are shown
  walk: "new", // what comes after an answer: "new", the next one without; "later", of those put off; "these"; "measure"
  these: [], // the phrases that are walked through
  side: "check", // what the panel shows: "check"; "sources", the whole list; "words", those that would go out; "reach"
  typed: "", // what stands in the field for another source
  missing: null, // the works that several of the sources cite and the manuscript does not, once they were asked for
  fits: null, // the entries that fit it, when the server found several
  count: 10, // the places that are asked for
  seen: 0, // the most that were shown
  sought: "", // the words that are looked for in the whole source
  searched: [], // all that were
  turned: "", // the phrase in the language of the source, by which its places are looked for if that is another one
  unturned: "", // why there is none
  turnedPhrase: false, // whether the phrase is shown in translation, and then the next ones as well
  turnedPlaces: new Set(), // the places of this check that are, by their numbers in the source
};

let drawn = () => {};
export const drawsWith = (how) => {
  drawn = how;
};
/** The page shows what is known now. `meanwhile`: something came in by itself, and the person may be selecting words. */
export const draw = (meanwhile) => drawn(meanwhile);

// what follows from it

export const mine = (path) => `documents/${state.paper.id}${path}`;
export const glyph = (said) => GLYPHS[said] ?? "\u00b7";
/** A phrase may stand twice in a manuscript, with one source. */
export const same = (one, two) => one.id === two.id && one.phrase === two.phrase;
/** Whether a measurement is under way. */
export const busy = () => Boolean(state.now.measure?.next);
export const answered = () => state.checks.filter((one) => state.now.answers[one.id]).length;
export const picked = () => (state.view?.places ?? [])[state.place];

/** Whether a check has places, or will. */
export function able(one) {
  if (!one.source || one.mute) return false;
  const its = state.now.sources[one.source];
  return its.state !== "done" || its.outcome === "read";
}

/** The sources that wait for the person's word. */
export const waiting = () =>
  Object.keys(state.paper.sources).filter((key) => state.now.sources[key]?.outcome === "unasked");
