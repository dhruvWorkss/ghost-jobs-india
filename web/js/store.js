// Loads the five versioned data files and answers questions about them. No numbers are invented here:
// anything shown is read from the files, or counted from the rows in them.
const FILES = ["summary", "companies", "jobs", "trends", "events"];
export const SUPPORTED_SCHEMA = 1;

export const data = { summary: null, companies: [], jobs: [], trends: null, events: null, byCompany: new Map(), jobById: new Map(), companyById: new Map() };

export async function load(base = "data/") {
  const parts = await Promise.all(FILES.map(async (f) => {
    const r = await fetch(`${base}${f}.json`, { cache: "no-cache" });
    if (!r.ok) throw new Error(`Could not load ${f}.json (HTTP ${r.status})`);
    const j = await r.json();
    if (j.schema_version !== SUPPORTED_SCHEMA) throw new Error(`${f}.json uses schema version ${j.schema_version}; this page understands ${SUPPORTED_SCHEMA}.`);
    return j;
  }));
  const [summary, companies, jobs, trends, events] = parts;
  data.summary = summary;
  data.companies = companies.companies;
  data.jobs = jobs.jobs;
  data.trends = trends;
  data.events = events;
  data.byCompany = new Map();
  data.jobById = new Map();
  data.companyById = new Map(data.companies.map((c) => [c.id, c]));
  for (const j of data.jobs) {
    data.jobById.set(j.id, j);
    if (!data.byCompany.has(j.company_id)) data.byCompany.set(j.company_id, []);
    data.byCompany.get(j.company_id).push(j);
  }
  return data;
}

export const jobsFor = (companyId) => data.byCompany.get(companyId) || [];
export const eventsFor = (jobId) => (data.events?.events || []).filter((e) => e.job_id === jobId);
export const unavailableFor = (companyId) => (data.events?.unavailable || []).filter((u) => u.company_id === companyId);

export const BUCKETS = [
  { key: "0-29", label: "Under 30 days", test: (a) => a < 30 },
  { key: "30-59", label: "30 to 59 days", test: (a) => a >= 30 && a < 60 },
  { key: "60-89", label: "60 to 89 days", test: (a) => a >= 60 && a < 90 },
  { key: "90-179", label: "90 to 179 days", test: (a) => a >= 90 && a < 180 },
  { key: "180+", label: "180 days or more", test: (a) => a >= 180 },
];

/** The five chart buckets plus "90 days or more" (the two oldest buckets together), which a figure can set. */
export const AGE_FILTERS = [...BUCKETS, { key: "90+", label: "90 days or more", test: (a) => a >= 90 }];

/** Does one job pass the lens? `omit` lists keys to ignore, so a chart can show what the other keys would leave. */
export function matchesLens(j, f = {}, omit = []) {
  const on = (k) => f[k] && !omit.includes(k);
  if (on("company") && j.company_id !== f.company) return false;
  if (on("label") && j.label !== f.label) return false;
  if (on("risk") && j.assessment.risk_level !== f.risk) return false;
  if (on("early") && !j.early_career) return false;
  if (on("signals") && !j.assessment.signal_keys.length) return false;
  if (on("age")) { const b = AGE_FILTERS.find((x) => x.key === f.age); if (b && !b.test(j.age_days)) return false; }
  if (on("q")) { const q = f.q.trim().toLowerCase(); if (q && !`${j.title} ${j.company} ${j.locations.join(" ")} ${j.department}`.toLowerCase().includes(q)) return false; }
  return true;
}

/** Filter + sort jobs. `f` comes straight from the URL, so every field is optional. */
export function queryJobs(f = {}) {
  let rows = data.jobs.filter((j) => matchesLens(j, f));
  const by = {
    oldest: (a, b) => b.age_days - a.age_days,
    newest: (a, b) => a.age_days - b.age_days,
    risk: (a, b) => b.assessment.score - a.assessment.score || b.age_days - a.age_days,
    company: (a, b) => a.company.localeCompare(b.company) || a.title.localeCompare(b.title),
  }[f.sort || "oldest"];
  return rows.sort(by);
}
