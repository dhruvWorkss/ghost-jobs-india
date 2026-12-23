// The role radar: every open role is one dot. Distance from the centre is listing age, colour is the label.
// The angle is only a stable spread (a hash of the id) and carries no meaning. Nothing here is estimated.
import { h } from "./dom.js";
import { LABEL_TEXT, age, place } from "./format.js";

const NS = "http://www.w3.org/2000/svg";
export const COLORS = { new: "#72b6a8", recent: "#8fa4b4", old: "#d9a17e", may_not_be_hiring: "#c77e83" };
const MAX_AGE = 730;
const RINGS = [[30, "30 days"], [90, "90 days"], [180, "6 months"], [365, "1 year"], [730, "2 years+"]];
const C = 300, R = 276, SWEEP_SECONDS = 12;
const radius = (days) => R * Math.sqrt(Math.min(Math.max(days, 0), MAX_AGE) / MAX_AGE);

function hash(s) {
  let x = 2166136261;
  for (let i = 0; i < s.length; i++) { x ^= s.charCodeAt(i); x = Math.imul(x, 16777619); }
  return (x >>> 0) / 4294967296;
}

/** @returns {{el: HTMLElement, setFocus: (label: string|null) => void}} */
export function radar(jobs, { sweep = true, compact = false, onOpen } = {}) {
  let dots = "";
  jobs.forEach((j, i) => {
    const t = hash(j.id) * Math.PI * 2;
    const r = Math.max(5, radius(j.age_days) + (hash(j.id + "r") - 0.5) * 7);
    const x = (C + r * Math.cos(t)).toFixed(1), y = (C + r * Math.sin(t)).toFixed(1);
    const hot = sweep && j.age_days >= 180;     // long-listed roles flash as the sweep passes over them
    const delay = ((t / (Math.PI * 2)) * SWEEP_SECONDS).toFixed(2);
    dots += `<circle class="dot${hot ? " hot" : ""}" data-i="${i}" data-l="${j.label}" cx="${x}" cy="${y}" r="${compact ? 2.6 : 3.2}" fill="${COLORS[j.label]}"${hot ? ` stroke="${COLORS[j.label]}" style="animation-delay:${delay}s"` : ""}/>`;
  });
  const rings = RINGS.map(([d, text]) => `<circle cx="${C}" cy="${C}" r="${radius(d).toFixed(1)}" class="ring"/>` +
    (compact ? "" : `<text x="${C}" y="${(C - radius(d) - 4).toFixed(1)}" class="ring-label" text-anchor="middle">${text}</text>`)).join("");
  const wedgeEnd = [C + R * Math.cos(-0.55), C + R * Math.sin(-0.55)].map((v) => v.toFixed(1));

  const svg = document.createElementNS(NS, "svg");
  svg.setAttribute("viewBox", "0 0 600 600");
  svg.setAttribute("class", "radar-svg");
  svg.setAttribute("role", "img");
  svg.setAttribute("aria-label", `Radar of ${jobs.length} open roles. Distance from the centre is how long each has been listed.`);
  svg.innerHTML = `
    <defs><linearGradient id="rsw${compact ? "c" : ""}" x1="1" y1="0" x2="0" y2="0"><stop offset="0" stop-color="#72b6a8" stop-opacity=".16"/><stop offset="1" stop-color="#72b6a8" stop-opacity="0"/></linearGradient></defs>
    <g>${rings}<path class="axis" d="M${C} ${C - R}V${C + R}M${C - R} ${C}H${C + R}"/></g>
    ${sweep ? `<g class="sweep" style="animation-duration:${SWEEP_SECONDS}s"><path d="M${C} ${C}L${C + R} ${C}A${R} ${R} 0 0 0 ${wedgeEnd[0]} ${wedgeEnd[1]}Z" fill="url(#rsw${compact ? "c" : ""})"/><path d="M${C} ${C}L${C + R} ${C}" class="beam"/></g>` : ""}
    <g class="dots">${dots}</g>`;

  const tip = h("div", { class: "radar-tip", hidden: true, role: "status" });
  const wrap = h("div", { class: `radar-wrap${compact ? " compact" : ""}` }, svg, tip);

  const show = (e) => {
    const dot = e.target.closest?.(".dot");
    if (!dot) { tip.hidden = true; return; }
    const j = jobs[+dot.dataset.i];
    const box = wrap.getBoundingClientRect();
    tip.replaceChildren(h("b", null, j.title), h("div", { class: "muted" }, `${j.company} · ${place(j.locations)}`), h("div", { class: "faint" }, `${LABEL_TEXT[j.label]} · listed ${age(j.age_days)}`));
    tip.hidden = false;
    const left = Math.min(Math.max(e.clientX - box.left + 14, 8), box.width - tip.offsetWidth - 8);
    const top = e.clientY - box.top + 16 + tip.offsetHeight > box.height ? e.clientY - box.top - tip.offsetHeight - 12 : e.clientY - box.top + 16;
    tip.style.left = `${left}px`;
    tip.style.top = `${Math.max(top, 4)}px`;
  };
  svg.addEventListener("pointermove", show);
  svg.addEventListener("pointerleave", () => { tip.hidden = true; });
  svg.addEventListener("click", (e) => {
    const dot = e.target.closest?.(".dot");
    if (dot && onOpen) onOpen(jobs[+dot.dataset.i]);
  });

  return { el: wrap, setFocus: (label) => { svg.dataset.focus = label || ""; } };
}
