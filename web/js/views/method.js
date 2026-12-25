import { h } from "../dom.js";
import { data } from "../store.js";
import { chip } from "../ui.js";
import { qualityPanel } from "../quality.js";
import { agoText, dateText } from "../format.js";

const SIGNALS = [
  ["Talent-pool wording", "+30", "Strong", "The title says things like \"talent community\" or \"general application\", which describes a pool rather than one opening."],
  ["Reposted (2 or more times)", "+20", "Strong", "Identical earlier postings closed more than once and a newer one took their place."],
  ["Reposted (once)", "+20", "Weak", "One identical earlier posting closed and this newer one replaced it."],
  ["Vanished and came back", "+10", "Weak", "The listing left the company page and later returned."],
  ["Listed several times", "+10", "Weak", "The same title and location is open more than once at the same time."],
];

export function render(root, params = {}) {
  const s = data.summary;
  const done = () => { if (params.section === "quality") requestAnimationFrame(() => { const el = document.getElementById("data-quality"); el?.scrollIntoView({ block: "start" }); el?.focus({ preventScroll: true }); }); };
  root.replaceChildren(h("div", { class: "page" },
    h("div", { class: "page-head" }, h("h1", null, "How it works"), h("p", { class: "muted" }, "What we collect, what the labels mean, and what this site cannot tell you.")),

    h("section", { class: "card" }, h("h2", { class: "card-title" }, "Where the data comes from"),
      h("p", { class: "muted" }, "Once a day we read the public career pages that companies publish through Greenhouse, Lever and Ashby. We only see roles in India. We do not log in anywhere, and we do not use private data. If a company page cannot be reached, we keep its earlier numbers and say so, instead of treating its jobs as removed."),
      h("p", { class: "muted", style: "margin-top:10px" }, `Latest check: ${dateText(s.last_scan.finished_at)} (${agoText(s.last_scan.finished_at)}), ${s.last_scan.companies_ok} of ${s.last_scan.companies_total} companies reached.`)),

    h("section", { class: "section" }, h("h2", null, "Three separate ideas"),
      h("div", { class: "defs card" },
        h("div", { class: "def" }, h("b", null, "Listing age"), h("span", { class: "muted" }, "How long ago the company's job board says the listing went live (its published or created date: Greenhouse first_published, Lever createdAt, Ashby publishedAt). It is a fact from the page, but not necessarily the true start: companies can re-date or re-create a listing, Lever's date is when the listing was created, and the role may have been advertised elsewhere earlier. \"First seen by us\" is a different, newer date that only begins when our tracking began.")),
        h("div", { class: "def" }, h("b", null, "Risk score"), h("span", { class: "muted" }, "Points added up from the warning signals below. It shows how many things stand out, not the chance a job is fake or closed. The weights are untested hypotheses.")),
        h("div", { class: "def" }, h("b", null, "Label"), h("span", { class: "muted" }, "The short conclusion you see on a role, based on age and on which signals qualify.")))),

    h("section", { class: "section" }, h("h2", null, "What the labels mean"),
      h("div", { class: "defs card" }, s.label_definitions.map((d) => h("div", { class: "def" }, h("span", null, chip(d.key)), h("span", { class: "muted" }, d.rule))))),

    h("section", { class: "section" }, h("h2", null, "Warning signals"),
      h("p", { class: "lede" }, "A listing under 90 days old is never labelled \"May not be hiring\", whatever its score. After 90 days it needs one strong signal, or two weaker signals from different families. Two variations of the same reposting behaviour count once."),
      h("div", { class: "card", style: "overflow:auto" }, h("table", { class: "table" },
        h("thead", null, h("tr", null, ["Signal", "Points", "Strength", "What it means"].map((x) => h("th", null, x)))),
        h("tbody", null, SIGNALS.map((r) => h("tr", null, r.map((c, i) => h("td", { class: i === 1 ? "num" : "" }, c)))))))),

    h("section", { class: "section" }, h("h2", null, "What this site cannot tell you"),
      h("div", { class: "card" }, h("ul", { class: "stack", style: "list-style:disc;padding-left:20px;color:var(--muted)" },
        h("li", null, "We cannot see inside a company. An old listing may be a real, slow hire. A new one may never lead to an offer."),
        h("li", null, "A role that stops appearing is called \"stopped appearing\", never \"filled\". We do not know why it went."),
        h("li", null, "History only starts when tracking began. We do not guess what happened earlier, and the first check is treated as a starting point, not as a day of new jobs."),
        h("li", null, "Only companies using the three supported career-page systems are covered, so this is a sample, not the whole market."),
        h("li", null, "No model decides these labels. The rules are listed here so anyone can challenge them.")))),

    qualityPanel(s),

    h("p", { class: "faint", style: "margin-top:24px" }, `Schema version ${s.schema_version}. Data generated ${dateText(s.generated_at)}.`)));
  done();
}
