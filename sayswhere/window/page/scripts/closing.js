// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (C) 2026 The Minga contributors
// "Quit": SaysWhere stops.

import { h } from "./elements.js";
import { over, tried } from "./messages.js";
import { ask } from "./server.js";
import { busy, state } from "./state.js";

const IN_THE_MIDDLE = "Close SaysWhere in the middle of a measurement? It goes on when you open the manuscript again.";

const quit = tried(async () => {
  if (state.now && busy() && !confirm(IN_THE_MIDDLE)) return;
  await ask("quit", { sure: true });
  over(
    "SaysWhere is closed",
    "What you answered and chose is kept. You can close this page; start SaysWhere again when you need it.",
  );
});

export const quitButton = () => h("button", { onclick: quit, title: "Stop SaysWhere; your work is kept" }, "Quit");
