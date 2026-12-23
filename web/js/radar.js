// The role radar. Every open role is one dot.
//   distance from the centre  = how long the role has been listed (rings mark 30 and 90 days)
//   angle                     = the company (a sector per company; wider sector = more open roles)
//   shape + colour            = the listing label (circle teal, square blue, triangle amber, diamond rose)
// Nothing here is estimated. The rotating line is decorative and only runs while the radar is on screen.
import { h } from "./dom.js";
import { LABEL_TEXT, age, n, pct, place } from "./format.js";
import { onDispose } from "./charts.js";

const NS = "http://www.w3.org/2000/svg";
export const GEOM = { C: 300, R: 244, MAX_AGE: 730, GUTTER: 8, FLOOR: 2.4, EDGE: 12 };
const { C, R, MAX_AGE } = GEOM;
export const RINGS = [[30, "30 days"], [90, "90 days"], [180, "6 months"], [365, "1 year"], [730, "2 years+"]];
export const SHAPES = { new: "circle", recent: "square", old: "triangle", may_not_be_hiring: "diamond" };

export const radius = (days) => R * Math.sqrt(Math.min(Math.max(days, 0), MAX_AGE) / MAX_AGE);
const toXY = (deg, r) => { const a = ((deg - 90) * Math.PI) / 180; return [C + r * Math.cos(a), C + r * Math.sin(a)]; };

function hash(s) {
  let x = 2166136261;
  for (let i = 0; i < s.length; i++) { x ^= s.charCodeAt(i); x = Math.imul(x, 16777619); }
  return (x >>> 0) / 4294967296;
}

/**
 * Give each company an angular sector, in degrees clockwise from 12 o'clock.
 * Widths are exactly proportional to open roles, with ONE exception: a company too small to select would get a
 * sliver, so it is drawn at a minimum width (`floor`). The other sectors are then all scaled by the same factor
 * so their proportions to each other stay exact. The result reports which sectors were widened and the factor,
 * so the page can say so instead of quietly distorting.
 */
export function layoutSectors(items, { gutter = GEOM.GUTTER, floor = GEOM.FLOOR } = {}) {
  const total = items.reduce((a, i) => a + i.count, 0);
  if (!items.length || !total) return { sectors: [], scale: 1, flooredCount: 0, gutter, floor };
  const avail = 360 - gutter;
  floor = Math.min(floor, avail / items.length);
  const exact = items.map((i) => ({ ...i, exact: (i.count / total) * avail }));
  const floored = new Set();
  let scale = 1;
  for (let guard = 0; guard <= items.length; guard++) {
    const rest = exact.filter((e) => !floored.has(e.id));
    const restSum = rest.reduce((a, e) => a + e.exact, 0);
    scale = restSum ? (avail - floored.size * floor) / restSum : 1;
    const newly = rest.filter((e) => e.exact * scale < floor);
    if (!newly.length) break;
    newly.forEach((e) => floored.add(e.id));
  }
  let at = gutter / 2;
  const sectors = exact.map((e) => {
    const isFloored = floored.has(e.id);
    const width = isFloored ? floor : e.exact * scale;
    const s = { id: e.id, count: e.count, start: at, end: at + width, mid: at + width / 2, width, floored: isFloored, exactWidth: e.exact };
    at += width;
    return s;
  });
  return { sectors, scale, flooredCount: floored.size, gutter, floor };
}

function shapePath(label, x, y, s) {
  const f = (v) => v.toFixed(1);
  switch (SHAPES[label]) {
    case "square": return `M${f(x - s)} ${f(y - s)}h${f(2 * s)}v${f(2 * s)}h${f(-2 * s)}z`;
    case "triangle": return `M${f(x)} ${f(y - 1.2 * s)}L${f(x + 1.1 * s)} ${f(y + 0.9 * s)}L${f(x - 1.1 * s)} ${f(y + 0.9 * s)}z`;
    case "diamond": return `M${f(x)} ${f(y - 1.3 * s)}L${f(x + 1.3 * s)} ${f(y)}L${f(x)} ${f(y + 1.3 * s)}L${f(x - 1.3 * s)} ${f(y)}z`;
    default: return `M${f(x - s)} ${f(y)}a${f(s)} ${f(s)} 0 1 0 ${f(2 * s)} 0a${f(s)} ${f(s)} 0 1 0 ${f(-2 * s)} 0z`;
  }
}

