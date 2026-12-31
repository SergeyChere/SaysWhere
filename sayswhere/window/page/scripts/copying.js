// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (C) 2026 SergeyChere
// Copying: the words that are selected; or with nothing selected the phrase, the place that is picked, and the source.

import { byId } from "./elements.js";
import { t } from "./language.js";
import { say } from "./messages.js";
import { picked, state } from "./state.js";

export const selected = () => String(getSelection()).trim();

/** Whether the person is selecting words in the panel, which must not be drawn anew then. */
export function isSelecting() {
  const { isCollapsed, anchorNode } = getSelection();
  return !isCollapsed && Boolean(byId("panel")?.contains(anchorNode));
}

export async function copy(text, what) {
  try {
    await navigator.clipboard.writeText(text);
    say(t`${what} is copied`);
  } catch {
    say("The browser does not let it be copied: select the words and press Ctrl+C");
  }
}

function copyAll(event) {
  const { at, view, side } = state;
  if (selected() || !at || !view?.text || side !== "check" || event.target.closest?.("input")) return;
  const place = picked();
  const words = [view.text, place?.text, view.entry].filter(Boolean).join("\n\n");
  event.clipboardData.setData("text/plain", words);
  event.preventDefault();
  say(place ? "The phrase, the place and the source are copied" : "The phrase is copied");
}

export const listen = () => document.addEventListener("copy", copyAll);
