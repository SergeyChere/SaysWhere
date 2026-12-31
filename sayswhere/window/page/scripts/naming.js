// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (C) 2026 The Minga contributors
// A source that the person names, or gives as a file; and what goes out only when the person says so.

import { h } from "./elements.js";
import { look, news } from "./loading.js";
import { say, tried } from "./messages.js";
import { ask } from "./server.js";
import { draw, mine, state, waiting } from "./state.js";
import { go } from "./walking.js";

const KINDS = ".pdf,.docx,.epub,.txt,.md,.html,.htm";

/** The source has been named: its check opens; or several entries fit, and the person picks one. */
async function told({ choose, source }) {
  if (choose) {
    state.fits = choose;
    draw();
    return;
  }
  Object.assign(state, { typed: "", fits: null });
  const { at } = state;
  await news(await ask(mine("/state")));
  const { checks } = state;
  const one = checks.find((other) => other.phrase === at.phrase && other.source === source);
  await go(one ?? checks.find((other) => other.id === at.id));
}

const check = () => ({ phrase: state.at.phrase, source: state.at.source, cite: state.at.cite });

/** `more`: the `entry` that is meant, or what the person has `said`. */
export const choose = tried(async (more) => told(await ask(mine("/choose"), { ...check(), ...more })));

export const forget = tried(async () => {
  await ask(mine("/forget"), check());
  await told({ source: state.at.source });
});

export const give = tried(async (file) => {
  if (!state.at) {
    say("Open a phrase first: the file becomes its source");
    return;
  }
  say("Reading the file\u2026", 600);
  const { phrase, source, cite } = check();
  const address = `/file?phrase=${phrase}&source=${source}${cite == null ? "" : `&cite=${cite}`}`;
  const found = await ask(mine(address), file, file.name);
  say("");
  await told(found);
});

export function askForFile() {
  const field = h("input", { type: "file", accept: KINDS, onchange: () => field.files[0] && give(field.files[0]) });
  field.click();
}

/** The source is looked up and read once more. */
export const again = tried(async () => {
  await ask(mine("/again"), { source: state.at.source });
  await look(true);
});

/** The person has seen the words of all sources that no list has, and lets them go out. */
export const agree = tried(async () => {
  const sources = waiting();
  state.side = "sources";
  await news(await ask(mine("/agree"), { sources }));
});
