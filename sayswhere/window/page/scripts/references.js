// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (C) 2026 SergeyChere
// The whole list of references, checked in the background; and the words that go out only after a yes.

import { button, h, note, own } from "./elements.js";
import { spoken, t } from "./language.js";
import { say } from "./messages.js";
import { missing } from "./missing.js";
import { agree } from "./naming.js";
import { PARTS } from "./parts.js";
import { allWords } from "./source.js";
import { draw, state, waiting } from "./state.js";
import { go, meet } from "./walking.js";

const NOTHING_AGAINST =
  "That says nothing against them: many books, reports, web sites and papers in other languages are nowhere at the " +
  "services that know papers. Check them by hand.";
const NOBODY_ASKED =
  "There is no e-mail, so nobody is asked whether these works exist. To have them looked up, click SaysWhere at the " +
  "top left and give one.";
const WITHOUT_TEXT = {
  "not-found": "",
  address: "a web address, not opened yet",
  unasked: "described in the text, not looked up",
  "not-asked": "not looked up, for it does not look like a reference: check it by hand",
};

const about = (key) => ({ state: "", wrong: [], slips: [], ...state.now.sources[key] });

export function references() {
  const { now, paper } = state;
  const rows = Object.keys(paper.sources).map((key) => ({ key, its: about(key) }));
  const bad = rows.filter(({ its }) => its.wrong.length);
  const hand = rows.filter(({ its }) => its.unfound); // no reproach: most of them are books and the like
  const small = rows.filter(({ its }) => its.slips.length && !its.wrong.length);
  const others = rows.filter((one) => ![bad, hand, small].some((some) => some.includes(one)));
  const silent = rows.filter(({ its }) => its.unreached).length;
  const inText = waiting().length;
  const notCited = missing();
  return [
    h("h3", {}, bad.length ? t`Something is wrong with these: ${bad.length} of ${rows.length}` : allOf(rows, silent)),
    !now.asks && note(NOBODY_ASKED),
    silent > 0 && notAnswered(silent),
    inText > 0 &&
      h("p", {}, "Not looked up, for no list has them: ", allWords(t`${inText} described in the text`), "."),
    bad.length > 0 && note(paper.care),
    listOf(bad),
    hand.length > 0 && [h("h3", {}, t`Not found: ${hand.length}`), note(NOTHING_AGAINST)],
    listOf(hand),
    small.length > 0 && h("h3", {}, t`A little otherwise than the work itself: ${small.length}`),
    listOf(small),
    notCited,
    others.length < rows.length ? h("h3", {}, "The others") : notCited.length > 0 && h("h3", {}, "The sources"),
    listOf(others),
  ].flat();
}

/** The heading where nothing is wrong, as far as it is known. */
function allOf(rows, silent) {
  const { now } = state;
  if (!now.asks) return t`${rows.length} sources`;
  if (now.read < now.of) return t`${rows.length} sources, still being checked`;
  return t`${rows.length} sources${silent ? "" : ", nothing wrong found"}`;
}

const notAnswered = (n) =>
  h(
    "p",
    { class: "bad" },
    t`${n} could not be fully checked, for a service did not answer. SaysWhere asks again by itself.`,
  );

const listOf = (rows) => h("div", { class: "list" }, rows.map(row));

function row({ key, its }) {
  const { label, text, named } = state.paper.sources[key];
  const cited =
    state.checks.find((check) => check.source === key) ?? state.checks.find((check) => check.choose?.includes(key));
  const shows = () => {
    if (cited) return go(cited);
    if (named) return meet(named.phrase);
    say("Neither a citation of it nor its author's name was found in the text");
  };
  const told = [
    its.called && `\u201c${its.called}\u201d`,
    whatWasRead(its),
    ...new Set([!its.wrong.includes(its.near) && its.near, its.clue, ...its.slips]),
    its.unreached && t`not fully checked: ${its.unreached}`,
    tiedTo(cited, named),
  ];
  return button(
    shows,
    label && `[${label}] `,
    own(text),
    h("div", { class: "note" }, told.filter(Boolean).map(spoken).join("; ")),
    its.wrong.map((what) => h("div", { class: "bad" }, "\u26a0 ", what)),
  );
}

function whatWasRead({ state: how, outcome, part }) {
  if (how !== "done") return state.now.asks ? "being looked up" : "not looked up";
  if (outcome === "read") return PARTS[part] || "your file";
  return WITHOUT_TEXT[outcome] ?? "its text could not be opened";
}

function tiedTo(cited, named) {
  if (cited) return !cited.source && "a citation that is not resolved may mean it";
  if (!named) return "not cited in the text";
  const page = named.page >= 0 ? t`, page ${named.page + 1}` : "";
  return t`no citation was tied to it, though its name stands in the text${page}`;
}

/** The sources that the text describes, in the words that would go out. */
export function consent() {
  const keys = waiting();
  const what =
    "Nothing of these was sent out. To look them up, the words below, and no others, would go to Crossref, and where " +
    "it has no such work to arXiv or DataCite, OpenAlex, Europe PMC and Open Library, signed with your e-mail.";
  const yes = h(
    "button",
    { class: "main", onclick: agree },
    keys.length > 1 ? t`Look up all ${keys.length}` : "Look it up",
  );
  const no = button(() => {
    state.side = "check";
    draw();
  }, "Not now");
  return [
    h("h3", {}, t`Described in the text, in no list: ${keys.length}`),
    h("p", {}, what),
    ...keys.map((key) => h("p", { class: "query", translate: "no" }, state.now.sources[key].query)),
    h("p", {}, keys.length > 0 && yes, " ", no),
  ];
}
