import { h, icon } from "../dom.js";
import { LABEL_TEXT, agoText, n, pct } from "../format.js";
import { data, jobsFor } from "../store.js";
import { setParams } from "../router.js";
import { chip, companyLink, empty, monogram } from "../ui.js";
import { radar } from "../radar.js";
import { openJob } from "../drawer.js";
import { reveal } from "../fx.js";

const MAX = 3;

/** Up to three companies side by side. The choice lives in the URL (?c=a,b,c) so a comparison can be shared. */
export function render(root, params) {
  const ids = (params.c || "").split(",").filter((id) => data.companyById.has(id)).slice(0, MAX);
  const picks = ids.map((id) => data.companyById.get(id));
  const options = data.companies.slice().sort((a, b) => a.name.localeCompare(b.name));
  const set = (list) => setParams({ c: list.join(",") });

  const pickers = h("div", { class: "toolbar" },
    ...Array.from({ length: Math.min(picks.length + 1, MAX) }, (_, i) => h("select", { class: "input", "aria-label": `Company ${i + 1}`,
      onchange: (e) => { const next = ids.slice(); if (e.target.value) next[i] = e.target.value; else next.splice(i, 1); set([...new Set(next)]); } },
      h("option", { value: "" }, i < picks.length ? "Remove" : "Add a company"),
      options.map((c) => h("option", { value: c.id, selected: ids[i] === c.id }, c.name)))));

  const rows = [
    ["Open roles in India", (c) => n(c.open_jobs)],
    ["Median time listed", (c) => (c.median_age_days == null ? "n/a" : `${c.median_age_days} days`)],
    ["Listed 90+ days", (c) => (c.ranked ? pct(c.over_90_pct) : "n/a (fewer than 5 roles)")],
    ["Show a warning signal", (c) => n(jobsFor(c.id).filter((j) => j.assessment.signal_keys.length).length)],
    ["Reposted roles", (c) => n(c.reposted_jobs)],
    ["New in last 7 days", (c) => (c.new_observed_last_7_days == null ? "n/a" : n(c.new_observed_last_7_days))],
    ["Stopped appearing, 30 days", (c) => n(c.unavailable_last_30_days)],
    ...Object.keys(LABEL_TEXT).map((k) => [LABEL_TEXT[k], (c) => n(c.label_counts[k]), k]),
    ["Last successfully checked", (c) => agoText(c.last_verified_at)],
  ];

  const body = picks.length < 2
    ? h("div", { class: "card" }, empty("Pick at least two companies", "Add companies above to see their roles side by side.", "compare"))
    : h("div", { class: "card sr", style: "overflow:auto" }, h("table", { class: "table compare" },
        h("thead", null, h("tr", null, h("th", { scope: "col" }, h("span", { class: "sr-only" }, "Measure")), picks.map((c) => h("th", { scope: "col" }, h("a", { href: companyLink(c), style: "display:flex;gap:10px;align-items:center;color:var(--text)" }, monogram(c), c.name))))),
        h("tbody", null,
          h("tr", null, h("th", { scope: "row" }, "Age map"), picks.map((c) => h("td", null, h("div", { class: "radar-stage small" }, radar(jobsFor(c.id), { compact: true, sweep: false, onOpen: (j) => openJob(j.id) }).el)))),
          rows.map(([label, fn, k]) => h("tr", null, h("th", { scope: "row" }, k ? chip(k) : label), picks.map((c) => h("td", { class: "num" }, fn(c))))))));

  root.replaceChildren(h("div", { class: "page" },
    h("div", { class: "page-head" }, h("h1", null, "Compare companies"), h("p", { class: "muted" }, "Up to three companies side by side. A bigger company will naturally have more long-listed roles, so compare shares, not just counts.")),
    pickers, body));
  reveal(root);
}
