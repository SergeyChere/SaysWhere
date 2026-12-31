// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (C) 2026 SergeyChere
// From check to check, and the answers on the way.

import { clock, tick } from "./clock.js";
import { byId } from "./elements.js";
import { t } from "./language.js";
import { look, news } from "./loading.js";
import { say, tried } from "./messages.js";
import { bring } from "./pages.js";
import { ask } from "./server.js";
import { able, busy, draw, mine, NOWHERE, picked, same, state } from "./state.js";

const MORE = 10; // places

function walkedOff() {
  state.walk = "measure";
  say("A measurement is under way: stop it first to walk about freely");
}

/** Opens a check. */
export async function go(one) {
  if (!one) return;
  if (busy() && one.id !== state.now.measure.next) {
    walkedOff();
    return;
  }
  tick();
  Object.assign(state, { at: one, view: null, place: 0, near: false, side: "check", typed: "", fits: null });
  Object.assign(state, { count: MORE, seen: 0, sought: "", searched: [], turnedPlaces: new Set() });
  Object.assign(state, { turned: "", unturned: "" });
  Object.assign(clock, { paused: 0, idle: 0 });
  byId("panel").scrollTop = 0;
  bring();
  draw();
  clock.shownAt = performance.now();
  await look(true);
}

/** The person has pointed at a phrase: its first check without an answer. `found`: the phrase, if it is known. */
export async function meet(i, found) {
  if (busy()) {
    walkedOff();
    return;
  }
  state.walk = "new";
  const own = state.checks.filter((one) => one.phrase === i);
  if (own.length) {
    await go(own.find((one) => !state.now.answers[one.id]) ?? own[0]);
    return;
  }
  const phrase = found ?? (await tried(ask)(mine(`/phrase?phrase=${i}`)));
  if (phrase) await go({ id: `bare-${i}`, phrase: i, source: "", cite: null, where: phrase.at, bare: true });
}

/** A click on the manuscript: a phrase that cites, or any other. */
export async function pointed(event) {
  const { phrase } = event.target.dataset;
  if (phrase !== undefined) return meet(+phrase);
  const page = event.target.closest(".page");
  if (!page) return;
  const frame = page.getBoundingClientRect();
  const x = (event.clientX - frame.left) / frame.width;
  const y = (event.clientY - frame.top) / frame.height;
  const found = await tried(ask)(mine(`/phrase?page=${page.dataset.n}&x=${x}&y=${y}`));
  if (found?.phrase !== undefined) await meet(found.phrase, found);
}

// what comes next

const isPutOff = (one) => state.now.later.includes(one.id);
const isLeft = (one) => one.source && !one.mute && !state.now.answers[one.id] && !isPutOff(one);
const OF_THEM = ["", isPutOff];
/** What is looked at first, then, and last, each with what is said when it begins. */
const WAYS = [
  ["", (one) => isLeft(one) && able(one)],
  ["These you put off", isPutOff],
  ["The sources of the rest could not be opened: open the paper yourself, or give the file", isLeft],
];
const BACK = [["", () => true]];

/** All the other checks: those behind the open one, then those before it; or backwards. */
function others(isBack) {
  const { at, checks } = state;
  const n = at ? checks.findIndex((one) => same(one, at)) : -1;
  const from = n >= 0 || !at ? n : checks.findIndex((one) => one.phrase > at.phrase) - (isBack ? 0 : 1);
  const before = checks.slice(0, Math.max(from, 0));
  const behind = checks.slice(from + 1);
  return isBack ? [...before.reverse(), ...behind.reverse()] : [...behind, ...before];
}

/** The next check to look at, or the one before. */
export function next(isBack) {
  if (state.walk === "measure") return nextOfMeasurement();
  const one = state.walk === "these" && nextOfThese(isBack);
  return one ? go(one) : nextOfAll(isBack);
}

function nextOfAll(isBack) {
  const turn = others(isBack);
  const ways = [...(state.walk === "later" ? [OF_THEM] : []), ...(isBack ? BACK : WAYS)];
  for (const [what, isWanted] of ways) {
    const one = turn.find(isWanted);
    if (!one) continue;
    if (what && !(state.at && isWanted(state.at))) say(what, 7);
    return go(one);
  }
  say("Every citation with a source has your answer. The report is at the top right.", 8);
}

function nextOfMeasurement() {
  if (busy()) return go(state.checks.find((one) => one.id === state.now.measure.next));
  Object.assign(state, { walk: "new", at: null, view: null });
  draw();
}

function nextOfThese(isBack) {
  const { at, checks, these } = state;
  const own = checks.filter((one) => these.includes(one.phrase));
  const one = own[at ? own.findIndex((other) => same(other, at)) + (isBack ? -1 : 1) : 0];
  if (!one) {
    state.walk = "new";
    if (!isBack) say("That was the last of them", 5);
  }
  return one;
}

/** Some phrases, one after another. */
export function through(phrases) {
  Object.assign(state, { walk: "these", these: phrases, at: null });
  next();
}

/** Those that were put off. */
export function later() {
  Object.assign(state, { walk: "later", at: null });
  next();
}

/** The next citation that is not resolved. */
export function unresolved() {
  const { at, checks } = state;
  const n = at ? checks.findIndex((one) => same(one, at)) : -1;
  state.walk = "new";
  go([...checks.slice(n + 1), ...checks].find((one) => !one.source));
}

// answers

const wasBreak = () => {
  const { measure } = state.now;
  if (!clock.idle || !busy() || measure.done >= measure.checks.length) return false;
  return !confirm(
    t`Nothing moved in this window for ${Math.round(clock.idle / 60000)} minutes. Were you looking for the place all
      that time? Press Cancel if it was a break: then it is left out.`,
  );
};

function takeWorked() {
  const seconds = clock.worked / 1000;
  clock.worked = 0;
  return seconds;
}

export const answer = tried(async (said) => {
  const { at, view, seen, searched } = state;
  if (!at?.source || at.mute || !view || clock.pausedAt) return;
  const spent = (performance.now() - clock.shownAt) / 1000;
  const place = said === NOWHERE ? null : (picked()?.n ?? null);
  tick();
  if (wasBreak()) clock.paused += clock.idle;
  const body = { phrase: at.phrase, source: at.source, answer: said, place, sha256: view.sha256, seen, searched };
  Object.assign(body, { apart: Boolean(view.apart?.length), spent, paused: clock.paused / 1000, worked: takeWorked() });
  await news(await ask(mine("/answer"), body));
  next();
});

export const undo = tried(async () => {
  if (busy() && !state.now.measure.done) {
    say("Nothing to undo in this measurement yet");
    return;
  }
  tick();
  const { back, ...fresh } = await ask(mine("/undo"), { worked: takeWorked() });
  await news(fresh);
  say(back ? "The last answer is taken back" : "Nothing to undo");
  if (back) go(state.checks.find((one) => one.phrase === back.phrase && one.source === back.source));
});

export const putOff = tried(async () => {
  const { at, walk } = state;
  if (!at || at.bare || at.mute || walk === "measure") return;
  const on = !isPutOff(at);
  await news(await ask(mine("/later"), { check: at.id, on }));
  if (on) next();
  else draw();
});

// the places

export const further = tried(async () => {
  const { view } = state;
  if (!view?.more) return;
  state.place = view.places.length;
  state.count += MORE;
  await look(false);
});

/** Words of the person's own, in the whole text of the source. */
export const search = tried(async (words) => {
  Object.assign(state, { sought: words.trim(), place: 0 });
  await look(false);
});
