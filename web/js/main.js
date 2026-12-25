import { h, icon, $ } from "./dom.js";
import { load, data } from "./store.js";
import { parse, onChange, onQuiet } from "./router.js";
import { disposeAll, loadCharts } from "./charts.js";
import * as drawer from "./drawer.js";
import * as palette from "./palette.js";
import * as overview from "./views/overview.js";
import * as companies from "./views/companies.js";
import * as jobs from "./views/jobs.js";
import * as method from "./views/method.js";
import * as compare from "./views/compare.js";
import * as savedView from "./views/saved.js";
import * as saved from "./saved.js";
import { reveal, stagger } from "./fx.js";
import { topbarBadge } from "./quality.js";

const ROUTES = [
  { path: "/", title: "Overview", icon: "overview", view: overview },
  { path: "/companies", title: "Companies", icon: "company", view: companies },
  { path: "/jobs", title: "Roles", icon: "jobs", view: jobs },
  { path: "/compare", title: "Compare", icon: "compare", view: compare },
  { path: "/saved", title: "Saved", icon: "bookmark", view: savedView },
  { path: "/method", title: "How it works", icon: "method", view: method },
];

const main = () => $("#view");
let lastKey = "";
const keyOf = (r) => { const { job, ...rest } = r.params; return r.path + "?" + JSON.stringify(rest); };

function route() {
  const r = parse();
  const top = "/" + (r.parts[0] || "");
  const entry = ROUTES.find((x) => x.path === top) || ROUTES[0];
  // Re-render the page only when the page itself (path plus filters) changed. Opening or closing the drawer must not.
  const { job, ...rest } = r.params;
  const key = r.path + "?" + JSON.stringify(rest);
  if (key !== lastKey) {
    lastKey = key;
    disposeAll();
    entry.view.render(main(), rest, r.parts);
    main().firstElementChild?.classList.add("page-enter");
    reveal(main());
    const first = main().querySelector(".card.flat");
    if (first && first.firstElementChild?.classList.contains("list-row")) stagger(first);
    document.title = `${entry.title} · Ghost Jobs India`;
    document.querySelectorAll(".nav-links a").forEach((a) => a.dataset.path === entry.path ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current"));
    if (!job) window.scrollTo({ top: 0 });
  }
  drawer.sync();
}

function logoMark() {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("class", "brand-mark");
  svg.setAttribute("viewBox", "0 0 32 32");
  svg.setAttribute("aria-hidden", "true");
  svg.innerHTML = '<circle cx="16" cy="16" r="14" class="mark-outer"/><circle cx="16" cy="16" r="8" class="mark-inner"/><circle cx="21" cy="12" r="2.6" class="mark-dot"/>';
  return svg;
}

function shell() {
  const nav = $("#nav");
  nav.replaceChildren(
    h("a", { class: "brand", href: "#/" },
      logoMark(), h("div", null, h("div", { class: "brand-name" }, "Ghost Jobs India"), h("div", { class: "brand-sub" }, "See beyond the listing"))),
    h("nav", { class: "nav-links", "aria-label": "Main" }, ROUTES.map((r) => h("a", { href: "#" + r.path, "data-path": r.path }, icon(r.icon, 18), r.title, r.path === "/saved" && h("span", { class: "badge", id: "saved-count", hidden: !saved.all().length }, saved.all().length)))),
    h("div", { class: "nav-foot" }, h("div", null, "Labels are hints, not proof."), h("div", null, "Public career pages only.")));

  $("#topbar").replaceChildren(
    h("button", { class: "btn cmd-trigger", type: "button", onclick: () => palette.open(), "aria-keyshortcuts": "Control+K" },
      h("span", { style: "display:inline-flex;gap:8px;align-items:center" }, icon("search", 16), "Search or jump to…"), h("span", { class: "kbd" }, "Ctrl K")),
    h("div", { class: "grow" }),
    topbarBadge(data.summary));
}

async function start() {
  try {
    await load("data/");
  } catch (err) {
    main().replaceChildren(h("div", { class: "page" }, h("div", { class: "notice stale", role: "alert" }, icon("alert"),
      h("div", { class: "grow" }, h("b", null, "The data could not be loaded. "), String(err.message), " Nothing is shown rather than showing something out of date."),
      h("button", { class: "btn primary", type: "button", onclick: () => location.reload() }, "Try again"))));
    return;
  }
  shell();
  palette.init();
  saved.onChange((ids) => { const b = document.getElementById("saved-count"); if (b) { b.textContent = ids.length; b.hidden = !ids.length; } });
  onChange(route);
  onQuiet((r) => { lastKey = keyOf(r); });        // a page that updated its own address bar has already repainted
  route();
  (window.requestIdleCallback || ((f) => setTimeout(f, 800)))(() => loadCharts());   // fetch the chart library after the page is usable
}
start();
