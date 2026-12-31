// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (C) 2026 SergeyChere
// Works that several of the sources cite, and the manuscript does not.

import { copy } from "./copying.js";
import { AWAY, h, link, note } from "./elements.js";
import { t } from "./language.js";
import { ask } from "./server.js";
import { draw, mine, state } from "./state.js";

/** Asked for when the list of references is shown, for Crossref has to name these works. */
async function look() {
  const { id } = state.paper;
  state.missing = { works: [] };
  const found = await ask(mine("/missing")).catch(() => null);
  if (!found || state.paper.id !== id) return;
  state.missing = found;
  draw(true);
}

export function missing() {
  const { missing: found, now } = state;
  if (!now.asks || now.read < now.of) return [];
  if (!found) look();
  const { works = [], lists } = found ?? {};
  if (!works.length) return [];
  const said = works.map((one) => `${asReference(one)}. ${one.link}`).join("\n");
  return [
    h("h3", {}, t`Cited by several of its sources, and not by the manuscript: ${works.length}`),
    note(
      t`A clue, and no reproach: look whether they belong there. ${lists} of the sources have their own lists of
        references at Crossref. `,
      link(() => copy(said, "The list"), "copy"),
    ),
    h("ol", { class: "missing" }, works.map(row)),
  ];
}

const asReference = ({ people, year, title, journal }) => [people, year, title, journal].filter(Boolean).join(", ");

function row(one) {
  const { title, people, year, journal, by } = one;
  const labels = by.map((key) => state.paper.sources[key]?.label).filter(Boolean);
  const which = labels.length ? `: ${labels.map((label) => `[${label}]`).join(", ")}` : "";
  return h(
    "li",
    {},
    h("a", { href: one.link, ...AWAY, translate: "no" }, title),
    h("div", { class: "note" }, [people, year, journal].filter(Boolean).join(", ")),
    h("div", { class: "note" }, t`cited by ${by.length} of its sources${which}`),
  );
}
