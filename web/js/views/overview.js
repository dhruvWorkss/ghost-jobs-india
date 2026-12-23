import { h, icon } from "../dom.js";
import { LABEL_TEXT, EVENT_TEXT, n, pct, dateText } from "../format.js";
import { BUCKETS, data } from "../store.js";
import { go, href } from "../router.js";
import { ageBars, labelDonut, mount } from "../charts.js";
import { chip, companyLink, empty, freshnessNotice, monogram, stat } from "../ui.js";
import { openJob } from "../drawer.js";
import { radar as makeRadar, COLORS } from "../radar.js";
import { reveal, whenVisible } from "../fx.js";
import { trendLines } from "../charts.js";

function heroRadar() {
  const ns = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(ns, "svg");
  svg.setAttribute("class", "radar");
  svg.setAttribute("viewBox", "0 0 360 360");
  svg.setAttribute("aria-hidden", "true");
  svg.innerHTML = `
    <defs><linearGradient id="sw" x1="1" y1="0" x2="0" y2="0"><stop offset="0" stop-color="#72b6a8" stop-opacity=".4"/><stop offset="1" stop-color="#72b6a8" stop-opacity="0"/></linearGradient></defs>
    <g fill="none" stroke="#72b6a8" stroke-opacity=".28"><circle cx="180" cy="180" r="170"/><circle cx="180" cy="180" r="120"/><circle cx="180" cy="180" r="70"/><circle cx="180" cy="180" r="20"/>
    <path d="M180 10v340M10 180h340" stroke-opacity=".16"/></g>
    <g class="sweep"><path d="M180 180 L350 180 A170 170 0 0 0 330 110 Z" fill="url(#sw)"/></g>
    <g fill="#d9a17e"><circle cx="248" cy="116" r="4"/><circle cx="120" cy="238" r="3.5" fill="#c77e83"/><circle cx="262" cy="214" r="3"/></g>`;
  return svg;
}

