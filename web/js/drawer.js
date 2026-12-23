// Job detail drawer. Shows the three separate ideas side by side: listing age, risk score, label.
import { h, icon, clear } from "./dom.js";
import { BASIS_TEXT, EVENT_TEXT, STRENGTH_TEXT, RISK_TEXT, LABEL_TEXT, age, dateText, place } from "./format.js";
import { chip } from "./ui.js";
import { data, eventsFor } from "./store.js";
import { parse, setParams } from "./router.js";
import * as saved from "./saved.js";

const root = () => document.getElementById("drawer");
let lastFocus = null;

export function openJob(jobId) { setParams({ job: jobId }, { replace: false }); }
export function closeJob() { setParams({ job: "" }, { replace: true }); }

/** Called by main after every route change: makes the DOM match the ?job= parameter. */
export function sync() {
  const id = parse().params.job;
  const host = root();
  const job = id && data.jobById.get(id);
  if (!job) {
    if (!host.hidden) { host.hidden = true; clear(host); document.body.style.overflow = ""; lastFocus?.focus?.(); }
    return;
  }
  if (host.dataset.id === id && !host.hidden) return;
  lastFocus = document.activeElement;
  host.dataset.id = id;
  host.hidden = false;
  document.body.style.overflow = "hidden";
  clear(host).append(h("div", { class: "drawer-scrim", onclick: closeJob }), panel(job));
  host.querySelector(".close").focus();
}

function panel(j) {
  const a = j.assessment;
  const events = eventsFor(j.id);
  const warnings = a.signals.filter((s) => s.strength !== "context");
  return h("aside", { class: "drawer", role: "dialog", "aria-modal": "true", "aria-label": `Job details: ${j.title}` },
    h("button", { class: "btn icon ghost close", type: "button", "aria-label": "Close details", onclick: closeJob }, icon("x")),
    h("div", { class: "faint" }, j.company),
    h("h2", null, j.title),
    h("div", { style: "display:flex;gap:8px;flex-wrap:wrap;align-items:center" }, chip(j.label), j.early_career && h("span", { class: "tag" }, "Early career"),
      h("span", { class: "tag" }, j.source_status === "listed" ? "Listed on company page" : "Unavailable at source")),

    h("dl", { class: "kv" },
      h("dt", null, "Location"), h("dd", null, place(j.locations)),
      j.department && [h("dt", null, "Team"), h("dd", null, j.department)],
      h("dt", null, "Listing age"), h("dd", null, `${age(j.age_days)} (${j.age_days} days)`),
      h("dt", null, "Published"), h("dd", null, dateText(j.published_at)),
      h("dt", null, "First seen by us"), h("dd", null, dateText(j.first_seen)),
      h("dt", null, "Last seen"), h("dd", null, dateText(j.last_seen))),

    h("h2", null, "Why this label"),
    h("p", { class: "muted" }, BASIS_TEXT[j.label_basis], " ",
      j.label === "may_not_be_hiring" ? "This is a hint, not proof: a listing can stay up for ordinary reasons." : "An old listing is not proof that a company has stopped hiring."),

    h("h2", null, `Risk score ${a.score} (${RISK_TEXT[a.risk_level].toLowerCase()})`),
    h("p", { class: "muted", style: "margin-bottom:12px" }, "The score adds up the points below. It is not the chance that this job is fake or closed, and it is separate from the label above."),
    h("div", { class: "stack" }, a.signals.length
      ? a.signals.map((s) => h("div", { class: "signal" },
          h("div", { class: "row" }, h("span", null, signalName(s.key)), h("span", { class: "pts" }, `+${s.points}`)),
          h("div", { class: "st" }, STRENGTH_TEXT[s.strength]),
          h("div", { class: "ev" }, s.evidence)))
      : h("p", { class: "muted" }, "No warning signals. Listed less than 30 days ago, and nothing else stands out.")),
    h("p", { class: "faint", style: "margin-top:10px;font-size:12px" }, `Weights ${a.weights_version}. Assessed ${dateText(a.assessed_at)}. Weights are untested hypotheses.`),

    h("h2", null, "What we have seen"),
    h("ul", { class: "timeline" },
      events.map((e) => h("li", null, h("b", null, EVENT_TEXT[e.type]), " ", h("span", { class: "muted" }, dateText(e.date)), detail(e))),
      h("li", null, h("b", null, "First seen by this tracker"), " ", h("span", { class: "muted" }, dateText(j.first_seen)))),
    h("p", { class: "faint", style: "margin-top:8px;font-size:12px" }, "History starts when we began tracking. Earlier changes are unknown."),

    h("div", { style: "margin-top:20px;display:flex;gap:10px;flex-wrap:wrap" },
      j.url && h("a", { class: "btn", href: j.url, target: "_blank", rel: "noopener noreferrer" }, "Open the original listing ", icon("external", 15)),
      saveButton(j)),
    h("p", { class: "faint", style: "margin-top:8px;font-size:12px" }, "Saved roles stay in this browser only."));
}

function saveButton(j) {
  const btn = h("button", { class: "btn", type: "button", "aria-pressed": "false" });
  const paint = () => { const on = saved.has(j.id); btn.setAttribute("aria-pressed", String(on)); btn.replaceChildren(icon("bookmark", 15), on ? "Saved" : "Save role"); btn.classList.toggle("on", on); };
  btn.addEventListener("click", () => { saved.toggle(j.id); paint(); });
  paint();
  return btn;
}

const NAMES = { listing_age: "Listing age", evergreen_title: "Talent-pool wording", reposted: "Reposted", duplicate_listing: "Listed several times", reappeared: "Vanished and came back" };
const signalName = (k) => NAMES[k] || k;

function detail(e) {
  const d = e.detail || {};
  if (e.type === "title_changed") return h("div", { class: "muted" }, `"${d.from}" became "${d.to}"`);
  if (e.type === "locations_changed") return h("div", { class: "muted" }, `${(d.from || []).join(", ") || "none"} became ${(d.to || []).join(", ") || "none"}`);
  return null;
}

document.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && !root().hidden) { e.stopPropagation(); closeJob(); }
});
