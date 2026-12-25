// ECharts wrappers using the design tokens. Every chart can be clicked to filter, and is also available as text.
const css = (v) => getComputedStyle(document.documentElement).getPropertyValue(v).trim();
const live = new Set();
export const labelColor = (k) => css({ new: "--c-new", recent: "--c-recent", old: "--c-old", may_not_be_hiring: "--c-warn" }[k]);
const alpha = (hex, a) => { const n = parseInt(hex.slice(1), 16); return `rgba(${n >> 16}, ${(n >> 8) & 255}, ${n & 255}, ${a})`; };

// The chart library is the largest file on the site (about 330 KB compressed) and nothing above the fold needs it:
// the radar is drawn without it. So it is not loaded with the page. It is fetched once when idle, or when a chart
// first scrolls into view, whichever comes first. If it cannot be fetched, the chart's slot says so.
let loading = null;
export function loadCharts() {
  if (window.echarts) return Promise.resolve(true);
  loading ||= new Promise((resolve) => {
    const s = document.createElement("script");
    s.src = "vendor/echarts.min.js";
    s.onload = () => resolve(true);
    s.onerror = () => { loading = null; s.remove(); resolve(false); };
    document.head.append(s);
  });
  return loading;
}
export async function mountLater(el, buildOption, onClick) {
  await loadCharts();
  if (!el.isConnected) return undefined;                          // the visitor already moved to another page
  return mount(el, buildOption, onClick);
}

export function mount(el, buildOption, onClick) {
  if (!window.echarts) { el.replaceChildren(Object.assign(document.createElement("p"), { className: "notice stale", textContent: "This chart could not be loaded. The same numbers are in the figures and lists on this page." })); return; }
  const chart = echarts.init(el, null, { renderer: "svg" });
  chart.setOption(buildOption(), true);
  if (onClick) chart.on("click", onClick);
  live.add(chart);
  return chart;
}

const cleanups = new Set();
/** Register something to tear down when the page changes (observers, listeners). */
export const onDispose = (fn) => cleanups.add(fn);
export function disposeAll() { live.forEach((c) => c.dispose()); live.clear(); cleanups.forEach((fn) => fn()); cleanups.clear(); }
window.addEventListener("resize", () => live.forEach((c) => c.resize()));

const base = () => ({
  textStyle: { fontFamily: css("--font"), color: css("--muted") },
  animationDuration: matchMedia("(prefers-reduced-motion: reduce)").matches ? 0 : 600,
  animationDurationUpdate: matchMedia("(prefers-reduced-motion: reduce)").matches ? 0 : 450,
  animationEasingUpdate: "cubicOut",
  tooltip: { backgroundColor: css("--elevated"), borderColor: css("--line"), textStyle: { color: css("--text") }, extraCssText: "border-radius:10px" },
  grid: { left: 8, right: 16, top: 16, bottom: 8, containLabel: true },
});

// Age buckets follow the label boundaries: under 30 days is New, 30 to 89 is Recent, 90 and over is Old.
const ageColor = (i) => [css("--c-new"), css("--c-recent"), alpha(css("--c-recent"), 0.62), css("--c-old"), alpha(css("--c-old"), 0.62)][i];

export function ageBars(buckets, color, selected = null) {
  return () => ({
    ...base(),
    xAxis: { type: "category", data: buckets.map((b) => b.label.replace(" days", "").replace("days or more", "+")), axisLine: { lineStyle: { color: css("--line") } }, axisTick: { show: false }, axisLabel: { color: css("--muted"), interval: 0, fontSize: 11 } },
    yAxis: { type: "value", splitLine: { lineStyle: { color: css("--line-soft") } }, axisLabel: { color: css("--faint") } },
    tooltip: { ...base().tooltip, trigger: "axis", axisPointer: { type: "shadow" }, valueFormatter: (v) => `${v} jobs` },
    series: [{ type: "bar", barWidth: "52%", data: buckets.map((b, i) => ({ value: b.count, itemStyle: { color: color || ageColor(i), borderRadius: [6, 6, 0, 0], opacity: selected && !selected.includes(b.key) ? 0.25 : 1 } })), cursor: "pointer" }],
  });
}

export function labelDonut(counts, names, focus) {
  const colors = { new: labelColor("new"), recent: labelColor("recent"), old: labelColor("old"), may_not_be_hiring: labelColor("may_not_be_hiring") };
  return () => ({
    ...base(),
    tooltip: { ...base().tooltip, trigger: "item", formatter: "{b}: {c} jobs ({d}%)" },
    series: [{ type: "pie", radius: ["58%", "82%"], avoidLabelOverlap: true, label: { show: false }, cursor: "pointer",
      itemStyle: { borderColor: css("--surface"), borderWidth: 3 },
      data: Object.keys(names).map((k) => ({ name: names[k], key: k, value: counts[k], itemStyle: { color: colors[k], opacity: focus && focus !== k ? 0.22 : 1 } })) }],
  });
}

export function trendLines(days) {
  const real = days.map((d) => d.date);
  return () => ({
    ...base(),
    legend: { top: 0, textStyle: { color: css("--muted") }, icon: "roundRect" },
    grid: { left: 8, right: 16, top: 36, bottom: 8, containLabel: true },
    xAxis: { type: "category", data: real, axisLine: { lineStyle: { color: css("--line") } }, axisLabel: { color: css("--muted") } },
    yAxis: { type: "value", splitLine: { lineStyle: { color: css("--line-soft") } }, axisLabel: { color: css("--faint") } },
    tooltip: { ...base().tooltip, trigger: "axis" },
    series: [
      { name: "Newly listed", type: "line", smooth: false, data: days.map((d) => d.new), itemStyle: { color: css("--series-1") }, lineStyle: { width: 2.5 } },
      { name: "Stopped appearing", type: "line", smooth: false, data: days.map((d) => d.gone), itemStyle: { color: css("--series-2") }, lineStyle: { width: 2.5 } },
    ],
  });
}
