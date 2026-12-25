import { h, icon } from "../dom.js";
import { LABEL_TEXT, agoText, age, dateText, n, pct } from "../format.js";
import { data, jobsFor, unavailableFor } from "../store.js";
import { go, href, setParams } from "../router.js";
import { chip, empty, jobRow, labelSplit, monogram, stat } from "../ui.js";
import { openJob } from "../drawer.js";
import { radar } from "../radar.js";
import { reveal, stagger } from "../fx.js";

const SORTS = {
  open: ["Most open roles", (a, b) => b.open_jobs - a.open_jobs],
  old: ["Largest share listed 90+ days", (a, b) => (b.ranked - a.ranked) || (b.over_90_pct ?? -1) - (a.over_90_pct ?? -1)],
  name: ["Name A to Z", (a, b) => a.name.localeCompare(b.name)],
};

/** Persistent list on the left, detail on the right. On a phone the detail takes the whole screen with a Back button. */
export function render(root, params, parts) {
  const selectedId = parts[1] ? decodeURIComponent(parts[1]) : null;
  const selected = selectedId && data.companyById.get(selectedId);
  const sortKey = SORTS[params.sort] ? params.sort : "open";
  const q = (params.q || "").toLowerCase();

  const search = h("input", { class: "input", type: "search", placeholder: "Find a company", value: params.q || "", "aria-label": "Find a company" });
  let t; search.addEventListener("input", () => { clearTimeout(t); t = setTimeout(() => setParams({ q: search.value }), 150); });
  const sort = h("select", { class: "input", "aria-label": "Sort companies", onchange: (e) => setParams({ sort: e.target.value }) },
    Object.entries(SORTS).map(([k, [text]]) => h("option", { value: k, selected: k === sortKey }, text)));

  const rows = data.companies.filter((c) => !q || c.name.toLowerCase().includes(q)).sort(SORTS[sortKey][1]);
  const keep = { q: params.q, sort: params.sort };

  const list = h("div", { class: "explorer-list" },
    selected ? null : h("h1", { class: "sr-only" }, "Companies"),
    h("div", { class: "explorer-tools" }, h("div", { class: "search" }, icon("search", 16), search), sort,
      h("div", { class: "faint", style: "font-size:12px", "aria-live": "polite" }, `${rows.length} of ${data.companies.length} companies · sorted by ${SORTS[sortKey][0].toLowerCase()}`)),
    h("ul", { role: "listbox", "aria-label": "Companies" }, rows.map((c) => h("li", { role: "none" },
      h("button", { class: "list-row", type: "button", role: "option", "aria-selected": c.id === selectedId ? "true" : "false", onclick: () => go(`/companies/${encodeURIComponent(c.id)}`, keep) },
        monogram(c), h("div", { class: "grow" }, h("div", { class: "t" }, c.name), h("div", { class: "s" }, c.open_jobs ? `${c.open_jobs} open · ${c.ranked ? pct(c.over_90_pct) + " listed 90+ days" : "too few roles to compare"}` : "No open roles")))))),
    !rows.length && h("div", { class: "empty recovery" }, icon("search", 28), h("h2", null, `No company matches “${params.q}”`), h("p", null, "Check the spelling, or show every company."),
      h("button", { class: "btn primary", type: "button", onclick: () => setParams({ q: "" }) }, "Clear search")));

  const detail = h("div", { class: "explorer-detail" },
    selected ? detailFor(selected) : h("div", { class: "empty" }, icon("company", 32), h("h2", null, "Choose a company"), h("p", null, "See its open roles, how old they are, and when we last checked its career page.")));

  const back = h("button", { class: "btn back-btn", type: "button", onclick: () => go("/companies", keep) }, icon("back", 16), "Companies");
  root.replaceChildren(h("div", { class: `explorer${selected ? " show-detail" : ""}` }, list, detail, back));
  if (selected) { const el = list.querySelector('[aria-selected="true"]'); el?.scrollIntoView({ block: "nearest" }); detail.scrollTop = 0; }
}

