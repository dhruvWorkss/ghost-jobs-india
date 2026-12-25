# Ghost Jobs India

Which companies leave India job postings open for months, or keep reposting the same role?

Job seekers spend hours on postings that may never lead to a hire. This project watches public company job boards every day and scores each open India posting for **ghost risk**, then ranks companies and publishes a dashboard.

**Dashboard:** https://dhruvworkss.github.io/ghost-jobs-india/ , updated daily on GitHub Pages. It is styled as a tabloid newspaper, "The Ghost Times": a breaking-news ticker built from the day's numbers, a front page where every open job is one ink dot that regroups as you scroll (age histogram, entry-level roles, then an age-versus-risk chart that isolates the likely ghosts), a Viral Desk of nine well-known meme templates with captions generated from the live data, a swipe-the-job game, classified-ad cards for the riskiest jobs, a company ranking and an obituary page for vanished postings. Plain HTML, canvas and JavaScript, no framework or server. Meme images (in `site/memes/`) belong to their owners and come from imgflip's public template list; they are used as commentary and parody, and the jokes are about the data, not any company. Checked in headless Edge screenshots (desktop and phone width), not on real devices.

## How it works

1. **Collect.** Once a day a GitHub Action downloads the public job boards of about 50 companies that hire in India (Greenhouse, Lever and Ashby public APIs, one request per company per day). It keeps only India postings.
2. **Remember.** Each job gets `first_seen`, `last_seen` and `gone_on` dates. A company whose download failed is skipped, so a network error never looks like "all jobs closed" (this is unit-tested).
3. **Score.** Plain rules, listed in `ghostjobs/scoring/`:

| Signal | Points |
|---|---|
| Age since the company published it: 30 / 60 / 90 / 180+ days | 10 / 20 / 30 / 40 |
| Evergreen title ("talent community", "future opportunities") | +30 |
| Reposted after an identical posting closed | +20 |
| Same role listed several times at once | +10 |
| Vanished and came back | +10 |

   Bands: high = 50 or more, medium = 25 to 49, low = under 25.
4. **Publish.** `ghostjobs/summary.py` builds one small JSON file and `site/index.html` shows a company league table, the riskiest open roles (with an early-career filter) and a trend line.

Daily data lives on a separate `data` branch, so this branch stays clean.

## Data contract (versioned exports)

Besides the dashboard's `summary.json`, every run now writes five versioned files to `site/data/` for the next frontend. Each carries `schema_version` and `generated_at`, and is checked against a JSON Schema in `ghostjobs/export/schemas/` before anything is written.

| File | Contents |
|---|---|
| `summary.json` | headline numbers, label and risk counts, age buckets, scan status and data freshness |
| `companies.json` | one entry per company, with label counts and when it was last fetched successfully |
| `jobs.json` | one entry per open job: age, label, risk assessment (score, level, reasons, timestamp), source status |
| `events.json` | recent lifecycle events (first seen, title or location changed, reposted, unavailable at source, reappeared) and listings that recently became unavailable |
| `trends.json` | a daily series built only from real scan history; marked `insufficient_history` until 7 days exist |

**Three things are kept apart:** listing age, risk score, and the label a visitor reads (`ghostjobs/labels.py`).

| Label | Rule |
|---|---|
| New | listed under 30 days ago |
| Recent | 30 to 89 days |
| Old | 90 days or more |
| May not be hiring | 90 days or more **and** either one *strong* warning signal or at least two *independent* weak ones (see below) |

A young listing is never "may not be hiring", whatever its score, and one weak signal on its own (such as the same role listed twice) leaves an old listing labelled just "Old". An old listing does not prove a company has stopped hiring.

| Signal | Points | Strength | Family |
|---|---|---|---|
| Evergreen / talent-pool wording in the title | +30 | strong | wording |
| Reposted: an identical earlier posting closed (2 or more times) | +20 | strong | repost behaviour |
| Reposted (one earlier posting) | +20 | weak | repost behaviour |
| Vanished and came back | +10 | weak | repost behaviour |
| Same title and place listed several times at once | +10 | weak | parallel listings |

Weak signals count as independent only if they are in different families, so two variations of the same reposting behaviour count once. Every assessment in `jobs.json` lists each signal with its points, strength, family and plain-language evidence, plus the `weights_version` it was scored with. Weights live in `ghostjobs/scoring/config.py` and are hypotheses to be tuned against history and manual review, not validated predictors. The score is not the probability that a job is fake or inactive.

