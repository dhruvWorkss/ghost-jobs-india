// The "lens": the one set of filters that Overview, the radar, the charts, the figures and Roles all share.
// It lives in the URL (existing keys: label, age, risk, company, q, early, signals), so a link restores the exact view.
import { h, icon } from "./dom.js";
import { LABEL_TEXT, RISK_TEXT, n } from "./format.js";
import { AGE_FILTERS, data } from "./store.js";
import { chip } from "./ui.js";

export const LENS_KEYS = ["label", "age", "risk", "company", "q", "early", "signals"];

/** Only values we know are kept, so a mistyped or out-of-date link shows the whole picture instead of an empty one. */
const VALID = {
  label: (v) => v in LABEL_TEXT,
  age: (v) => AGE_FILTERS.some((b) => b.key === v),
  risk: (v) => v in RISK_TEXT,
  company: (v) => data.companyById.has(v),
  q: (v) => v.trim().length > 0,
  early: (v) => v === "1",
  signals: (v) => v === "1",
};
export function fromParams(params = {}) {
  const lens = {};
  for (const k of LENS_KEYS) if (params[k] && VALID[k](String(params[k]))) lens[k] = String(params[k]);
  return lens;
}
/** True when the link carried filter values we had to drop. */
export const hadInvalid = (params, lens) => LENS_KEYS.some((k) => params[k] && !lens[k]);
export const toParams = (lens) => Object.fromEntries(LENS_KEYS.map((k) => [k, lens[k] || ""]));
export const isActive = (lens) => LENS_KEYS.some((k) => lens[k]);

/** The chips for what is active, each with what removing it means. `text` is a string or an element. */
export function describe(lens) {
  const out = [];
  if (lens.label) out.push({ key: "label", text: chip(lens.label), plain: LABEL_TEXT[lens.label] || lens.label });
  if (lens.age) { const a = AGE_FILTERS.find((b) => b.key === lens.age); out.push({ key: "age", text: `Listed ${a ? a.label.toLowerCase() : lens.age}`, plain: `Listed ${a ? a.label.toLowerCase() : lens.age}` }); }
  if (lens.risk) out.push({ key: "risk", text: `Risk score: ${RISK_TEXT[lens.risk] || lens.risk}`, plain: `Risk score ${RISK_TEXT[lens.risk] || lens.risk}` });
  if (lens.company) { const c = data.companyById.get(lens.company); out.push({ key: "company", text: c ? c.name : lens.company, plain: c ? c.name : lens.company }); }
  if (lens.q) out.push({ key: "q", text: `Search: “${lens.q}”`, plain: `Search ${lens.q}` });
  if (lens.early) out.push({ key: "early", text: "Early career", plain: "Early career" });
  if (lens.signals) out.push({ key: "signals", text: "Has a warning signal", plain: "Has a warning signal" });
  return out;
}

/**
 * The shared chip bar. `matched` and `total` are what the figures below count, so nothing disagrees.
 * extra: optional elements placed after the count (for example a link to Roles).
 */
export function lensBar(lens, { matched, total, onChange, extra = [], hint = "" }) {
  const chips = describe(lens);
  if (!chips.length) return h("div", { class: "focusbar lensbar", "aria-live": "polite" }, h("span", { class: "muted" }, hint || "Showing every open role."), h("span", { class: "grow" }), h("span", { class: "count num muted" }, `${n(total)} open roles`));
  return h("div", { class: "focusbar lensbar", "aria-live": "polite" },
    h("span", { class: "muted" }, "Showing"),
    ...chips.map((c) => h("span", { class: "filter-chip" }, c.text, h("button", { type: "button", "aria-label": `Remove filter: ${c.plain}`, onclick: () => onChange({ [c.key]: "" }) }, "×"))),
    h("span", { class: "count num muted" }, `${n(matched)} of ${n(total)} open roles`),
    h("span", { class: "grow" }),
    ...extra,
    h("button", { class: "btn ghost", type: "button", onclick: () => onChange(Object.fromEntries(LENS_KEYS.map((k) => [k, ""]))) }, "Clear all"));
}

/** Shown when the lens matches nothing: name each filter and let the reader drop it, instead of a dead end. */
export function recovery(lens, onChange, what = "roles") {
  const chips = describe(lens);
  return h("div", { class: "empty recovery" }, icon("search", 28),
    h("h3", null, `No ${what} match all of these filters`),
    h("p", null, chips.length ? "Remove one to widen the view:" : "Try a broader search."),
    chips.length ? h("div", { class: "row-wrap" }, ...chips.map((c) => h("button", { class: "btn", type: "button", onclick: () => onChange({ [c.key]: "" }) }, `Remove: ${c.plain}`)),
      h("button", { class: "btn primary", type: "button", onclick: () => onChange(Object.fromEntries(LENS_KEYS.map((k) => [k, ""]))) }, "Clear all")) : null);
}
