// The investigation panel for one role. It answers four questions in this order:
//   1. What is it?           (title, company, label, three separate ideas: age, risk score, label)
//   2. What do we know?      (dates and where they come from, the warning signals and their evidence)
//   3. What don't we know?   (stated plainly, every time: what this data cannot establish)
//   4. What did we see?      (the timeline of real changes we observed)
// It is a modal dialog: the page behind it is made inert so the keyboard cannot wander off, and focus returns to
// whatever opened it. On a phone it is a bottom sheet.
import { h, icon, clear } from "./dom.js";
import { BASIS_TEXT, EVENT_TEXT, STRENGTH_TEXT, RISK_TEXT, LABEL_TEXT, age, dateText, place } from "./format.js";
import { chip, companyLink } from "./ui.js";
import { data, eventsFor } from "./store.js";
import { parse, setParams } from "./router.js";
import * as saved from "./saved.js";
import { toast } from "./toast.js";

const root = () => document.getElementById("drawer");
const BEHIND = ["nav", "topbar", "view"];                 // everything the dialog covers
let lastFocus = null;
let panelEl = null;

export function openJob(jobId) { setParams({ job: jobId }, { replace: false }); }
export function closeJob() { setParams({ job: "" }, { replace: true }); }

/** The address someone can send to open exactly this role's panel. */
export const investigationLink = (jobId) => `${location.origin}${location.pathname}#/jobs?job=${encodeURIComponent(jobId)}`;

const setBehindInert = (on) => BEHIND.forEach((id) => { const el = document.getElementById(id); if (el) el.inert = on; });
const skip = () => document.querySelector(".skip");

/** Called by main after every route change: makes the DOM match the ?job= parameter. */
export function sync() {
  const id = parse().params.job;
  const host = root();
  const job = id && data.jobById.get(id);
  if (!job) {
    if (!host.hidden) {
      host.hidden = true; clear(host); panelEl = null;
      document.body.style.overflow = "";
      setBehindInert(false); if (skip()) skip().inert = false;
      const back = lastFocus && lastFocus.isConnected && lastFocus !== document.body ? lastFocus : document.getElementById("view");
      back?.focus?.({ preventScroll: true });
      lastFocus = null;
    }
    return;
  }
  if (host.dataset.id === id && !host.hidden) return;
  if (host.hidden) lastFocus = document.activeElement;          // remember the opener only when first opening, not when switching roles
  host.dataset.id = id;
  host.hidden = false;
  document.body.style.overflow = "hidden";
  setBehindInert(true); if (skip()) skip().inert = true;
  panelEl = panel(job);
  clear(host).append(h("div", { class: "drawer-scrim", onclick: closeJob }), panelEl);
  panelEl.querySelector(".close").focus();
}

// ---------------------------------------------------------------- what we know and don't know

const SOURCES = {
  greenhouse: { name: "Greenhouse", field: "first_published" },
  lever: { name: "Lever", field: "createdAt" },
  ashby: { name: "Ashby", field: "publishedAt" },
};
const sourceOf = (j) => SOURCES[j.source] || { name: j.source, field: "its listing date" };
const daysBetween = (fromIso, toIso) => Math.max(0, Math.round((Date.parse(toIso.slice(0, 10)) - Date.parse(fromIso.slice(0, 10))) / 86400000));

/** One plain paragraph that says what the page is about, built only from this role's real fields. */
function summary(j) {
  const a = j.assessment, src = sourceOf(j);
  const dateSource = j.published_at ? `the date ${src.name} gives for it (${dateText(j.published_at)})` : `the day we first saw it (${dateText(j.first_seen)}), because the job board gives no date`;
  const warn = a.signals.filter((s) => s.strength !== "context");
  const signalText = warn.length ? `${warn.length} warning signal${warn.length === 1 ? "" : "s"}: ${warn.map((s) => signalName(s.key).toLowerCase()).join(", ")}.` : "No warning signals.";
  return `Listed for ${age(j.age_days)} (${j.age_days} days), counted from ${dateSource}. Label: ${LABEL_TEXT[j.label]}. ${signalText}`;
}

