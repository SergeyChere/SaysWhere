// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (C) 2026 The Minga contributors
// Elements of the page.

export const byId = (id) => document.getElementById(id);

/** An element. Text put into it is text, never markup. `more`: its attributes; what it does, by the name of the event,
 * "onclick"; and its `style`, an object. */
export function h(tag, more = {}, ...inside) {
  const e = document.createElement(tag);
  for (const [name, value] of Object.entries(more)) set(e, name, value);
  e.append(...inside.flat(3).filter(Boolean));
  return e;
}

function set(e, name, value) {
  if (name.startsWith("on")) e.addEventListener(name.slice(2), value);
  else if (name === "style") Object.assign(e.style, value);
  else if (value !== false && value != null) e.setAttribute(name, value === true ? "" : value);
}

export const LOGO = h("img", { src: "/logo.png", alt: "SaysWhere" }); // one for every head, so that it is loaded once
export const AWAY = { target: "_blank", rel: "noopener noreferrer" }; // a place is found only in a tab of its own

export const button = (does, ...words) => h("button", { onclick: does }, words);
export const link = (does, ...words) => h("button", { class: "link", onclick: does }, words);
export const note = (...words) => h("p", { class: "note" }, words);
export const key = (name) => h("kbd", {}, name);
