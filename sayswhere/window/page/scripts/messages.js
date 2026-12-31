// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (C) 2026 SergeyChere
// What the page tells the person, and how it ends.

import { byId, h, LOGO } from "./elements.js";
import { spoken } from "./language.js";
import { state } from "./state.js";

const KNOCK = 3000; // milliseconds
const endings = [];
let hiding = 0;
let knocking = 0;

export function say(text, seconds = 5) {
  byId("say").textContent = spoken(text);
  byId("say").hidden = !text;
  clearTimeout(hiding);
  hiding = setTimeout(() => {
    byId("say").hidden = true;
  }, seconds * 1000);
}

export const sure = (question) => confirm(spoken(question));

/** The same work, but what goes wrong with it is told. */
export const tried =
  (work) =>
  async (...more) => {
    try {
      return await work(...more);
    } catch (error) {
      say(error.message, 9);
    }
  };

/** What has to stop when nothing more can be done on this page. */
export const atTheEnd = (does) => endings.push(does);

export function over(what, why) {
  for (const does of endings) does();
  Object.assign(state, { paper: null, now: null, at: null, view: null });
  byId("top").replaceChildren(h("b", {}, LOGO));
  byId("main").className = "start";
  byId("main").replaceChildren(h("div", { class: "box" }, h("h3", {}, what), h("p", {}, why)));
}

/** The system does not say that this browser is the person's own. The key may come by another tab. */
export function locked() {
  over(
    "This window is locked",
    "It shows manuscripts under review, and other people may use this computer, so it opens with a key that only " +
      "SaysWhere itself brings. Start SaysWhere once more, without stopping it: it opens the window, or says the " +
      "address that does. Nothing of your work is lost.",
  );
  clearInterval(knocking);
  knocking = setInterval(async () => {
    const answer = await fetch("/api/state").catch(() => null);
    if (answer?.ok) location.reload();
  }, KNOCK);
}
