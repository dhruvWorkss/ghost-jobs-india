// Saved roles live only in this browser (localStorage). Nothing is sent anywhere.
const KEY = "gji.saved.v1";
const listeners = new Set();

function read() {
  try { const v = JSON.parse(localStorage.getItem(KEY) || "[]"); return Array.isArray(v) ? v.filter((x) => typeof x === "string") : []; }
  catch { return []; }
}
function write(ids) {
  try { localStorage.setItem(KEY, JSON.stringify(ids)); } catch { /* private mode: keep going without saving */ }
  listeners.forEach((fn) => fn(ids));
}

export const all = () => read();
export const has = (id) => read().includes(id);
export function toggle(id) {
  const ids = read();
  const next = ids.includes(id) ? ids.filter((x) => x !== id) : [id, ...ids];
  write(next);
  return next.includes(id);
}
/** Put a previous list back (used by "Undo"). Ids that are no longer valid are simply shown as "no longer listed". */
export const restore = (ids) => write(ids.filter((x) => typeof x === "string"));
export const remove = (id) => write(read().filter((x) => x !== id));
export const clearAll = () => write([]);
export const onChange = (fn) => { listeners.add(fn); return () => listeners.delete(fn); };
