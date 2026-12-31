// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (C) 2026 The Minga contributors
// How long the person works: from one movement to the next. A long pause is left out.

const PAUSE = 180000; // milliseconds
const MOVEMENTS = ["pointermove", "pointerdown", "keydown", "wheel", "focus", "blur"];

export const clock = {
  moved: performance.now(), // when something moved last
  worked: 0, // since the last answer
  shownAt: 0, // when the open check was shown
  idle: 0, // since then, all long pauses together
  paused: 0, // and how long the person has stopped the clock
  pausedAt: 0, // since when it stands still, 0 if it goes
};

export function tick() {
  const now = performance.now();
  const since = now - clock.moved;
  if (!clock.pausedAt) clock[since <= PAUSE ? "worked" : "idle"] += since;
  clock.moved = now;
}

/** The clock stands still, or goes on. */
export function pause() {
  if (!clock.pausedAt) {
    tick();
    clock.pausedAt = performance.now();
    return;
  }
  clock.paused += performance.now() - clock.pausedAt;
  clock.pausedAt = 0;
  clock.moved = performance.now();
}

export function listen() {
  for (const kind of MOVEMENTS) addEventListener(kind, tick, { passive: true, capture: true });
  document.addEventListener("visibilitychange", tick);
}
