// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (C) 2026 SergeyChere
// "Quit": SaysWhere stops.

import { h } from "./elements.js";
import { over, tried } from "./messages.js";
import { ask } from "./server.js";

const quit = tried(async () => {
  await ask("quit", { sure: true });
  over(
    "SaysWhere is closed",
    "What you answered and chose is kept. You can close this page; start SaysWhere again when you need it.",
  );
});

export const quitButton = () => h("button", { onclick: quit, title: "Stop SaysWhere; your work is kept" }, "Quit");
