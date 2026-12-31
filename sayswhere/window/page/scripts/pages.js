// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (C) 2026 SergeyChere
// The manuscript: its pages as pictures, or its text, and the phrases on them in the colours of the answers.

import { byId, h } from "./elements.js";
import { t } from "./language.js";
import { able, DENIES, glyph, LOOKS, mine, NOWHERE, state } from "./state.js";

const AHEAD = "1500px 0px"; // so far around the window pages are drawn
const STEP = 200; // pixels by which the width of a picture grows
const KINDS = ["confirms", "denies", "none", "shut"];
let marks = []; // of each page: the phrases on it, [number, place, class, whether it is the last piece]

const percent = (share) => `${share * 100}%`;
const boxed = ([, left, top, right, bottom]) => ({
  left: percent(left),
  top: percent(top),
  width: percent(right - left),
  height: percent(bottom - top),
});

/** The manuscript, or its phrases alone, if its pages are there. */
export function layout() {
  const { paper } = state;
  const box = byId("paper");
  const top = box.scrollTop;
  marks = marksOf(paper);
  if (!paper.pages.length) box.replaceChildren(asText(paper));
  else if (box.children.length !== paper.pages.length) box.replaceChildren(...asPages(paper, box));
  else for (const page of box.children) if (page.firstChild) mark(page);
  box.scrollTop = top;
}

function asText(paper) {
  const piece = ([words, i, unsure]) => {
    if (i < 0) return words;
    return h(
      "span",
      { translate: "no", "data-phrase": i, class: `${paper.phrases[i] ? "cites " : ""}${unsure ? "open" : ""}` },
      words,
    );
  };
  const blocks = paper.text.map((block) => h("p", { translate: "no" }, block.map(piece)));
  return h("div", { class: "text" }, blocks);
}

function marksOf(paper) {
  const out = paper.pages.map(() => []);
  if (!out.length) return out;
  for (const [i, one] of Object.entries(paper.phrases)) {
    one.at.forEach((place, n) => {
      out[place[0]].push([i, place, "", n === one.at.length - 1]);
    });
    for (const place of one.open) out[place[0]].push([i, place, "open", false]);
  }
  return out;
}

function asPages(paper, root) {
  const watch = new IntersectionObserver(turned, { root, rootMargin: AHEAD });
  return paper.pages.map(([wide, tall], n) => {
    const page = h("div", { class: "page", "data-n": n, style: { aspectRatio: `${wide} / ${tall}` } });
    watch.observe(page);
    return page;
  });
}

/** Pages have come near the window, or left it. */
function turned(entries) {
  for (const { target, isIntersecting } of entries) {
    if (!isIntersecting) target.replaceChildren();
    else if (!target.firstChild) {
      target.append(pictureOf(target));
      mark(target);
      paint(target);
    }
  }
}

function pictureOf(page) {
  const n = page.dataset.n;
  const width = Math.ceil((page.clientWidth * (window.devicePixelRatio || 1)) / STEP) * STEP;
  return h("img", { alt: t`Page ${+n + 1}`, src: `/api/${mine(`/pages/${n}?width=${width}`)}`, draggable: "false" });
}

function mark(page) {
  for (const old of page.querySelectorAll("i, s")) old.remove();
  for (const [i, place, kind, isLast] of marks[page.dataset.n]) {
    page.append(h("i", { "data-phrase": i, class: kind, style: boxed(place) }));
    if (isLast) page.append(h("s", { "data-of": i, style: { left: percent(place[3]), top: percent(place[2]) } }));
  }
}

// the colours

/** Of every phrase what was said of each of its checks, and whether none of them has places. */
function told() {
  const { checks, now } = state;
  const out = {};
  for (const one of checks) {
    out[one.phrase] ??= { said: [], isShut: true };
    const its = out[one.phrase];
    its.said.push(now.answers[one.id] || (now.later.includes(one.id) ? "later" : ""));
    if (able(one)) its.isShut = false;
  }
  return out;
}

function lookOf({ said, isShut }) {
  if (!said.every((one) => LOOKS[one])) return isShut ? "shut" : "";
  return LOOKS[[DENIES, NOWHERE].find((one) => said.includes(one)) ?? said[0]];
}

/** The answers of a phrase as signs, if there are any. */
const signsOf = (its) => (its?.said.some(Boolean) ? its.said.map(glyph).join("") : "");

/** The phrases of the manuscript, or of one page, as they were answered; and the phrase that is open. */
export function paint(root = byId("paper")) {
  if (!root) return;
  const all = told();
  for (const e of root.querySelectorAll("[data-phrase]")) {
    colour(e, all[e.dataset.phrase]);
    if (!state.paper.pages.length) sign(e, all[e.dataset.phrase]);
  }
  for (const e of root.querySelectorAll("[data-of]")) {
    e.textContent = signsOf(all[e.dataset.of]);
    e.hidden = !e.textContent;
  }
  paintBare(root);
}

/** A mark of a phrase, or of a citation in it that is not resolved, which has a frame and no colour. */
function colour(e, its) {
  const isPhrase = !e.classList.contains("open");
  const look = isPhrase && its ? lookOf(its) : "";
  for (const kind of KINDS) e.classList.toggle(kind, kind === look);
  e.classList.toggle("here", isPhrase && state.at?.phrase === +e.dataset.phrase);
}

/** In a text the signs stand behind the last piece of a phrase. */
function sign(e, its) {
  const isLast = e.nextSibling?.dataset?.phrase !== e.dataset.phrase;
  const signs = isLast && signsOf(its);
  if (signs) e.dataset.tell = signs;
  else delete e.dataset.tell;
}

/** A phrase that cites nothing has no mark of its own: it gets one while it is open. */
function paintBare(root) {
  for (const old of root.querySelectorAll(".bare")) old.remove();
  if (!state.at?.bare) return;
  for (const place of state.at.where ?? []) {
    const page = byId("paper").children[place[0]];
    if (page?.firstChild) page.append(h("i", { class: "bare plain here", style: boxed(place) }));
  }
}

/** The phrase of the open check comes into sight. */
export function bring() {
  const { at, paper } = state;
  const frame = byId("paper");
  if (!paper.pages.length) {
    frame.querySelector(`[data-phrase="${at.phrase}"]`)?.scrollIntoView({ block: "nearest" });
    return;
  }
  const place = (paper.phrases[at.phrase]?.at ?? at.where ?? [])[0];
  if (!place) return;
  const page = frame.children[place[0]];
  const y = page.offsetTop - frame.offsetTop + place[2] * page.offsetHeight;
  const isInSight = y >= frame.scrollTop + 60 && y <= frame.scrollTop + frame.clientHeight - 160;
  if (!isInSight) frame.scrollTo({ top: y - frame.clientHeight / 3 });
}
