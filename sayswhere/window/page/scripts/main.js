// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (C) 2026 SergeyChere
// The page begins: with the manuscript that its address names, or with all of them.

import { start } from "./beginning.js";
import * as clocks from "./clock.js";
import * as copying from "./copying.js";
import * as keys from "./keys.js";
import { likely, speak } from "./language.js";
import { open } from "./manuscript.js";
import { atTheEnd } from "./messages.js";
import * as panel from "./panel.js";
import { ask } from "./server.js";
import * as states from "./state.js";

const NOW_AND_THEN = 45000; // milliseconds
const NAMED = /^#([0-9a-f]{16})$/; // the fingerprint of a manuscript

states.drawsWith(panel.drawAll);
for (const part of [clocks, copying, keys, panel]) part.listen();

// the page is open: a SaysWhere without a terminal stops when none is
const here = setInterval(() => ask("here", {}).catch(() => {}), NOW_AND_THEN);
atTheEnd(() => clearInterval(here));
addEventListener("pagehide", () =>
  navigator.sendBeacon("/api/here", new Blob(['{"closed": true}'], { type: "application/json" })),
);

self.known = { ...states, ...clocks, ask }; // for whoever looks into the page: the tests, or a person at the console

await speak(likely()).catch(() => {}); // English is always there
const named = NAMED.exec(location.hash)?.[1];
if (named) open(named);
else start();
