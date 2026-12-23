// Hash routing: #/path?x=1&y=2. Filters live in the URL so every view can be shared or bookmarked.
const listeners = new Set();

export function parse() {
  const raw = location.hash.replace(/^#/, "") || "/";
  const [path, qs = ""] = raw.split("?");
  const params = Object.fromEntries(new URLSearchParams(qs));
  return { path: path || "/", parts: path.split("/").filter(Boolean).map(decodeURIComponent), params };
}

export function href(path, params = {}) {
  const clean = Object.entries(params).filter(([, v]) => v !== "" && v != null && v !== false);
  const qs = new URLSearchParams(clean.map(([k, v]) => [k, v === true ? "1" : v])).toString();
  return `#${path}${qs ? "?" + qs : ""}`;
}

export function go(path, params, { replace = false } = {}) {
  const url = href(path, params);
  if (replace) history.replaceState(null, "", url);
  else location.hash = url;
  if (replace) emit();
}

/** Update only the query string of the current route without adding history entries. */
export function setParams(patch, { replace = true } = {}) {
  const { path, params } = parse();
  const next = { ...params, ...patch };
  go(path, next, { replace });
}

export const onChange = (fn) => { listeners.add(fn); return () => listeners.delete(fn); };
const emit = () => listeners.forEach((fn) => fn(parse()));
window.addEventListener("hashchange", emit);
