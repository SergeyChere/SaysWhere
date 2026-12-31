// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (C) 2026 SergeyChere
// How many times faster it goes with the places: for those who start SaysWhere with --measure.

import { clock, pause } from "./clock.js";
import { button, h } from "./elements.js";
import { t } from "./language.js";
import { news } from "./loading.js";
import { sure, tried } from "./messages.js";
import { ask } from "./server.js";
import { busy, draw, mine, state } from "./state.js";
import { next } from "./walking.js";

const ADDRESS = "#measure"; // with which SaysWhere opens the page then
const isAsked = (() => {
  try {
    if (location.hash === ADDRESS) sessionStorage.setItem("measure", "yes");
    return sessionStorage.getItem("measure") === "yes";
  } catch {
    return location.hash === ADDRESS;
  }
})();

const begin = tried(async (what) => {
  await ask(mine(what), { begin: true });
  state.walk = "measure";
  await news(await ask(mine("/state")));
  next();
});

const stop = tried(async () => {
  if (busy() && !sure("Stop the measurement? The answers stay, its numbers do not.")) return;
  await ask(mine("/stop"), { stop: true });
  Object.assign(state, { walk: "new", at: null, view: null });
  await news(await ask(mine("/state")));
});

/** The button in the head; none for those who did not ask for it. */
export function measureButton() {
  if (state.now.measure) return button(stop, busy() ? "Stop measuring" : "Close the result");
  return isAsked && button(() => begin("/measure"), "Measure");
}

function half({ seconds, answers, not_found, again, same }) {
  if (seconds == null) return "no answers yet";
  const looked = again ? t`; at a second look ${same} of ${again} stayed the same` : "";
  return t`${seconds} s an answer (${answers} answers, ${not_found} not found)${looked}`;
}

function result({ times, shown, alone, second }) {
  const more = button(() => begin("/second"), "Look at some of them once more");
  return h(
    "div",
    { class: "banner" },
    h("b", {}, times ? t`${times} times faster with the places` : "The measurement is over"),
    h("br"),
    t`With the places: ${half(shown)}.`,
    h("br"),
    t`Alone: ${half(alone)}.`,
    h("br"),
    "The aim is at least 2 times. ",
    !second.length && ["Speed says nothing of whether the answers are right. ", more],
  );
}

const SECOND = "You have answered this one before. With the places and the whole text at hand, would you say the same?";
const ALONE = "For comparison, this one without the places: open the paper and find it in your usual way.";

/** What the measurement asks for now, or what has come out of it. */
export function banner() {
  const run = state.now.measure;
  if (!run) return "";
  if (!run.next) return result(run);
  if (run.done === run.checks.length) {
    return h("div", { class: "banner" }, t`A second look: ${run.looked + 1} of ${run.second.length}. ${SECOND}`);
  }
  const how = state.view?.alone ? ALONE : "This one with the places.";
  const stopOrGo = () => {
    pause();
    draw();
  };
  const words = t`Measurement: ${run.done + 1} of ${run.checks.length}. ${how} `;
  return h("div", { class: "banner" }, words, button(stopOrGo, clock.pausedAt ? "Go on" : "Pause"));
}
