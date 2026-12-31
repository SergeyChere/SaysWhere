// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (C) 2026 SergeyChere
// Elements of the page.

import { spoken } from "./language.js";

const READ_OUT = ["alt", "placeholder", "title", "data-tell"]; // attributes that a person reads

export const byId = (id) => document.getElementById(id);

/** An element. Text put into it is text, never markup, and comes in the language of the window, unless the element says
 * `translate: "no"`: its words are those of others. `more`: its attributes; what it does, by the name of the event,
 * "onclick"; and its `style`, an object. */
export function h(tag, more = {}, ...inside) {
  const e = document.createElement(tag);
  const put = more.translate === "no" ? (one) => one : spoken;
  for (const [name, value] of Object.entries(more)) set(e, name, READ_OUT.includes(name) ? put(value) : value);
  e.append(...inside.flat(3).filter(Boolean).map(put));
  return e;
}

function set(e, name, value) {
  if (name.startsWith("on")) e.addEventListener(name.slice(2), value);
  else if (name === "style") Object.assign(e.style, value);
  else if (value !== false && value != null) e.setAttribute(name, value === true ? "" : value);
}

export const LOGO = h("img", { src: "/logo.png", alt: "SaysWhere" }); // one for every head, so that it is loaded once
export const AWAY = { target: "_blank", rel: "noopener noreferrer" }; // a place is found only in a tab of its own

/** Words of others: of a manuscript, a source, a reference. */
export const own = (...words) => h("span", { translate: "no" }, words);
export const button = (does, ...words) => h("button", { onclick: does }, words);
export const link = (does, ...words) => h("button", { class: "link", onclick: does }, words);
export const note = (...words) => h("p", { class: "note" }, words);
export const key = (name) => h("kbd", {}, name);