const el = (tag, attrs = {}, text) => {
  const e = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
  if (text != null) e.textContent = text;
  return e;
};

/**
 * @param jobs      the roles to plot
 * @param options   companies: [{id,name,initials}] turns on company sectors (omit for a single-company age map)
 *                  onOpen(job), onCompany(companyId), sweep, compact
 * @returns {{el, layout, setFocus(label|null), setCompany(id|null), destroy()}}
 */
export function radar(jobs, { companies = null, onOpen, onCompany, sweep = true, compact = false } = {}) {
  const byId = new Map((companies || []).map((c) => [c.id, c]));
  const counts = new Map();
  jobs.forEach((j) => counts.set(j.company_id, (counts.get(j.company_id) || 0) + 1));
  const items = companies
    ? [...counts].map(([id, count]) => ({ id, count, name: byId.get(id)?.name || id })).sort((a, b) => b.count - a.count || a.name.localeCompare(b.name))
    : [];
  const layout = layoutSectors(items);
  const sectorOf = new Map(layout.sectors.map((s, i) => [s.id, { ...s, i }]));
  const size = compact ? 2.7 : 3.4;

  // ---- dot geometry: all numbers, no data strings ----
  const xs = [], ys = [];
  const dotPaths = jobs.map((j, i) => {
    const sec = sectorOf.get(j.company_id);
    let deg;
    if (sec) { const pad = Math.min(1.1, sec.width * 0.14); deg = sec.start + pad + hash(j.id) * Math.max(sec.width - 2 * pad, 0.01); }
    else deg = hash(j.id) * 360;
    const over = j.age_days > MAX_AGE;           // older than the outermost ring: drawn just beyond it, never on it
    const r = over ? R + GEOM.EDGE + hash(j.id + "r") * 12 : Math.max(5, radius(j.age_days) + (hash(j.id + "r") - 0.5) * 6);
    const [x, y] = toXY(deg, r);
    xs.push(x); ys.push(y);
    return `<path class="dot" data-i="${i}" data-l="${j.label}" data-s="${SHAPES[j.label]}" data-c="${sec ? sec.i : -1}"${over ? ' data-over="1"' : ""} d="${shapePath(j.label, x, y, size)}"/>`;
  }).join("");

  const sectorPaths = layout.sectors.map((s, i) => {
    const [x1, y1] = toXY(s.start, R), [x2, y2] = toXY(s.end, R);
    return `<path class="sector${i % 2 ? " alt" : ""}" data-c="${i}" d="M${C} ${C}L${x1.toFixed(1)} ${y1.toFixed(1)}A${R} ${R} 0 ${s.width > 180 ? 1 : 0} 1 ${x2.toFixed(1)} ${y2.toFixed(1)}Z"/>`;
  }).join("");
  const ticks = layout.sectors.map((s) => { const [a, b] = toXY(s.start, R), [c2, d] = toXY(s.start, R + 5); return `M${a.toFixed(1)} ${b.toFixed(1)}L${c2.toFixed(1)} ${d.toFixed(1)}`; }).join("");

  const overflow = jobs.filter((j) => j.age_days > MAX_AGE).length;
  const r30 = radius(30), r90 = radius(90);
  const bands = `<circle class="band band-new" cx="${C}" cy="${C}" r="${r30.toFixed(1)}"/>
    <path class="band band-recent" fill-rule="evenodd" d="M${C - r90} ${C}a${r90} ${r90} 0 1 0 ${2 * r90} 0a${r90} ${r90} 0 1 0 ${-2 * r90} 0zM${C - r30} ${C}a${r30} ${r30} 0 1 1 ${2 * r30} 0a${r30} ${r30} 0 1 1 ${-2 * r30} 0z"/>
    <path class="band band-old" fill-rule="evenodd" d="M${C - R} ${C}a${R} ${R} 0 1 0 ${2 * R} 0a${R} ${R} 0 1 0 ${-2 * R} 0zM${C - r90} ${C}a${r90} ${r90} 0 1 1 ${2 * r90} 0a${r90} ${r90} 0 1 1 ${-2 * r90} 0z"/>`;
  const rings = RINGS.map(([d]) => `<circle class="ring${d === 30 || d === 90 ? " major" : ""}" cx="${C}" cy="${C}" r="${radius(d).toFixed(1)}"/>`).join("");
  const wedgeEnd = toXY(-30, R).map((v) => v.toFixed(1));

  const svg = el("svg", { viewBox: "0 0 600 600", class: "radar-svg" });
  svg.innerHTML = `<defs><linearGradient id="rsw${compact ? "c" : ""}" x1="1" y1="0" x2="0" y2="0"><stop offset="0" class="stop-a"/><stop offset="1" class="stop-b"/></linearGradient></defs>
    ${compact ? "" : bands}
    <g class="sectors">${sectorPaths}</g>
    <g class="rings">${rings}</g>
    ${overflow ? `<circle class="ring edge" cx="${C}" cy="${C}" r="${R + GEOM.EDGE + 12 + 4}"/>` : ""}
    ${layout.sectors.length ? `<path class="ticks" d="${ticks}"/>` : ""}
    ${sweep ? `<g class="sweep"><path d="M${C} ${C}L${C} ${C - R}A${R} ${R} 0 0 0 ${wedgeEnd[0]} ${wedgeEnd[1]}Z" fill="url(#rsw${compact ? "c" : ""})"/><path d="M${C} ${C}L${C} ${C - R}" class="beam"/></g>` : ""}
    <g class="dots">${dotPaths}</g>`;

  // ---- text that comes from data is added as text nodes, never parsed as markup ----
  const rimLayer = el("g", { class: "rim", "aria-hidden": "true" });
  const sectorEls = [...svg.querySelectorAll(".sector")];
  const group = el("g", { class: "sector-hits" });
  layout.sectors.forEach((s, i) => {
    const c = byId.get(s.id);
    const sectorEl = sectorEls[i];
    sectorEl.setAttribute("role", "option");
    sectorEl.setAttribute("tabindex", i === 0 ? "0" : "-1");
    sectorEl.setAttribute("aria-selected", "false");
    sectorEl.setAttribute("aria-label", `${c?.name || s.id}, ${s.count} open role${s.count === 1 ? "" : "s"}`);
    if (s.width >= 7 && c?.initials) { const [x, y] = toXY(s.mid, R + 36); rimLayer.append(el("text", { x: x.toFixed(1), y: y.toFixed(1), class: "rim-label", "text-anchor": "middle", "dominant-baseline": "middle" }, c.initials)); }
  });
  if (layout.sectors.length) {
    const g = svg.querySelector(".sectors");
    g.setAttribute("role", "listbox");
    g.setAttribute("aria-label", "Companies on the radar. Use the left and right arrow keys to move between companies, and Enter to list a company's roles.");
    svg.append(rimLayer);
  }
  // scale labels sit in the empty gutter at 12 o'clock, drawn last so they stay readable
  const scale = el("g", { class: "scale", "aria-hidden": "true" });
  RINGS.forEach(([d, text]) => {
    const major = d === 30 || d === 90;
    if (compact && !major) return;
    const label = d === MAX_AGE && overflow ? "2 years" : text;
    scale.append(el("text", { x: C, y: (C - radius(d) - 4).toFixed(1), class: `ring-label${major ? " major" : ""}`, "text-anchor": "middle" }, label));
  });
  if (overflow && !compact) scale.append(el("text", { x: C, y: (C - R - GEOM.EDGE - 22).toFixed(1), class: "ring-label overflow", "text-anchor": "middle" }, `Older than 2 years: ${overflow} role${overflow === 1 ? "" : "s"} outside the ring`));
  svg.append(scale);
  const selLabel = el("text", { class: "sel-label", "aria-hidden": "true" });
  svg.append(selLabel);

  svg.setAttribute("role", "img");
  if (!layout.sectors.length) svg.setAttribute("aria-label", `Age map of ${jobs.length} open roles. Distance from the centre is how long each has been listed.`);
  else svg.removeAttribute("role");

  const dots = [...svg.querySelectorAll(".dot")];
  const tip = h("div", { class: "radar-tip", hidden: true, role: "status" });
  const pin = h("div", { class: "radar-pin", hidden: true });
  const wrap = h("div", { class: `radar-wrap${compact ? " compact" : ""}` }, svg, tip, pin);

  const coarse = matchMedia("(pointer: coarse)");
  let focusLabel = null, focusCompany = null, hoverDot = null, extra = null;
  const alive = (i) => (!focusLabel || jobs[i].label === focusLabel) && (focusCompany == null || sectorOf.get(jobs[i].company_id)?.i === focusCompany) && (!extra || extra(jobs[i]));

  // ---- pointer maths: screen -> viewBox units ----
  const toSvg = (e) => { const b = svg.getBoundingClientRect(); const k = 600 / b.width; return { x: (e.clientX - b.left) * k, y: (e.clientY - b.top) * k, k, box: b }; };
  function nearest(p, px) {
    let best = -1, bd = (px * p.k) ** 2;
    for (let i = 0; i < xs.length; i++) {
      if (!alive(i)) continue;
      const d = (xs[i] - p.x) ** 2 + (ys[i] - p.y) ** 2;
      if (d < bd) { bd = d; best = i; }
    }
    return best;
  }
  function crowd(p, px, except) {
    const r2 = (px * p.k) ** 2, out = [];
    for (let i = 0; i < xs.length; i++) if (i !== except && alive(i) && (xs[i] - p.x) ** 2 + (ys[i] - p.y) ** 2 < r2) out.push(i);
    return out;
  }
  function sectorAt(p) {
    if (!layout.sectors.length) return -1;
    const dx = p.x - C, dy = p.y - C;
    if (Math.hypot(dx, dy) > R + 18) return -1;
    const deg = ((Math.atan2(dy, dx) * 180) / Math.PI + 90 + 360) % 360;
    return layout.sectors.findIndex((s) => deg >= s.start && deg < s.end);
  }
  const place2 = (tipEl, p, e) => {
    tipEl.hidden = false;
    const left = Math.min(Math.max(e.clientX - p.box.left + 14, 8), wrap.clientWidth - tipEl.offsetWidth - 8);
    const below = e.clientY - p.box.top + 16;
    const top = below + tipEl.offsetHeight > wrap.clientHeight ? e.clientY - p.box.top - tipEl.offsetHeight - 12 : below;
    tipEl.style.left = `${left}px`; tipEl.style.top = `${Math.max(top, 4)}px`;
  };
  const highlight = (i) => { if (hoverDot === i) return; if (hoverDot != null) dots[hoverDot].classList.remove("hl"); hoverDot = i; if (i != null) dots[i].classList.add("hl"); };
  const jobTip = (j) => [h("b", null, j.title), h("div", { class: "muted" }, `${j.company} · ${place(j.locations)}`), h("div", { class: "faint" }, `${LABEL_TEXT[j.label]} · listed ${age(j.age_days)}`)];

  svg.addEventListener("pointermove", (e) => {
    if (e.pointerType === "touch") return;
    const p = toSvg(e);
    const i = nearest(p, 9);
    if (i >= 0) {
      const near = crowd(p, 14, i);
      tip.replaceChildren(...jobTip(jobs[i]), ...(near.length ? [h("div", { class: "crowd" }, `${near.length} more role${near.length === 1 ? "" : "s"} within a few pixels. Choose a label or a company to pull them apart.`)] : []));
      place2(tip, p, e); highlight(i); return;
    }
    highlight(null);
    const si = sectorAt(p);
    if (si >= 0) { const s = layout.sectors[si], c = byId.get(s.id); tip.replaceChildren(h("b", null, c?.name || s.id), h("div", { class: "muted" }, `${n(s.count)} open role${s.count === 1 ? "" : "s"}${c?.ranked ? ` · ${pct(c.over_90_pct)} listed 90+ days` : ""}`), h("div", { class: "faint" }, "Click to list its roles")); place2(tip, p, e); }
    else tip.hidden = true;
  });
  svg.addEventListener("pointerleave", () => { tip.hidden = true; highlight(null); });
  svg.addEventListener("click", (e) => {
    const p = toSvg(e);
    const direct = e.target.closest?.(".dot");
    const i = direct ? +direct.dataset.i : nearest(p, coarse.matches ? 24 : 9);
    if (i >= 0) {
      if (coarse.matches) showPin(i); else onOpen?.(jobs[i]);
      return;
    }
    hidePin();
    const hit = e.target.closest?.(".sector");
    const si = hit ? sectorEls.indexOf(hit) : sectorAt(p);
    if (si >= 0) onCompany?.(layout.sectors[si].id);
  });

  function showPin(i) {
    const j = jobs[i];
    pin.replaceChildren(
      h("div", { class: "grow" }, ...jobTip(j)),
      h("div", { class: "pin-actions" },
        h("button", { class: "btn primary", type: "button", onclick: () => { hidePin(); onOpen?.(j); } }, "Open role"),
        companies && h("button", { class: "btn", type: "button", onclick: () => { hidePin(); onCompany?.(j.company_id); } }, "Show company"),
        h("button", { class: "btn ghost icon", type: "button", "aria-label": "Dismiss", onclick: hidePin }, "×")));
    // fixed positioning is relative to the nearest transformed ancestor (the page's reveal animation), so the
    // sheet lives on <body> where "fixed" really means the screen
    if (pin.parentNode !== document.body) document.body.append(pin);
    pin.hidden = false;
    highlight(i);
  }
  function hidePin() { pin.hidden = true; highlight(null); }

  // ---- keyboard: arrows move between companies, Enter selects, Esc clears ----
  const options = sectorEls;
  svg.querySelector(".sectors")?.addEventListener("keydown", (e) => {
    const i = options.indexOf(document.activeElement);
    if (i < 0) return;
    const move = (to) => { e.preventDefault(); options.forEach((o, k) => o.setAttribute("tabindex", k === to ? "0" : "-1")); options[to].focus(); };
    if (e.key === "ArrowRight" || e.key === "ArrowDown") move((i + 1) % options.length);
    else if (e.key === "ArrowLeft" || e.key === "ArrowUp") move((i - 1 + options.length) % options.length);
    else if (e.key === "Home") move(0);
    else if (e.key === "End") move(options.length - 1);
    else if (e.key === "Enter" || e.key === " ") { e.preventDefault(); onCompany?.(layout.sectors[i].id); }
  });

  // ---- pause the decorative sweep whenever the radar is not on screen ----
  let io;
  const setPaused = () => wrap.classList.toggle("paused", !onScreen || document.hidden);
  let onScreen = true;
  if ("IntersectionObserver" in window) {
    io = new IntersectionObserver(([en]) => { onScreen = en.isIntersecting; setPaused(); });
    io.observe(wrap);
  }
  document.addEventListener("visibilitychange", setPaused);
  const destroy = () => { pin.remove(); io?.disconnect(); document.removeEventListener("visibilitychange", setPaused); };
  onDispose(destroy);

  return {
    el: wrap, layout, sectorOf,
    /** Dim every role the page-wide filters (age, risk, search...) exclude, on top of label and company focus. */
    setFilter(fn) { extra = fn || null; dots.forEach((d, i) => d.classList.toggle("lens-dim", !!extra && !extra(jobs[i]))); },
    setFocus(label) { focusLabel = label || null; svg.dataset.focus = focusLabel || ""; },
    setCompany(id) {
      const si = id == null ? null : sectorOf.get(id)?.i ?? null;
      focusCompany = si;
      svg.dataset.company = si == null ? "" : String(si);
      dots.forEach((d) => d.classList.toggle("co-dim", si != null && +d.dataset.c !== si));
      sectorEls.forEach((s, i) => { const on = i === si; s.classList.toggle("sel", on); s.setAttribute("aria-selected", String(on)); });
      selLabel.textContent = "";
      if (si != null) {
        const sec = layout.sectors[si], [x, y] = toXY(sec.mid, R + 56);
        selLabel.setAttribute("x", x.toFixed(1)); selLabel.setAttribute("y", y.toFixed(1));
        selLabel.setAttribute("text-anchor", sec.mid > 180 ? "end" : "start");
        selLabel.textContent = `${byId.get(sec.id)?.name || sec.id} · ${sec.count}`;
      }
      hidePin();
    },
    focusSector(id) { const i = sectorOf.get(id)?.i; if (i != null) { options.forEach((o, k) => o.setAttribute("tabindex", k === i ? "0" : "-1")); options[i].focus(); } },
    destroy,
  };
}
