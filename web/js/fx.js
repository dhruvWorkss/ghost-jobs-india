// Small motion helpers. All of them fall back to the final state when the visitor prefers reduced motion.
export const reduced = () => matchMedia("(prefers-reduced-motion: reduce)").matches;

let io;
function observer() {
  if (io || !("IntersectionObserver" in window)) return io;
  io = new IntersectionObserver((entries) => {
    for (const e of entries) {
      if (!e.isIntersecting) continue;
      io.unobserve(e.target);
      e.target.classList.add("in");
      e.target._whenVisible?.();
    }
  }, { rootMargin: "0px 0px -8% 0px", threshold: 0.08 });
  return io;
}

/** Run `fn` the first time `el` scrolls into view (immediately if observers are unavailable or motion is reduced). */
export function whenVisible(el, fn) {
  const o = observer();
  if (!o || reduced()) { el.classList.add("in"); fn?.(); return; }
  el._whenVisible = fn;
  o.observe(el);
}

/** Fade-and-rise every `.sr` element under `root` as it enters the screen. */
export function reveal(root) {
  root.querySelectorAll(".sr").forEach((el, i) => { el.style.setProperty("--i", Math.min(i % 6, 5)); whenVisible(el); });
}

/** Stagger the first rows of a list so they arrive one after another. */
export function stagger(container, max = 12) {
  if (reduced()) return;
  [...container.children].slice(0, max).forEach((el, i) => { el.classList.add("stagger"); el.style.setProperty("--i", i); });
}

/** Count a number up from zero. The final text is already in place, so nothing is lost if this never runs. */
export function countUp(el, to, { decimals = 0, suffix = "", dur = 900 } = {}) {
  const fmt = (v) => new Intl.NumberFormat("en-IN", { minimumFractionDigits: decimals, maximumFractionDigits: decimals }).format(v) + suffix;
  el.textContent = fmt(to);
  if (reduced() || !Number.isFinite(to)) return;
  whenVisible(el, () => {
    const t0 = performance.now();
    const step = (t) => {
      const p = Math.min(1, (t - t0) / dur);
      el.textContent = fmt(to * (1 - Math.pow(1 - p, 3)));
      if (p < 1) requestAnimationFrame(step); else el.textContent = fmt(to);
    };
    requestAnimationFrame(step);
  });
}
