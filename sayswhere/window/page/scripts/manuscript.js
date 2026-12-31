// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (C) 2026 The Minga contributors
// A manuscript opens.

import { clock } from "./clock.js";
import { byId, h } from "./elements.js";
import { poll, reload, show } from "./loading.js";
import { say, tried } from "./messages.js";
import { give } from "./naming.js";
import { ask } from "./server.js";
import { busy, draw, mine, state } from "./state.js";
import { go, pointed } from "./walking.js";

/** A file that is dropped on an element is taken. */
export function droppable(e, take) {
  e.addEventListener("dragover", (event) => {
    event.preventDefault();
    e.classList.add("over");
  });
  e.addEventListener("dragleave", () => e.classList.remove("over"));
  e.addEventListener("drop", (event) => {
    event.preventDefault();
    e.classList.remove("over");
    if (event.dataTransfer.files[0]) take(event.dataTransfer.files[0]);
  });
}

export const open = tried(async (id) => {
  say("Opening\u2026", 600);
  await reload(`documents/${id}`);
  state.now = await ask(mine("/state"));
  say("");
  // the title of the page stays: browsers keep titles in their history, and some send them to their makers
  location.hash = id;
  Object.assign(state, { at: null, view: null, side: "check", missing: null, walk: busy() ? "measure" : "new" });
  Object.assign(clock, { worked: 0, moved: performance.now() });
  const panel = h("aside", { id: "panel" });
  droppable(panel, give);
  byId("main").className = "";
  byId("main").replaceChildren(h("div", { id: "paper", tabindex: "0", onclick: pointed }), panel);
  show();
  draw();
  poll();
  if (state.walk === "measure") go(state.checks.find((one) => one.id === state.now.measure.next));
});