export function render(root) {
  const s = data.summary, t = s.totals;
  let focus = null;                       // one label the whole page is currently focused on, or null
  const R = makeRadar(data.jobs, { onOpen: (j) => openJob(j.id) });
  let ageChart, donutChart;

  const counts = () => BUCKETS.map((b) => ({ ...b, count: data.jobs.filter((j) => (!focus || j.label === focus) && b.test(j.age_days)).length }));
  const focusBar = h("div", { class: "focusbar", "aria-live": "polite" });
  const legend = h("div", { class: "legend", role: "group", "aria-label": "Focus the radar on a label" });

  function paintLegend() {
    legend.replaceChildren(...Object.keys(LABEL_TEXT).map((k) => h("button", {
      type: "button", class: `legend-btn${focus === k ? " on" : ""}`, "aria-pressed": focus === k ? "true" : "false",
      onclick: () => setFocus(focus === k ? null : k) }, chip(k), h("span", { class: "num muted" }, n(s.label_counts[k])))));
  }
  function paintBar() {
    if (!focus) { focusBar.replaceChildren(h("span", { class: "muted" }, "Each dot is one open role. Closer to the centre means newer. Hover a dot to see it, click to open it. Pick a label to focus everything on this page.")); return; }
    const c = s.label_counts[focus];
    focusBar.replaceChildren(h("span", null, "Focused on ", chip(focus), ` ${n(c)} roles`),
      h("span", { class: "grow" }),
      h("a", { class: "btn", href: href("/jobs", { label: focus }) }, "See these roles ", icon("right", 14)),
      h("button", { class: "btn ghost", type: "button", onclick: () => setFocus(null) }, "Clear focus"));
  }
  function setFocus(label) {
    focus = label;
    R.setFocus(label);
    paintLegend(); paintBar();
    ageChart?.setOption(ageBars(counts(), label ? COLORS[label] : null)(), true);
    donutChart?.setOption(labelDonut(s.label_counts, LABEL_TEXT, label)(), true);
  }

  const wrap = h("div", { class: "page" });
  wrap.append(
    h("div", { class: "reveal" }, freshnessNotice(s)),
    h("section", { class: "hero reveal", style: "margin-top:16px" }, heroRadar(),
      h("h1", null, "See beyond the job listing."),
      h("p", null, `We check the public career pages of ${n(t.companies)} companies hiring in India, every day. We show how long each role has been listed and which ones show signs they may not be hiring. We never claim a job is fake.`),
      h("div", { class: "actions" },
        s.label_counts.may_not_be_hiring > 0
          ? h("a", { class: "btn", href: href("/jobs", { label: "may_not_be_hiring" }) }, `May not be hiring (${n(s.label_counts.may_not_be_hiring)})`)
          : h("a", { class: "btn", href: href("/jobs", { age: "180+" }) }, `Listed 180+ days (${n(s.age_buckets[4].count)})`),
        h("a", { class: "btn ghost", href: href("/companies") }, "Explore companies"),
        h("a", { class: "btn ghost", href: href("/method") }, "How it works"))),

    h("div", { class: "grid stats six section" },
      stat({ n: t.open_jobs }, "Open roles in India", "Listed on company pages today", "teal", "jobs"),
      stat({ n: t.median_age_days, suffix: " days" }, "Median listing age", "Half are older than this", "sky", "clock"),
      stat({ n: t.over_90_pct, decimals: 1, suffix: "%" }, "Listed 90+ days", "Age alone is not proof", "peach", "alert"),
      stat({ n: t.early_career_open }, "Early-career roles", `${pct(t.early_career_over_90_pct)} listed 90+ days`, "violet", "company"),
      stat({ n: t.with_warning_signals }, "Show a warning signal", "Any strength, any age", "rose", "info"),
      stat({ n: t.unavailable_last_30_days }, "Stopped appearing, 30 days", "Not proof they were filled", "gold", "x")),

    h("section", { class: "section card sr" },
      h("div", { class: "radar-head" }, h("div", null, h("h2", { style: "font-size:var(--fs-lg)" }, "Every open role on one radar"),
        h("p", { class: "sub" }, `${n(data.jobs.length)} real roles. Rings mark 30 days, 90 days, 6 months, 1 year and 2 years listed.`)), legend),
      focusBar,
      h("div", { class: "radar-stage" }, R.el),
      h("p", { class: "faint", style: "font-size:12px;margin-top:8px" }, "The angle around the circle is only a spread to keep dots apart and means nothing. The brighter flashes are roles listed 180 days or more.")),

    h("div", { class: "grid two section" },
      h("section", { class: "card sr" }, h("h3", null, "How long roles have been listed"), h("p", { class: "sub" }, "Click a bar to see those roles. Follows the focus above."),
        h("div", { class: "chart", id: "c-age", role: "img", "aria-label": `Open roles by listing age: ${s.age_buckets.map((b) => `${b.label} ${b.count}`).join(", ")}.` })),
      h("section", { class: "card sr" }, h("h3", null, "Labels"), h("p", { class: "sub" }, "Click a slice to focus the whole page on it."),
        h("div", { class: "chart", id: "c-label", role: "img", "aria-label": Object.entries(s.label_counts).map(([k, v]) => `${LABEL_TEXT[k]} ${v}`).join(", ") }))),

    h("div", { class: "grid two section" }, watchlist(), recent()),
    h("section", { class: "section sr" }, h("h2", null, "Trends"), trends()));

  root.replaceChildren(wrap);
  paintLegend(); paintBar();
  reveal(wrap);
  const agePane = wrap.querySelector("#c-age"), donutPane = wrap.querySelector("#c-label");
  whenVisible(agePane, () => { ageChart = mount(agePane, ageBars(counts()), (p) => go("/jobs", { age: BUCKETS[p.dataIndex].key, label: focus })); });
  whenVisible(donutPane, () => { donutChart = mount(donutPane, labelDonut(s.label_counts, LABEL_TEXT, focus), (p) => setFocus(focus === p.data.key ? null : p.data.key)); });
}

