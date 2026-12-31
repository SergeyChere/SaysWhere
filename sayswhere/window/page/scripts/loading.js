// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (C) 2026 The Minga contributors
// What the server knows, brought into the state: of the open check, and what has changed since.

import { clock } from "./clock.js";
import { atTheEnd, tried } from "./messages.js";
import { layout } from "./pages.js";
import { ask } from "./server.js";
import { draw, mine, same, state } from "./state.js";

const OFTEN = 1000; // milliseconds, while sources are being read
const SELDOM = 4000;
let timer = 0;
atTheEnd(() => clearTimeout(timer));

const isReading = () => state.now && state.now.read < state.now.of;
const checksOf = (paper) =>
  Object.entries(paper.phrases).flatMap(([i, { checks, mute }]) => checks.map((one) => ({ ...one, phrase: +i, mute })));

/** A manuscript as the server shows it now. */
export async function reload(path) {
  state.paper = await ask(path);
  return state.paper;
}

export function show() {
  state.checks = checksOf(state.paper);
  layout();
}

function addressOf({ phrase, source }) {
  if (!source) return `/phrase?phrase=${phrase}`;
  return `/view?phrase=${phrase}&source=${source}&count=${state.count}&said=${encodeURIComponent(state.sought)}`;
}

/** What the server knows of the open check. `isNew`: it was just opened; `meanwhile`: this comes in by itself. */
export const look = tried(async (isNew, meanwhile) => {
  const one = state.at;
  if (!one) return;
  const view = await ask(mine(addressOf(one)));
  if (state.at !== one) return;
  state.view = view;
  if (view.places && !view.said) state.seen = Math.max(state.seen, view.places.length);
  if (view.said && !state.searched.includes(view.said)) state.searched.push(view.said);
  if (isNew || state.place >= (view.places ?? []).length) state.place = 0;
  draw(meanwhile);
  if (isNew) clock.shownAt = performance.now();
});

/** What changed since: sources were read meanwhile, an answer was given, a choice was made. */
export async function news(fresh) {
  const before = state.now;
  state.now = fresh;
  if (fresh.layout !== state.paper.layout) {
    await reload(mine(""));
    show();
    state.at &&= foundAgain(state.at);
  }
  if (state.at?.source && hasChanged(before.sources[state.at.source], fresh.sources[state.at.source])) {
    await look(false, true);
  }
  draw(true);
}

const foundAgain = (at) =>
  state.checks.find((one) => same(one, at)) ??
  state.checks.find((one) => one.phrase === at.phrase && one.cite === at.cite) ??
  at;

const hasChanged = (one, two) => Boolean(one && two) && JSON.stringify(one) !== JSON.stringify(two);

/** Asks again and again whether something has changed. */
export const poll = tried(async () => {
  clearTimeout(timer);
  const { paper, now } = state;
  if (!paper) return;
  timer = setTimeout(poll, isReading() ? OFTEN : SELDOM);
  const fresh = await ask(mine(`/state?since=${now.v}`));
  if (state.paper?.id !== paper.id || state.now !== now || fresh.v === now.v) return;
  await news(fresh);
});