/** What this data cannot establish about THIS role. Always shown, never collapsed. */
export function unknowns(j) {
  const src = sourceOf(j), dq = data.summary.data_quality;
  const watched = daysBetween(j.first_seen, data.summary.generated_at);
  const out = [
    ["Whether anyone is actively recruiting",
     "A listing that stays on the page does not prove the company is recruiting for it. A company can also be hiring without updating its public career page. We only see the page, not the hiring process."],
    ["When this role was first advertised",
     j.published_at
       ? `The listing date comes from ${src.name} (its “${src.field}” field). A company can re-date, edit or re-create a listing, and the role may have been advertised elsewhere before.`
       : `${src.name} gives no date for this listing, so its age is counted from the day we first saw it. The real age could be longer.`],
    ["How long we have been watching",
     watched < 7
       ? `We first saw this role ${watched === 0 ? "today" : `${watched} day${watched === 1 ? "" : "s"} ago`}${dq ? `, and our tracking began ${dateText(dq.observation.first_scan_at)}` : ""}. That is too short to tell whether it has been reposted or changed before, so “no repost seen” means very little yet.`
       : `We have watched this role for ${watched} days. Anything before ${dateText(j.first_seen)} is unknown to us.`],
  ];
  if (j.source_status !== "listed") {
    out.push(["Why it left the page", `It stopped appearing on the company page. That does not prove the job was filled: it may have been paused, cancelled or moved. We do not know.`]);
  } else {
    out.push(["What happens if it disappears", "We would show it as “stopped appearing”. We would not say it was filled, because we cannot see why a listing is removed."]);
  }
  if (j.label === "old" && j.label_basis === "age_only") out.push(["Why this is Old, not “may not be hiring”", "The only thing against it is its age. Plenty of real roles stay open this long, for slow or pipeline hiring, so age alone is not evidence that nobody is hired."]);
  if (j.label === "may_not_be_hiring") out.push(["How firm this label is", "It is a hint from fixed rules (listed 90+ days plus warning signals). The rule weights are untested hypotheses, so treat it as a reason to look closer, not as a verdict."]);
  return out;
}

// ---------------------------------------------------------------- the panel

function panel(j) {
  const a = j.assessment;
  const events = eventsFor(j.id);
  const company = data.companyById.get(j.company_id);
  const live = h("div", { class: "sr-only", role: "status", "aria-live": "polite" });
  const titleId = `job-title-${j.id}`.replace(/[^\w-]/g, "_");
  const src = sourceOf(j);
  const aside = h("aside", { class: "drawer", role: "dialog", "aria-modal": "true", "aria-labelledby": titleId },
    h("div", { class: "drawer-head" },
      h("div", { class: "faint" }, company ? h("a", { href: companyLink(company) }, j.company) : j.company),
      h("button", { class: "btn icon ghost close", type: "button", "aria-label": "Close details", onclick: closeJob }, icon("x"))),
    h("h2", { id: titleId, class: "drawer-title" }, j.title),
    h("div", { class: "drawer-tags" }, chip(j.label), j.early_career && h("span", { class: "tag" }, "Early career"),
      h("span", { class: "tag" }, j.source_status === "listed" ? "Listed on company page" : "Stopped appearing"), h("span", { class: "tag" }, place(j.locations))),

    h("div", { class: "drawer-actions" },
      j.url && h("a", { class: "btn primary", href: j.url, target: "_blank", rel: "noopener noreferrer" }, "Open the original listing ", icon("external", 15)),
      copyButton("Copy link to this page", () => investigationLink(j.id), "Link copied", live),
      saveButton(j)),

    h("p", { class: "drawer-summary" }, summary(j)),

    h("div", { class: "trio", role: "group", "aria-label": "Three separate ideas" },
      h("div", { class: "trio-cell" }, h("div", { class: "k" }, "Listing age"), h("div", { class: "v num" }, `${j.age_days} days`), h("div", { class: "n" }, `Per ${src.name}'s date. Not proof of anything alone.`)),
      h("div", { class: "trio-cell" }, h("div", { class: "k" }, "Risk score"), h("div", { class: "v num" }, `${a.score}`, h("span", { class: "muted", style: "font-size:var(--fs-sm)" }, ` ${RISK_TEXT[a.risk_level].toLowerCase()}`)), h("div", { class: "n" }, "Points from warning signals. It is not the chance that this job is fake or closed.")),
      h("div", { class: "trio-cell" }, h("div", { class: "k" }, "Label"), h("div", { class: "v" }, chip(j.label)), h("div", { class: "n" }, "A short conclusion from age and signals."))),

    h("h3", null, "Why this label"),
    h("p", { class: "muted" }, BASIS_TEXT[j.label_basis], " ",
      j.label === "may_not_be_hiring" ? "This is a hint, not proof: a listing can stay up for ordinary reasons." : "An old listing is not proof that a company has stopped hiring."),

    h("h3", null, "Evidence"),
    h("dl", { class: "kv" },
      h("dt", null, "Listed since"), h("dd", null, j.published_at ? `${dateText(j.published_at)} (from ${src.name})` : "No date from the job board"),
      h("dt", null, "First seen by us"), h("dd", null, dateText(j.first_seen)),
      h("dt", null, "Last seen"), h("dd", null, dateText(j.last_seen)),
      j.department && [h("dt", null, "Team"), h("dd", null, j.department)]),
    h("div", { class: "stack" }, a.signals.length
      ? a.signals.map((s) => h("div", { class: "signal" },
          h("div", { class: "row" }, h("span", null, signalName(s.key)), h("span", { class: "pts" }, `+${s.points}`)),
          h("div", { class: "st" }, STRENGTH_TEXT[s.strength]),
          h("div", { class: "ev" }, s.evidence)))
      : h("p", { class: "muted" }, "No warning signals. Nothing beyond its age stands out.")),
    h("p", { class: "faint small" }, `Weights ${a.weights_version}. Assessed ${dateText(a.assessed_at)}. Weights are untested hypotheses.`),

    h("section", { class: "unknowns", "aria-labelledby": `unk-${titleId}` },
      h("h3", { id: `unk-${titleId}` }, icon("info", 16), " What we don't know"),
      h("ul", null, unknowns(j).map(([t, text]) => h("li", null, h("b", null, t), h("span", { class: "muted" }, text))))),

    h("h3", null, "What we have seen"),
    h("ul", { class: "timeline" },
      events.map((e) => h("li", null, h("b", null, EVENT_TEXT[e.type]), " ", h("span", { class: "muted" }, dateText(e.date)), detail(e))),
      h("li", null, h("b", null, "First seen by this tracker"), " ", h("span", { class: "muted" }, dateText(j.first_seen)))),
    h("p", { class: "faint small" }, "History starts when we began tracking. Earlier changes are unknown."),

    h("div", { class: "drawer-foot" },
      j.url && copyButton("Copy original listing link", () => j.url, "Listing link copied", live),
      h("span", { class: "faint small" }, "Saved roles stay in this browser only.")),
    live);
  aside.addEventListener("keydown", trapTab);
  return aside;
}