/** Companies with the largest share of long-listed roles. Only companies with enough roles are ranked. */
function watchlist() {
  const ranked = data.companies.filter((c) => c.ranked).sort((a, b) => b.over_90_pct - a.over_90_pct || b.open_jobs - a.open_jobs).slice(0, 6);
  return h("section", { class: "card sr" },
    h("h3", null, "Highest share of long-listed roles"),
    h("p", { class: "sub", style: "margin-bottom:8px" }, "Companies with at least 5 open roles. A high share can be normal for large employers."),
    h("div", null, ranked.map((c) => h("a", { class: "list-row", href: companyLink(c), style: "text-decoration:none" },
      monogram(c), h("div", { class: "grow" }, h("div", { class: "t" }, c.name), h("div", { class: "s" }, `${c.open_jobs} open roles`)),
      h("span", { class: "num", style: "color:var(--peach)" }, pct(c.over_90_pct))))));
}

function recent() {
  const ev = (data.events?.events || []).filter((e) => ["reposted", "title_changed", "locations_changed", "reappeared"].includes(e.type)).slice(0, 6);
  const gone = (data.events?.unavailable || []).slice(0, 6);
  const body = ev.length
    ? ev.map((e) => { const j = data.jobById.get(e.job_id); return h("button", { class: "list-row", type: "button", onclick: () => j && openJob(j.id) },
        h("div", { class: "grow" }, h("div", { class: "t" }, j ? j.title : "A job that is no longer listed"), h("div", { class: "s" }, `${EVENT_TEXT[e.type]}  ${dateText(e.date)}`))); })
    : gone.map((u) => h("a", { class: "list-row", href: u.url || undefined, target: "_blank", rel: "noopener noreferrer" },
        h("div", { class: "grow" }, h("div", { class: "t" }, u.title), h("div", { class: "s" }, `${u.company}. Stopped appearing ${dateText(u.unavailable_since)} after ${u.listed_days} days`))));
  return h("section", { class: "card sr" }, h("h3", null, ev.length ? "Recent changes" : "Recently stopped appearing"),
    h("p", { class: "sub", style: "margin-bottom:8px" }, ev.length ? "Real changes we observed since tracking began." : "These left the company page in the last 30 days. We cannot tell whether they were filled."),
    body.length ? h("div", null, body) : empty("Nothing to show yet", "Changes appear here once the tracker has seen them."));
}

function trends() {
  const t = data.trends;
  if (t.status !== "ok") {
    return h("div", { class: "card" },
      h("div", { class: "notice info" }, icon("info"), h("div", null, h("b", null, "Not enough history for trends yet. "), t.note,
        t.baseline_date ? ` The first check on ${dateText(t.baseline_date)} is the starting point, so its ${n(t.days[0]?.baseline_jobs)} roles are not counted as new.` : "")),
      t.days.length ? h("table", { class: "table", style: "margin-top:12px" }, h("thead", null, h("tr", null, ["Day", "Open", "Newly listed", "Stopped appearing"].map((x) => h("th", null, x)))),
        h("tbody", null, t.days.map((d) => h("tr", null, h("td", null, dateText(d.date)), h("td", { class: "num" }, n(d.open)), h("td", { class: "num" }, d.baseline_jobs != null ? "starting point" : n(d.new)), h("td", { class: "num" }, d.baseline_jobs != null ? "starting point" : n(d.gone)))))) : null);
  }
  const pane = h("div", { class: "chart", id: "c-trend", role: "img", "aria-label": "Daily newly listed and stopped-appearing roles." });
  whenVisible(pane, () => mount(pane, trendLines(t.days.filter((d) => d.baseline_jobs == null))));
  return h("div", { class: "card" }, pane);
}
