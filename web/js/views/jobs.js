import { h, icon } from "../dom.js";
import { LABEL_TEXT, RISK_TEXT, n } from "../format.js";
import { BUCKETS, data, queryJobs } from "../store.js";
import { parse, setParams } from "../router.js";
import { empty, jobRow } from "../ui.js";
import { openJob } from "../drawer.js";

const PAGE = 60;

export function render(root, params) {
  const f = { ...params };
  let shown = PAGE;

  const sel = (key, options, placeholder) => h("select", { class: "input", "aria-label": placeholder, onchange: (e) => { shown = PAGE; setParams({ [key]: e.target.value }); } },
    h("option", { value: "" }, placeholder), options.map(([v, t]) => h("option", { value: v, selected: f[key] === v }, t)));
  const check = (key, text) => h("label", { class: "btn ghost", style: "cursor:pointer" },
    h("input", { type: "checkbox", checked: f[key] === "1", onchange: (e) => setParams({ [key]: e.target.checked ? "1" : "" }) }), text);

  const search = h("input", { class: "input", type: "search", placeholder: "Search title, company or city", value: f.q || "", "aria-label": "Search jobs" });
  let t; search.addEventListener("input", () => { clearTimeout(t); t = setTimeout(() => { shown = PAGE; setParams({ q: search.value }); }, 180); });

  const list = h("div", { class: "card flat", style: "padding:0;overflow:hidden" });
  const count = h("div", { class: "count", "aria-live": "polite" });

  const companyOptions = data.companies.slice().sort((a, b) => a.name.localeCompare(b.name)).map((c) => [c.id, c.name]);
  const page = h("div", { class: "page" },
    h("div", { class: "page-head" }, h("h1", null, "All open roles"), h("p", { class: "muted" }, "Every listing we currently see on a company career page in India. Labels are hints, not verdicts.")),
    h("div", { class: "toolbar" },
      h("div", { class: "search" }, icon("search", 16), search),
      sel("label", Object.entries(LABEL_TEXT), "Any label"),
      sel("age", BUCKETS.map((b) => [b.key, b.label]), "Any age"),
      sel("risk", Object.entries(RISK_TEXT), "Any risk score"),
      sel("company", companyOptions, "Any company"),
      sel("sort", [["oldest", "Oldest first"], ["newest", "Newest first"], ["risk", "Highest risk score"], ["company", "Company A to Z"]], "Sort: oldest first"),
      check("early", "Early career"), check("signals", "Has a warning signal"),
      Object.keys(f).some((k) => k !== "job") && h("button", { class: "btn ghost", type: "button", onclick: () => { const p = {}; for (const k of Object.keys(f)) if (k !== "job") p[k] = ""; setParams(p); } }, "Clear filters")),
    count, list);
  root.replaceChildren(page);

  const rows = queryJobs(f);
  function paint() {
    count.textContent = `${n(rows.length)} of ${n(data.jobs.length)} roles`;
    list.replaceChildren(...(rows.length
      ? [...rows.slice(0, shown).map((j) => jobRow(j, { onOpen: (x) => openJob(x.id) })),
         rows.length > shown && h("button", { class: "list-row", type: "button", style: "justify-content:center;color:var(--teal)", onclick: () => { shown += PAGE; paint(); } }, `Show ${Math.min(PAGE, rows.length - shown)} more`)].filter(Boolean)
      : [empty("No roles match these filters", "Try removing a filter or searching for something broader.")]));
  }
  paint();
}