**Job events.** `job_events.jsonl` is an append-only log with one line per change, written by the collector. Events from the very first scan are flagged `baseline` (they describe the starting inventory) and are never exported as news. Nothing is back-filled: jobs seen before the log existed simply start their timeline at `first_seen`. A job that stops appearing is `unavailable_at_source`, never "filled", because we cannot know why it went.

**Scan log.** Each run appends one record to `scans.jsonl`: `success` (every company fetched), `partial` (some failed) or `failed` (none fetched; no job state changes). The export refuses to publish (`--require-fresh`, exit code 1, nothing written) if the latest scan failed or is older than 36 hours, so the deploy stops and the live site keeps its previous version with its own date. The first scan ever recorded is reported as `baseline_jobs`, not as newly published jobs.

```bash
pip install -r requirements-dev.txt
python -m ghostjobs.export --data data --out site/data --require-fresh
```

## The new frontend (preview)

`web/` is a dependency-free frontend (HTML, CSS and ES modules, with ECharts vendored in `web/vendor/`). It reads only the versioned files in `site/data/` and is **not deployed yet**: the live site is still `site/index.html`. To preview it:

```bash
python -m ghostjobs.export --data data --out site/data     # build the data files first
python scripts/serve_web.py                                # then open http://127.0.0.1:8123/
pip install playwright && playwright install chromium
python -m pytest tests/e2e -q                              # browser tests (skipped if Playwright is missing)
```

Pages: Overview (a live radar with one dot per real role, linked to the charts through a single label focus), Companies (list and detail side by side, full-screen detail on a phone, an age map per company), Roles (filters kept in the URL), Compare (up to three companies, shareable by URL), Saved (kept in this browser only), and How it works. Press Ctrl+K for the command palette. Every dynamic value is inserted as text, never as HTML. Charts need ECharts (Apache 2.0, see the header of `web/vendor/echarts.min.js`).

### Accessibility, mobile and performance

The accessibility tests run [axe-core](https://github.com/dequelabs/axe-core) on every page and on the radar table view, the command palette, the investigation panel and the phone layouts. axe-core is a **development-only** dependency: it is listed under `devDependencies` in `package.json`, installs into the git-ignored `node_modules/`, is injected into the page only by the tests, and is never part of `web/` or the deployed site.

```bash
npm install                                                # installs axe-core for the tests only
python -m pytest tests/e2e -q -k axe                       # the accessibility scans (skipped if axe-core is not installed)
```

axe finds only part of what can go wrong. The suite also checks keyboard-only use (the radar, the command palette, the panel's focus trap and focus return), one `h1` and named landmarks per page, no sideways scrolling at 320 px, 44 px touch targets on phones, and reduced motion. The names, roles and live announcements a screen reader would use are tested, but the site has **not** yet been tried with a real screen reader (NVDA, VoiceOver or TalkBack). That check is still to do.

Performance: the charting library (about 330 KB compressed, the largest file) is not loaded with the page. The radar does not need it, so it loads when idle or when a chart first scrolls into view. The radar draws every role as an SVG shape, which is smooth on a laptop but costs a visible pause when a company is selected on a slow phone.

## What this does not tell you

- **It is a risk score, not proof.** Nobody outside a company can know if a role is real. A job that disappears may have been filled.
- **Coverage is limited.** Only companies that use Greenhouse, Lever or Ashby with a public board are included. Many large Indian companies use their own systems and are not covered. LinkedIn and Naukri are deliberately not scraped.
- **Early-career is guessed from the title** (intern, associate, engineer I, and so on).
- **Repost and "came back" signals need weeks of history.** Age and evergreen titles work from day one.

## Run it yourself

```bash
python -m venv .venv && .venv/Scripts/pip install pytest      # Windows
.venv/Scripts/python -m pytest -q                              # unit tests
.venv/Scripts/python -m ghostjobs.collect --data data --limit 5
.venv/Scripts/python -m ghostjobs.summary --data data --out site/summary.json
# then open site/index.html through any static server, for example: python -m http.server -d site
```

The collector uses only the Python standard library.

## Roadmap

1. After about 8 weeks of data, train a model to predict which postings are still open after 90 days or get reposted, using that as a proxy label, and compare it with the rules above.
2. Test how stable the company ranking is when the rule weights change.
3. Add more companies, and a page that explains each company's score.
