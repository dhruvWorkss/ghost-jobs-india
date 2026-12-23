export const LABEL_TEXT = { new: "New", recent: "Recent", old: "Old", may_not_be_hiring: "May not be hiring" };
export const RISK_TEXT = { low: "Low", medium: "Medium", high: "High" };
export const BASIS_TEXT = {
  age_only: "Based on listing age only.",
  strong_signal: "Listed 90+ days and shows a strong warning signal.",
  independent_weak_signals: "Listed 90+ days and shows two independent weaker signals.",
};
export const STRENGTH_TEXT = { context: "Context", strong: "Strong signal", weak: "Weak signal" };
export const EVENT_TEXT = {
  first_seen: "First seen on the company page",
  title_changed: "Title changed",
  locations_changed: "Locations changed",
  reposted: "Reposted after an identical listing closed",
  unavailable_at_source: "Stopped appearing on the company page",
  reappeared: "Appeared again",
};

const nf = new Intl.NumberFormat("en-IN");
export const n = (v) => (v == null ? "n/a" : nf.format(v));
export const pct = (v) => (v == null ? "n/a" : `${v}%`);

export function age(days) {
  if (days == null) return "n/a";
  if (days < 1) return "today";
  if (days < 60) return `${days} day${days === 1 ? "" : "s"}`;
  if (days < 730) return `${Math.round(days / 30.4)} months`;
  return `${(days / 365).toFixed(1)} years`;
}

export function dateText(iso) {
  if (!iso) return "n/a";
  const d = new Date(iso.length === 10 ? iso + "T00:00:00Z" : iso);
  return d.toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
}

export function agoText(iso, now = Date.now()) {
  if (!iso) return "never";
  const mins = Math.max(0, Math.round((now - new Date(iso).getTime()) / 60000));
  if (mins < 60) return `${mins} min ago`;
  const hrs = Math.round(mins / 60);
  if (hrs < 48) return `${hrs} hour${hrs === 1 ? "" : "s"} ago`;
  return `${Math.round(hrs / 24)} days ago`;
}

export const place = (locs) => (locs && locs.length ? locs.slice(0, 2).join(", ") + (locs.length > 2 ? ` +${locs.length - 2}` : "") : "Location not listed");
