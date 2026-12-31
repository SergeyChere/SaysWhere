// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (C) 2026 SergeyChere
// What is known of the source of a check: whether there is such a work, and what was read of it.

import { AWAY, button, h, link, note } from "./elements.js";
import { spoken, t } from "./language.js";
import { again, askForFile, choose } from "./naming.js";
import { PARTS } from "./parts.js";
import { draw, state, waiting } from "./state.js";

const MAY_DO_BETTER = /^(error|site-busy)$/; // asked once more
const FROM_PMC = "https://pmc.";
const FEW = 4; // sources with the hint, too few to tell how often it was right

const away = (href, ...words) => h("a", { href, ...AWAY }, words);
const bad = (...words) => h("p", { class: "bad" }, words);

/** Leads to the words that would go out, if the person says so. */
export const allWords = (words) =>
  link(() => {
    state.side = "words";
    draw();
  }, words);

/** Where the paper itself is to be had. */
export function openings() {
  const { view } = state;
  const ways = [
    view.link && away(view.link, "Open the paper"),
    view.pdf && away(view.pdf, "open copy (PDF)"),
    !view.alone && view.outcome !== "read" && view.state === "done" && button(askForFile, "Give the file"),
  ];
  return ways.filter(Boolean).flatMap((one, n) => (n ? [" \u00b7 ", one] : [one]));
}

// the reference itself

export function doubts() {
  const { wrong = [], notices = [], unfound, words, doubt, page, on } = state.view;
  const isTold = (label) => wrong.some((what) => what.startsWith(label));
  return [
    ...wrong.map((what) => bad("\u26a0 ", what)),
    ...notices.filter(({ label }) => !isTold(label)).map(({ label, date }) => note(`${label} ${date}`)),
    ...meant(),
    unfound && note(`${unfound}.`),
    words && byHand(words),
    small(),
    doubt && bad(doubt),
    page && note(t`The author names page ${page}. ${on ? "The places on it come first." : ""}`),
  ];
}

/** The works that the reference may mean. */
function meant() {
  const { near = [], wrong = [] } = state.view;
  if (!near.length) return [];
  const rows = near.map(({ says, take, link: address }) =>
    h(
      "li",
      {},
      !wrong.includes(says) && `${says}. `,
      take && button(() => choose({ said: take }), "Take it as the source"),
      " ",
      address && away(address, "Look at it first"),
    ),
  );
  const what = near.length > 1 ? "Perhaps one of these is meant:" : "Perhaps this one is meant:";
  return [h("p", {}, what), h("ul", { class: "meant" }, rows)];
}

function byHand(words) {
  const scholar = away(`https://scholar.google.com/scholar?q=${encodeURIComponent(words)}`, "Google Scholar");
  const google = away(`https://www.google.com/search?q=${encodeURIComponent(`"${words}"`)}`, "Google");
  return note("Look for it yourself: ", scholar, ", ", google, ".");
}

function small() {
  const { slips = [], near = [] } = state.view;
  const others = slips.filter((one) => !near.some(({ says }) => says === one));
  return others.length > 0 && note(t`A little otherwise than the work itself: ${others.join("; ")}.`);
}

// its text

export function reading() {
  const { view } = state;
  if (view.state === "waiting" || view.state === "reading") {
    const title = view.title && `\u201c${view.title}\u201d. `;
    return [note(title, "The source is being read, before all the others\u2026"), h("p", {}, openings())];
  }
  if (view.outcome === "read") return [whatWasRead()];
  return [...whyNot(), h("p", {}, openings())];
}

function whyNot() {
  const { view } = state;
  if (view.state === "none") {
    return [
      note(
        "Without an e-mail nobody is asked for this source. Give it as a file; or click SaysWhere at the top left and " +
          "give an e-mail.",
      ),
    ];
  }
  if (view.outcome === "unasked") return unasked();
  const words = view.outcome === "address" ? "Read it now" : "Try again";
  const isAbleTo = /error|busy|address/.test(view.outcome);
  return [h("p", {}, view.unread, " ", isAbleTo && button(again, words))];
}

function unasked() {
  const others = waiting().length;
  const what =
    "The text itself describes this source and no list has it, so nothing of it was sent out. To look it up, these " +
    "words would go to Crossref, and where it has no such work to arXiv or DataCite, OpenAlex, Europe PMC and Open " +
    "Library, signed with your e-mail:";
  return [
    h("p", {}, what),
    h("p", { class: "query", translate: "no" }, state.view.query),
    h("p", {}, button(again, "Look it up"), others > 1 && [" ", allWords(t`all ${others} such sources`)]),
  ];
}

function whatWasRead() {
  const { view } = state;
  const { given, file, part, where, without, unread, places = [] } = view;
  const mayLosePlace = places.some(({ opens }) => opens.startsWith(FROM_PMC));
  return note(
    "Read: ",
    given ? t`your file, ${file}. ` : `${spoken(PARTS[part] || part)}${where ? `, ${where}` : ""}. `,
    unread && [unread, " "],
    MAY_DO_BETTER.test(without) && [button(again, "Try again"), " "],
    openings(),
    mayLosePlace &&
      ". If PubMed Central opens at its top, it has checked the browser first and lost the place: find the words " +
        "there with Ctrl+F.",
  );
}

/** Some service has not answered, so that the reference may be told of otherwise tomorrow. */
export function unreached() {
  const { unreached: who, outcome } = state.view;
  if (!who || outcome === "error") return "";
  return note(t`${who}, so the reference is not fully checked. `, button(again, "Try again"));
}

/** The hint that the source may be another one than it should. */
export function apart() {
  const { apart: hint, hinted } = state.view;
  if (!hint?.length) return "";
  const [nearer, all] = hint;
  const [confirmed, of] = hinted;
  const soFar = of > FEW && t` Under it you have confirmed ${confirmed} of ${of} sources so far.`;
  const odds = "This hint finds one wrong source in eight or so, and may stand at a right one.";
  return h(
    "p",
    { class: "hint" },
    t`The source may be about something else: ${nearer} of the ${all} others read share more words with the phrase. `,
    h("small", {}, odds, soFar),
  );
}
