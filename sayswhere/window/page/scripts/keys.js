// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (C) 2026 The Minga contributors
// What the keys do, and what happens to a file that is dropped beside its place.

import { byId } from "./elements.js";
import { say } from "./messages.js";
import { showNeighbours, step } from "./places.js";
import { CONFIRMS, DENIES, NOWHERE, state } from "./state.js";
import { turnBoth } from "./translating.js";
import { answer, further, next, putOff, undo } from "./walking.js";

const DOES = {
  Digit1: () => answer(CONFIRMS),
  Digit2: () => answer(DENIES),
  Digit3: () => answer(NOWHERE),
  KeyL: () => putOff(),
  KeyU: () => undo(),
  KeyN: () => next(),
  KeyP: () => next(true),
  KeyM: () => further(),
  KeyC: () => showNeighbours(),
  KeyT: () => state.at && state.view && turnBoth(),
  Enter: () => byId("panel").querySelector("li.on a")?.click(),
  KeyF: () => byId("find")?.focus(),
  Slash: () => byId("other")?.focus(),
};
const ARROWS = {
  ArrowRight: () => next(),
  ArrowLeft: () => next(true),
  ArrowDown: () => step(1),
  ArrowUp: () => step(-1),
};

/** What a key does; nothing for one that the browser has a use for. */
function meaningOf({ altKey, code, ctrlKey, metaKey, target }) {
  if (ctrlKey || metaKey) return code === "KeyZ" && DOES.KeyU;
  if (altKey || (code === "Enter" && target.closest("button, a"))) return null; // these are pressed themselves
  return DOES[code.replace("Numpad", "Digit")] ?? (state.at && ARROWS[code]); // else the arrows move the page
}

function pressed(event) {
  if (!state.paper || event.target.closest("input, textarea, select")) return;
  const does = meaningOf(event);
  if (!does) return;
  event.preventDefault();
  does();
}

function dropped(event) {
  event.preventDefault(); // it must not take the window's place
  if (event.type === "drop" && state.paper && !event.target.closest("#panel")) {
    say("To give the source of a phrase, drop the file on the right side");
  }
}

export function listen() {
  addEventListener("keydown", pressed);
  addEventListener("dragover", dropped);
  addEventListener("drop", dropped);
}
