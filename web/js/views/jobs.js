import { h, icon } from "../dom.js";
import { LABEL_TEXT, RISK_TEXT, n } from "../format.js";
import { AGE_FILTERS, data, queryJobs } from "../store.js";
import { parse, setParams } from "../router.js";
import { jobRow } from "../ui.js";
import { fromParams, hadInvalid, lensBar, recovery, toParams } from "../lens.js";
import { openJob } from "../drawer.js";

const PAGE = 60;
const SORT_TEXT = { oldest: "oldest listed first", newest: "newest first", risk: "highest risk score", company: "company A to Z" };

export function render(root, params) {
  const f = { ...(params.sort ? { sort: params.sort } : {}), ...fromParams(params) };       // only known filter values survive
  let shown = PAGE;

  const sel = (key, options, placeholder) => h("select", { class: "input", "aria-label": placeholder, onchange: (e) => { shown = PAGE; setParams({ [key]: e.target.value }); } },
    h("option", { value: "" }, placeholder), options.map(([v, t]) => h("option", { value: v, selected: f[key] === v }, t)));
  const check = (key, text) => h("label", { class: "btn ghost", style: "cursor:pointer" },
    h("input", { type: "checkbox", checked: f[key] === "1", onchange: (e) => setParams({ [key]: e.target.checked ? "1" : "" }) }), text);

  const search = h("input", { class: "input", type: "search", placeholder: "Search title, company or city", value: f.q || "", "aria-label": "Search jobs" });
  let t; search.addEventListener("input", () => { clearTimeout(t); t = setTimeout(() => { shown = PAGE; setParams({ q: search.value }); }, 180); });

  const list = h("div", { class: "card flat", style: "padding:0;overflow:hidden" });
  const count = h("div", { class: "count", "aria-live": "polite" });
  const bar = h("div", { class: "lens-slot" });

  const companyOptions = data.companies.slice().sort((a, b) => a.name.localeCompare(b.name)).map((c) => [c.id, c.name]);
  const page = h("div", { class: "page" },
    h("div", { class: "page-head" }, h("h1", null, "All open roles"), h("p", { class: "muted" }, "Every listing we currently see on a company career page in India. Labels are hints, not verdicts.")),
    h("div", { class: "toolbar" },
      h("div", { class: "search" }, icon("search", 16), search),
      sel("label", Object.entries(LABEL_TEXT), "Any label"),
      sel("age", AGE_FILTERS.map((b) => [b.key, b.label]), "Any listing age"),
      sel("risk", Object.entries(RISK_TEXT), "Any risk score"),
      sel("company", companyOptions, "Any company"),
      sel("sort", [["oldest", "Oldest first"], ["newest", "Newest first"], ["risk", "Highest risk score"], ["company", "Company A to Z"]], "Sort: oldest first"),
      check("early", "Early career"), check("signals", "Has a warning signal")),
    bar, list);
  root.replaceChildren(page);
  if (hadInvalid(params, f)) setParams({ ...toParams(f) }, { quiet: true });

  const rows = queryJobs(f);
  function paint() {
    bar.replaceChildren(h("p", { class: "sort-note" }, "Sorted by ", h("b", null, SORT_TEXT[f.sort] || SORT_TEXT.oldest)), lensBar(f, { matched: rows.length, total: data.jobs.length, hint: "Showing every open role. Use the filters above, or click a figure or chart on the Overview.",
      onChange: (patch) => { shown = PAGE; setParams(patch); } }));
    list.replaceChildren(...(rows.length
      ? [...rows.slice(0, shown).map((j) => jobRow(j, { onOpen: (x) => openJob(x.id) })),
         rows.length > shown && h("button", { class: "list-row", type: "button", style: "justify-content:center;color:var(--teal)", onclick: () => { shown += PAGE; paint(); } }, `Show ${Math.min(PAGE, rows.length - shown)} more`)].filter(Boolean)
      : [recovery(f, (patch) => { shown = PAGE; setParams(patch); })]));
  }
  paint();
}
