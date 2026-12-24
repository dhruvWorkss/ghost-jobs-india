import { h, icon } from "../dom.js";
import { data } from "../store.js";
import * as saved from "../saved.js";
import { empty, jobRow } from "../ui.js";
import { openJob } from "../drawer.js";
import { stagger } from "../fx.js";
import { toast } from "../toast.js";

export function render(root) {
  const page = h("div", { class: "page" });
  const paint = () => {
    const ids = saved.all();
    const rows = ids.map((id) => ({ id, job: data.jobById.get(id) }));
    const list = h("div", { class: "card flat", style: "padding:0;overflow:hidden" }, rows.map(({ id, job }) => job
      ? jobRow(job, { onOpen: (x) => openJob(x.id) })
      : h("div", { class: "list-row" }, h("div", { class: "grow" }, h("div", { class: "t" }, "No longer listed"), h("div", { class: "s" }, "This role is not on the company page any more. We cannot tell whether it was filled.")),
          h("button", { class: "btn ghost", type: "button", onclick: () => saved.remove(id) }, "Remove"))));
    page.replaceChildren(
      h("div", { class: "page-head" }, h("h1", null, "Saved roles"), h("p", { class: "muted" }, "Kept in this browser only. Nothing is sent or stored anywhere else, and clearing your browser data removes them.")),
      ...(ids.length
        ? [h("div", { class: "toolbar" }, h("span", { class: "count", style: "margin:0" }, `${ids.length} saved`), h("button", { class: "btn ghost", type: "button", onclick: () => { const before = saved.all(); saved.clearAll(); toast(`Cleared ${before.length} saved role${before.length === 1 ? "" : "s"}.`, { action: { label: "Undo", onClick: () => saved.restore(before) } }); } }, "Clear all")), list]
        : [h("div", { class: "card" }, empty("Nothing saved yet", "Open any role and choose Save role.", "bookmark"))]));
    if (ids.length) stagger(list);
  };
  paint();
  root.replaceChildren(page);
  const off = saved.onChange(() => { if (page.isConnected) paint(); else off(); });
}
