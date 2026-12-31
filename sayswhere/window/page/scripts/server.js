// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (C) 2026 SergeyChere
// Requests to SaysWhere on this computer.

import { worded } from "./language.js";
import { locked } from "./messages.js";

const START = document.querySelector("meta[name=start]").content; // the start of SaysWhere that served this page
const AGAIN = 1000; // milliseconds

function madeOf(body, name) {
  const headers = { "X-Start": START };
  if (body === undefined) return { headers };
  if (!(body instanceof Blob)) {
    return { method: "POST", body: JSON.stringify(body), headers: { ...headers, "Content-Type": "application/json" } };
  }
  const file = { "Content-Type": "application/octet-stream", "X-Name": encodeURIComponent(name) };
  return { method: "POST", body, headers: { ...headers, ...file } };
}

async function sent(path, how) {
  const send = () => fetch(`/api/${path}`, how);
  const later = () => new Promise((on) => setTimeout(on, AGAIN)).then(send);
  // one refusal does not mean that it has stopped; what the person does is sent once
  const answer = await (how.method ? send() : send().catch(later));
  if (answer.status !== 401) return answer;
  await fetch("/"); // the door gives the key of this start to the person's own browser
  return send();
}

/** A sentence comes as its words and what stands in them. */
const inWords = (_, one) => (one?.worded ? worded(one.worded, one.with) : one);

/** What SaysWhere says. With a `body`, something that the person does, or a file of that `name`. */
export async function ask(path, body, name) {
  let answer;
  try {
    answer = await sent(path, madeOf(body, name));
  } catch {
    throw new Error("SaysWhere is not running: start it again, then reload this page");
  }
  const said = JSON.parse(await answer.text(), inWords);
  if (answer.status === 401) locked();
  if (answer.status === 409) location.reload(); // it was started anew, and its phrases may have other numbers now
  if (!answer.ok) throw new Error(said.error || answer.statusText);
  return said;
}