function detailFor(c) {
  const jobs = jobsFor(c.id).slice().sort((a, b) => b.age_days - a.age_days);
  const gone = unavailableFor(c.id);
  const body = h("div", { class: "reveal" },
    h("div", { style: "display:flex;gap:16px;align-items:center;margin-bottom:20px" }, monogram(c, true),
      h("div", null, h("h1", { style: "font-size:var(--fs-xl)" }, c.name), h("div", { class: "muted" }, `Career page on ${c.source}. Last successfully checked ${agoText(c.last_verified_at)}.`))),
    h("div", { class: "grid stats" },
      stat(n(c.open_jobs), "Open roles in India", null, "jobs"),
      stat(c.median_age_days == null ? "n/a" : `${c.median_age_days} days`, "Median time listed", "Per the job board's date", "clock"),
      stat(c.ranked ? pct(c.over_90_pct) : "n/a", "Listed 90+ days", c.ranked ? null : "Fewer than 5 roles, so no comparison", "alert"),
      stat(c.new_observed_last_7_days == null ? "n/a" : n(c.new_observed_last_7_days), "New in last 7 days", "Seen after tracking began", "company"),
      stat(n(c.unavailable_last_30_days), "Stopped appearing, 30 days", "Not proof they were filled", "x")),
    h("div", { class: "grid two section" },
      h("section", { class: "card sr" }, h("h2", { class: "card-title" }, "Labels for this company"), labelSplit(c.label_counts, c.open_jobs, (k) => href("/jobs", { company: c.id, label: k })),
        c.reposted_jobs ? h("p", { class: "sub", style: "margin-top:10px" }, `${c.reposted_jobs} role${c.reposted_jobs === 1 ? "" : "s"} reposted after an identical listing closed.`) : null),
      jobs.length ? h("section", { class: "card sr" }, h("h2", { class: "card-title" }, "Age map"), h("p", { class: "sub" }, "One dot per role. Closer to the centre is newer."),
        h("div", { class: "radar-stage small" }, radar(jobs, { compact: true, sweep: false, onOpen: (j) => openJob(j.id) }).el)) : null),
    h("p", { style: "margin-top:12px" }, h("a", { class: "btn", href: href("/compare", { c: c.id }) }, icon("compare", 16), "Compare with other companies")),
    h("section", { class: "section" }, h("h2", null, `Open roles (${jobs.length})`), h("p", { class: "sub", style: "margin-bottom:8px" }, "Longest listed first. ", jobs.length ? h("a", { class: "tap", href: href("/jobs", { company: c.id }) }, "Open these in Roles with filters") : null),
      jobs.length ? h("div", { class: "card flat", style: "padding:0;overflow:hidden" }, jobs.slice(0, 80).map((j) => jobRow(j, { showCompany: false, onOpen: (x) => openJob(x.id) })))
        : empty("No open roles in India right now"),
      jobs.length > 80 && h("p", { style: "margin-top:12px" }, h("a", { class: "tap", href: href("/jobs", { company: c.id }) }, `See all ${jobs.length} roles`))),
    gone.length ? h("section", { class: "section" }, h("h2", null, "Recently stopped appearing"),
      h("p", { class: "muted", style: "margin-bottom:8px" }, "Left this company's page in the last 30 days. We cannot tell whether the role was filled or removed."),
      h("div", { class: "card flat", style: "padding:0" }, gone.slice(0, 20).map((u) => h("div", { class: "list-row" },
        h("div", { class: "grow" }, h("div", { class: "t" }, u.title), h("div", { class: "s" }, `Stopped appearing ${dateText(u.unavailable_since)} after ${age(u.listed_days)}`)))))) : null);
  queueMicrotask(() => { reveal(body); const l = body.querySelector(".jobrow")?.parentElement; if (l) stagger(l); });
  return body;
}
