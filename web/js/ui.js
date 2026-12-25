// Shared building blocks used by several views.
import { h, icon } from "./dom.js";
import { LABEL_TEXT, RISK_TEXT, age, agoText, n, place } from "./format.js";
import { href } from "./router.js";
import { countUp } from "./fx.js";

export const chip = (label) => h("span", { class: `chip ${label}` }, LABEL_TEXT[label]);
export const monogram = (c, big) => h("span", { class: `mono-badge${big ? " lg" : ""}`, "aria-hidden": "true" }, c.initials);

/** `value` is a string, or {n, suffix, decimals} for a number that counts up when it scrolls into view. */
export function stat(value, label, note, iconName, { onclick, pressed, animate = true } = {}) {
  const v = h("div", { class: "v num" }, typeof value === "object" ? "" : value);
  if (typeof value === "object") {
    if (value.n == null) v.textContent = "n/a";
    else if (animate) countUp(v, value.n, value);
    else v.textContent = new Intl.NumberFormat("en-IN", { minimumFractionDigits: value.decimals || 0, maximumFractionDigits: value.decimals || 0 }).format(value.n) + (value.suffix || "");
  }
  const kids = [iconName && h("span", { class: "stat-icon" }, icon(iconName, 16)), v, h("div", { class: "k" }, label), note && h("div", { class: "n" }, note)];
  // a figure that can set a filter is a real button, so it is reachable and announced as pressed or not
  return onclick
    ? h("button", { type: "button", class: `card flat stat stat-btn${animate ? " sr" : ""}`, "aria-pressed": String(!!pressed), onclick }, ...kids)
    : h("div", { class: `card flat stat${animate ? " sr" : ""}` }, ...kids);
}

export function empty(title, text, iconName = "search") {
  return h("div", { class: "empty" }, icon(iconName, 28), h("h2", null, title), text && h("p", null, text));
}

/** Always visible: tells the visitor how current the numbers are, and why. Never hides a stale or partial scan. */
export function freshnessNotice(summary) {
  const f = summary.freshness, s = summary.last_scan;
  const titles = { fresh: "Data is current", partial: "Data is partly current", stale: "Data is out of date", unknown: "Data freshness unknown" };
  const icons = { fresh: "check", partial: "alert", stale: "alert", unknown: "alert" };
  const when = f.data_as_of ? `Last successful check ${agoText(f.data_as_of)}.` : "";
  const failed = s && s.failed_companies && s.failed_companies.length
    ? ` Could not reach ${s.failed_companies.length} compan${s.failed_companies.length === 1 ? "y" : "ies"} in the latest check; their numbers are from an earlier check.` : "";
  return h("div", { class: `notice ${f.status}`, role: "status" }, icon(icons[f.status] || "info"),
    h("div", null, h("b", null, titles[f.status] || "Data status", "."), " ", f.reason, " ", when, failed));
}

export function jobRow(j, { showCompany = true, onOpen } = {}) {
  const a = j.assessment;
  return h("button", { class: "list-row jobrow", type: "button", onclick: () => onOpen(j) },
    h("div", { class: "grow" },
      h("div", { class: "job-title" }, j.title),
      h("div", { class: "meta" },
        chip(j.label),
        showCompany && h("span", null, j.company),
        h("span", null, place(j.locations)),
        h("span", { class: "num" }, `Listed ${age(j.age_days)}`),
        j.early_career && h("span", { class: "tag" }, "Early career"),
        h("span", { class: `risk ${a.risk_level}` }, "Risk score ", h("b", { class: "num" }, a.score)))),
    icon("right", 16));
}

export const companyLink = (c) => href(`/companies/${encodeURIComponent(c.id)}`);

/** Label bars. With `hrefFor`, each row is a link that opens exactly those roles in Roles. */
export function labelSplit(counts, total, hrefFor = null) {
  const rows = ["new", "recent", "old", "may_not_be_hiring"];
  return h("div", { class: "stack" }, rows.map((k) =>
    h(hrefFor && counts[k] ? "a" : "div", { class: `bar${hrefFor && counts[k] ? " bar-link" : ""}`, href: hrefFor && counts[k] ? hrefFor(k) : null },
      h("span", null, chip(k)),
      h("div", { class: "track" }, h("div", { class: `fill f-${k}`, style: `width:${total ? (counts[k] / total) * 100 : 0}%` })),
      h("span", { class: "num muted" }, n(counts[k])))));
}
