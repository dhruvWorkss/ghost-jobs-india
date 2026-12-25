// Data quality: how much of what is shown is real, recent observation, and what went wrong when something did.
// A single green "Data fresh" light hides failures, so this shows the counts and names the companies.
import { h, icon } from "./dom.js";
import { agoText, dateText, n } from "./format.js";
import { data } from "./store.js";
import { href } from "./router.js";

/** One normalised view of the quality numbers. Falls back to the latest scan when an older file has no data_quality. */
export function quality(summary = data.summary) {
  const dq = summary.data_quality, ls = summary.last_scan;
  const failedIds = dq ? dq.companies.failed_ids : (ls?.failed_companies || []);
  const tracked = dq ? dq.companies.tracked : (ls?.companies_total ?? 0);
  const ok = dq ? dq.companies.checked_in_latest_scan : (ls?.companies_ok ?? 0);
  return {
    detailed: !!dq,
    tracked, ok, failed: failedIds.length, failedIds,
    neverVerified: dq?.companies.never_verified ?? null,
    lastComplete: dq ? dq.last_complete_scan : summary.last_successful_scan,
    lastUsable: dq ? dq.last_usable_scan : summary.last_successful_scan,
    latestStatus: dq ? dq.latest_scan_status : (ls?.status ?? null),
    scansLogged: dq?.scans_logged ?? null,
    obs: dq?.observation ?? null,
    freshness: summary.freshness.status,
  };
}
export const isClean = (q) => q.failed === 0 && q.freshness === "fresh";
const nameOf = (id) => data.companyById.get(id)?.name || id;

/** The topbar badge: status in words plus the company count, and a link to the detail. Not colour alone. */
export function topbarBadge(summary) {
  const q = quality(summary);
  const words = { fresh: "Data fresh", partial: "Data partly current", stale: "Data out of date", unknown: "Data status unknown" }[q.freshness] || "Data status";
  return h("a", { class: `qbadge ${isClean(q) ? "ok" : "warn"}`, href: href("/method", { section: "quality" }), "aria-label": `${words}${q.tracked ? ` · ${q.ok}/${q.tracked} companies` : ""}. ${q.ok} of ${q.tracked} companies checked in the latest scan. Opens the data quality details.` },
    h("span", { class: "qdot", "aria-hidden": "true" }), h("span", null, words), q.tracked ? h("span", { class: "faint" }, `· ${q.ok}/${q.tracked} companies`) : null);
}

/** A compact one-line version for the Overview, under the freshness notice. */
export function qualityStrip(summary) {
  const q = quality(summary);
  const parts = [`${n(q.ok)} of ${n(q.tracked)} companies checked in the latest scan`];
  if (q.failed) parts[0] += `, ${n(q.failed)} failed`;
  if (q.lastComplete) parts.push(`last complete scan ${agoText(q.lastComplete.finished_at)}`);
  else parts.push("no complete scan yet");
  if (q.obs) parts.push(`${n(q.obs.jobs_observed_long_enough)} of ${n(q.obs.jobs_total)} roles watched ${q.obs.min_history_days}+ days`);
  return h("div", { class: `quality-strip${isClean(q) ? "" : " warn"}` }, icon(isClean(q) ? "check" : "alert", 16),
    h("span", null, parts.join(" · ")), h("a", { class: "tap", href: href("/method", { section: "quality" }) }, "Data quality details"));
}

/** The full panel for How it works. */
export function qualityPanel(summary) {
  const q = quality(summary);
  const cell = (k, v, note) => h("div", { class: "card flat stat" }, h("div", { class: "v num" }, v), h("div", { class: "k" }, k), note && h("div", { class: "n" }, note));
  const failedRows = q.failedIds.map((id) => h("tr", null, h("td", null, nameOf(id)),
    h("td", null, data.companyById.get(id)?.last_verified_at ? `${dateText(data.companyById.get(id).last_verified_at)} (${agoText(data.companyById.get(id).last_verified_at)})` : "Never"),
    h("td", null, "Shown as last seen. Nothing is marked as removed.")));
  return h("section", { class: "section", id: "data-quality", tabindex: "-1" },
    h("h2", null, "Data quality"),
    h("p", { class: "lede" }, "Before trusting a change, check that it is real and not a collection problem. A company we could not reach is never treated as having removed its jobs."),
    h("div", { class: "grid stats three" },
      cell("Companies checked in the latest scan", `${n(q.ok)} of ${n(q.tracked)}`, q.failed ? `${n(q.failed)} could not be reached` : "Every company was reached"),
      cell("Last complete scan", q.lastComplete ? agoText(q.lastComplete.finished_at) : "None yet", q.lastComplete ? dateText(q.lastComplete.finished_at) + ". Every company was fetched" : "No scan has reached every company"),
      cell("Data the numbers come from", q.lastUsable ? agoText(q.lastUsable.finished_at) : "None", q.lastUsable ? `${dateText(q.lastUsable.finished_at)}. ${q.lastUsable.status === "success" ? "A complete scan" : "A partial scan"}` : "No usable scan"),
      cell("Latest scan", q.latestStatus ? { success: "Complete", partial: "Partial", failed: "Failed" }[q.latestStatus] : "n/a", q.scansLogged != null ? `${n(q.scansLogged)} scans logged so far` : null),
      q.obs ? cell(`Roles watched ${q.obs.min_history_days}+ days`, `${n(q.obs.jobs_observed_long_enough)} of ${n(q.obs.jobs_total)}`, "Roles we have seen for long enough to notice reposts and changes") : null,
      q.obs ? cell("Days of tracking", n(q.obs.observed_days), q.obs.first_scan_at ? `Since ${dateText(q.obs.first_scan_at)}. Earlier history is unknown` : null) : null),
    q.failed ? h("div", { class: "card section" }, h("h3", null, `Companies we could not reach (${q.failed})`),
      h("div", { class: "table-wrap" }, h("table", { class: "table" }, h("thead", null, h("tr", null, ["Company", "Last reached", "What we do"].map((x) => h("th", { scope: "col" }, x)))), h("tbody", null, failedRows))))
      : h("p", { class: "faint", style: "margin-top:12px" }, "No company failed in the latest scan."),
    q.neverVerified ? h("p", { class: "muted", style: "margin-top:12px" }, `${n(q.neverVerified)} tracked compan${q.neverVerified === 1 ? "y has" : "ies have"} never been reached successfully.`) : null,
    !q.detailed ? h("p", { class: "faint", style: "margin-top:12px" }, "This data file predates the detailed quality figures, so only the latest scan is shown.") : null);
}
