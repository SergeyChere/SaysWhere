// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (C) 2026 SergeyChere
// How long the person works: from one movement to the next. A long pause is left out.

const PAUSE = 180000; // milliseconds
const MOVEMENTS = ["pointermove", "pointerdown", "keydown", "wheel", "focus", "blur"];

export const clock = {
  moved: performance.now(), // when something moved last
  worked: 0, // since the last answer
  shownAt: 0, // when the open check was shown
};

export function tick() {
  const now = performance.now();
  const since = now - clock.moved;
  if (since <= PAUSE) clock.worked += since;
  clock.moved = now;
}

export function listen() {
  for (const kind of MOVEMENTS) addEventListener(kind, tick, { passive: true, capture: true });
  document.addEventListener("visibilitychange", tick);
}