function copyButton(label, getText, doneText, live) {
  const btn = h("button", { class: "btn", type: "button" }, icon("link", 15), label);
  btn.addEventListener("click", async () => {
    const text = getText();
    let ok = false;
    try { await navigator.clipboard.writeText(text); ok = true; }
    catch { ok = legacyCopy(text); }
    live.textContent = ok ? doneText : "Could not copy. Select the address bar instead.";
    btn.replaceChildren(icon("check", 15), ok ? "Copied" : "Copy failed");
    setTimeout(() => { btn.replaceChildren(icon("link", 15), label); live.textContent = ""; }, 2200);
  });
  return btn;
}
function legacyCopy(text) {
  const t = h("textarea", { "aria-hidden": "true", style: "position:fixed;opacity:0;pointer-events:none" }, text);
  document.body.append(t); t.select();
  let ok = false; try { ok = document.execCommand("copy"); } catch { ok = false; }
  t.remove(); return ok;
}

function saveButton(j) {
  const btn = h("button", { class: "btn", type: "button", "aria-pressed": "false" });
  const paint = () => { const on = saved.has(j.id); btn.setAttribute("aria-pressed", String(on)); btn.replaceChildren(icon("bookmark", 15), on ? "Saved" : "Save role"); btn.classList.toggle("on", on); };
  btn.addEventListener("click", () => {
    const on = saved.toggle(j.id); paint();
    const count = saved.all().length;
    toast(on ? `Saved. You have ${count} saved role${count === 1 ? "" : "s"}.` : "Removed from saved.",
      { action: on ? { label: "View saved", href: "#/saved" } : { label: "Undo", onClick: () => { saved.toggle(j.id); paint(); } } });
  });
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

// ---------------------------------------------------------------- keyboard

const FOCUSABLE = 'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';
/** Tab and Shift+Tab stay inside the panel. (The page behind is also inert; this keeps it right if that is ever unsupported.) */
function trapTab(e) {
  if (e.key !== "Tab" || !panelEl) return;
  const items = [...panelEl.querySelectorAll(FOCUSABLE)].filter((el) => el.offsetParent !== null);
  if (!items.length) { e.preventDefault(); return; }
  const first = items[0], last = items[items.length - 1];
  if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
  else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
  else if (!panelEl.contains(document.activeElement)) { e.preventDefault(); first.focus(); }
}

document.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && !root().hidden && document.getElementById("palette").hidden) { e.stopPropagation(); closeJob(); }
});
