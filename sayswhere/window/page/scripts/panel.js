// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (C) 2026 SergeyChere
// The head of the page and the panel at the right: they are drawn anew whenever something has changed.

import { start } from "./beginning.js";
import { check } from "./check.js";
import { quitButton } from "./closing.js";
import { isSelecting } from "./copying.js";
import { button, byId, h, key, LOGO, link } from "./elements.js";
import { spoken, t } from "./language.js";
import { banner, measureButton } from "./measuring.js";
import { paint } from "./pages.js";
import { reach } from "./reach.js";
import { consent, references } from "./references.js";
import { allWords } from "./source.js";
import { answered, busy, draw, mine, state, waiting } from "./state.js";
import { later, next, unresolved } from "./walking.js";

const TEXTS = ["full text", "abstract", "web page", "no text"];
let isBehind = false; // whether something has come in while the person was selecting words

export function drawAll(meanwhile) {
  if (!state.paper || !state.now) return;
  drawHead();
  paint();
  isBehind = Boolean(meanwhile && isSelecting());
  if (!isBehind) drawPanel();
}

/** What has come in while words were selected is shown when the person lets go of them. */
export function listen() {
  document.addEventListener("selectionchange", () => {
    if (isBehind && !isSelecting()) draw();
  });
}

// the head

function drawHead() {
  const { checks, now, paper } = state;
  const ofThem = checks.filter((one) => !one.mute || now.answers[one.id]).length;
  byId("top").replaceChildren(
    h("b", {}, h("button", { class: "link", title: "All manuscripts", onclick: start }, LOGO)),
    h("span", { class: "name", title: paper.name, translate: "no" }, paper.name),
    citations(),
    link(showReach, texts()),
    h("span", {}, t`answered: ${answered()} of ${ofThem}`),
    putOff(),
    pace(),
    h("div", { class: "rest" }, turnSide(), measureButton(), reportButton(), quitButton()),
  );
}

function citations() {
  const [good, open] = state.paper.citations;
  const words = t`${open} not resolved`;
  return h("span", {}, t`citations: ${good} resolved, `, open && !busy() ? link(unresolved, words) : words);
}

function showReach() {
  state.side = "reach";
  draw();
}

/** What was looked for and what was found are two things. */
function texts() {
  const { texts: found, read, of, asks } = state.now;
  const kinds = TEXTS.filter((kind) => found[kind]).map((kind) => `${spoken(kind)} ${found[kind]}`);
  if (read < of) kinds.push(`${spoken(asks ? "being read" : "not looked up")} ${of - read}`);
  return t`sources: ${kinds.join(", ")}`;
}

function putOff() {
  const words = t`put off: ${state.now.later.length}`;
  if (!state.now.later.length) return "";
  return busy() ? h("span", {}, words) : link(later, words);
}

function pace() {
  const { answers, seconds } = state.now.pace;
  if (!answers) return "";
  const minutes = seconds >= 600 ? 10 : Math.max(1, Math.round(seconds / 60));
  const title = "Checks answered in the last ten minutes of work; pauses of more than three minutes are left out";
  return h("span", { class: "pace", title }, t`${answers} checked in ${minutes} min`);
}

function turnSide() {
  const isList = state.side === "sources";
  const turn = () => {
    Object.assign(state, { side: isList ? "check" : "sources", missing: null });
    draw();
  };
  return button(turn, isList ? "Back to the phrase" : "References");
}

const reportButton = () =>
  h(
    "a",
    { href: `/api/${mine("/report")}`, target: "_blank", rel: "noopener" },
    h("button", { tabindex: "-1" }, "Report"),
  );

// the panel

function drawPanel() {
  const panel = byId("panel");
  const isTyping = document.activeElement?.id === "other";
  panel.replaceChildren(...[noList(), banner(), ...side()].filter(Boolean));
  const field = byId("other");
  if (isTyping && field) {
    field.focus();
    field.setSelectionRange(state.typed.length, state.typed.length);
  }
  if (state.place) panel.querySelector("li.on")?.scrollIntoView({ block: "nearest" });
}

function side() {
  if (state.side === "sources") return references();
  if (state.side === "words") return consent();
  if (state.side === "reach") return reach();
  return state.at ? check() : intro();
}

function noList() {
  if (state.paper.list) return "";
  const described = waiting().length;
  const more =
    described && state.side !== "words"
      ? ["Its text and its notes describe ", allWords(t`${described} sources`), "."]
      : "Click a phrase and name its source yourself.";
  return h("div", { class: "banner alarm bad" }, "No list of references was found in this manuscript. ", more);
}

const KEYS = [
  ["1", "this place confirms the phrase"],
  ["2", "the source does not confirm it"],
  ["3", "the place is not among these"],
  ["M F", "ten more places, find words in the whole text"],
  ["L", "put off"],
  ["U", "undo"],
  ["\u2191 \u2193", "pick a place"],
  ["Enter", "open the source there"],
  ["C", "its neighbours"],
  ["T", "translate the phrase and the place"],
  ["Ctrl+C", "copy the phrase, the place and the source, or the words that are selected"],
  ["N P", "next, previous"],
  ["/", "name another source"],
];

function intro() {
  const begin = () => {
    state.walk = "new";
    next();
  };
  const first = " for the first one, and the likeliest places of its source appear here.";
  const dotted =
    "A dotted frame marks what looks like a citation and could not be tied to a source. You can click any other " +
    "phrase, too, and name its source.";
  const help = KEYS.map(([name, does]) => h("div", {}, key(name), " ", does));
  return [
    ...reach(),
    h("p", {}, "Read the manuscript. Click a highlighted phrase, or press ", key("N"), first),
    h("p", {}, dotted),
    h("button", { class: "main", onclick: begin }, "Begin with the first phrase"),
    h("div", { class: "other" }, h("div", { class: "note" }, help)),
  ];
}
