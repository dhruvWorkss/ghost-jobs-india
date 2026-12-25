// Command palette: Ctrl/Cmd+K or "/" opens it. Pages, companies, filters and jobs, all from the loaded data.
import { h, icon, clear } from "./dom.js";
import { LABEL_TEXT, place } from "./format.js";
import { data } from "./store.js";
import { go, href } from "./router.js";
import { openJob } from "./drawer.js";

let host, input, listEl, items = [], active = 0;

const PAGES = [["Overview", "/", "overview"], ["Companies", "/companies", "company"], ["All roles", "/jobs", "jobs"], ["Compare companies", "/compare", "compare"], ["Saved roles", "/saved", "bookmark"], ["How it works", "/method", "method"]];

function build(q) {
  const s = q.trim().toLowerCase();
  const out = [];
  const pages = PAGES.filter(([t]) => !s || t.toLowerCase().includes(s));
  pages.forEach(([t, path, ic]) => out.push({ g: "Go to", t, ic, run: () => go(path) }));
  Object.entries(LABEL_TEXT).filter(([, t]) => !s || `show ${t}`.toLowerCase().includes(s)).forEach(([k, t]) =>
    out.push({ g: "Filters", t: `Show: ${t}`, ic: "jobs", run: () => go("/jobs", { label: k }) }));
  if (!s || "early career".includes(s)) out.push({ g: "Filters", t: "Show: early-career roles", ic: "jobs", run: () => go("/jobs", { early: "1" }) });
  if (s) {
    data.companies.filter((c) => c.name.toLowerCase().includes(s)).slice(0, 6).forEach((c) =>
      out.push({ g: "Companies", t: c.name, sub: `${c.open_jobs} open roles`, ic: "company", run: () => go(`/companies/${encodeURIComponent(c.id)}`) }));
    data.jobs.filter((j) => `${j.title} ${j.company}`.toLowerCase().includes(s)).slice(0, 8).forEach((j) =>
      out.push({ g: "Roles", t: j.title, sub: `${j.company} · ${place(j.locations)}`, ic: "jobs", run: () => openJob(j.id) }));
  }
  return out;
}

function paint() {
  items = build(input.value);
  active = Math.min(active, Math.max(items.length - 1, 0));
  clear(listEl);
  let last = "";
  items.forEach((it, i) => {
    if (it.g !== last) { listEl.append(h("li", { class: "grp", role: "presentation" }, it.g)); last = it.g; }
    listEl.append(h("li", { role: "presentation" }, h("button", { type: "button", role: "option", id: `pal-${i}`, "aria-selected": i === active ? "true" : "false", onclick: () => choose(i) },
      icon(it.ic, 16), h("span", null, it.t), it.sub && h("span", { class: "faint", style: "margin-left:auto;font-size:12px" }, it.sub))));
  });
  if (!items.length) listEl.append(h("li", { class: "grp", role: "presentation" }, "No matches"));
  input.setAttribute("aria-activedescendant", items.length ? `pal-${active}` : "");
  listEl.querySelector('[aria-selected="true"]')?.scrollIntoView({ block: "nearest" });
}

function choose(i) { const it = items[i]; if (!it) return; close(); it.run(); }

let opener = null;
const BEHIND = ["nav", "topbar", "view"];                          // made inert while the palette is open, like the investigation panel
const setBehind = (on) => {
  for (const id of BEHIND) document.getElementById(id)?.toggleAttribute("inert", on);
  document.querySelector(".skip")?.toggleAttribute("inert", on);
};

export function open() {
  if (!host.hidden) return;
  opener = document.activeElement instanceof HTMLElement ? document.activeElement : null;
  host.hidden = false; setBehind(true);
  input.value = ""; active = 0; paint(); input.focus();
}
export function close() {
  if (host.hidden) return;
  host.hidden = true; setBehind(false);
  if (opener?.isConnected) opener.focus({ preventScroll: true });   // give the keyboard back where it was
  opener = null;
}

export function init() {
  host = document.getElementById("palette");
  input = h("input", { type: "text", placeholder: "Search companies, roles, or jump to a page", "aria-label": "Command palette", role: "combobox", "aria-expanded": "true", "aria-controls": "pal-list", autocomplete: "off", spellcheck: "false" });
  listEl = h("ul", { id: "pal-list", role: "listbox" });
  host.append(h("div", { class: "palette", role: "dialog", "aria-modal": "true", "aria-label": "Command palette" }, input, listEl,
    h("div", { class: "foot" }, h("span", null, h("span", { class: "kbd" }, "↑↓"), " move"), h("span", null, h("span", { class: "kbd" }, "Enter"), " open"), h("span", null, h("span", { class: "kbd" }, "Esc"), " close"))));
  host.addEventListener("mousedown", (e) => { if (e.target === host) close(); });
  input.addEventListener("input", () => { active = 0; paint(); });
  input.addEventListener("keydown", (e) => {
    if (e.key === "ArrowDown") { e.preventDefault(); active = (active + 1) % Math.max(items.length, 1); paint(); }
    else if (e.key === "ArrowUp") { e.preventDefault(); active = (active - 1 + items.length) % Math.max(items.length, 1); paint(); }
    else if (e.key === "Enter") { e.preventDefault(); choose(active); }
    else if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); close(); }
    else if (e.key === "Tab") e.preventDefault();                  // the palette has one control, so focus stays on it
  });
  document.addEventListener("keydown", (e) => {
    const typing = /^(INPUT|SELECT|TEXTAREA)$/.test(document.activeElement?.tagName);
    if ((e.key === "k" && (e.ctrlKey || e.metaKey)) || (e.key === "/" && !typing)) { e.preventDefault(); host.hidden ? open() : close(); }
  });
}
