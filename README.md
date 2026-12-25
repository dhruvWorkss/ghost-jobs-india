# Ghost Jobs India

**See beyond the job listing.** A live observatory for the Indian job market: every open role at 49 companies that hire in India, drawn on one radar by how long it has been listed.

**[Open the live site →](https://dhruvworkss.github.io/ghost-jobs-india/)** &nbsp;·&nbsp; updated every day at 08:00 IST, free to host, no server

![Overview: freshness and data-quality status, the headline numbers and the radar](docs/screenshots/overview.png)

## The question

Job seekers spend hours on postings that may never lead to a hire. Which companies leave India roles open for months? Which keep reposting the same one?

Nobody outside a company can know whether a role is real, so this project does not pretend to. It measures what is observable from public career pages (how long a role has been listed, whether it was reposted, whether it vanished and came back), shows the evidence, and says plainly what the data cannot establish. **It never calls a job fake.**

## What it found

A snapshot from 25 December 2026. The live site updates daily.

| | |
|---|---|
| **1,056** open roles in India | across **48** companies with a public board |
| **58 days** median time listed | counted from the date each company's job board gives |
| **35.7%** listed for 90+ days | 377 roles. **154** have been listed 180+ days, and **11** over two years |
| **0** roles labelled "may not be hiring" | by design. That label needs 90+ days **and** a strong warning signal, or two independent weak ones. None qualifies yet, and the site says so instead of padding the number |

Read these with care. The listing date comes from the company's own job board, so it is *not* the date we first saw the role, and an old listing is not proof that a company stopped hiring. Tracking began on 22 December 2026, so repost and reappearance signals need a few weeks of history before they mean much.

## A tour

| | |
|---|---|
| ![The radar with one company selected](docs/screenshots/radar.png) | **The radar.** One shape per open role. Each slice is a company, and its width is proportional to its open roles. Distance from the centre is how long the role has been listed. Colour and shape both carry the label (circle new, square recent, triangle old, diamond may not be hiring), so it works without colour. Pick a company, a label, a bar or a figure anywhere on the page and the whole page focuses on the same roles. The sqrt distance scale and the one place slices are widened to stay clickable are both disclosed on the page. |
| ![The investigation panel for one role](docs/screenshots/investigation.png) | **The investigation panel.** Open any role to see its age, risk score and label as three separate ideas, the evidence behind each signal, a timeline, and a permanent **"What we don't know"** block. The link to the panel is shareable, and the original listing opens in a new tab. |
| ![The data quality panel](docs/screenshots/data-quality.png) | **Data quality, with no single green light.** How many companies were checked in the latest scan, which failed, when the last *complete* scan was, and how many roles have enough history. A company we could not reach is never treated as having closed its jobs. |
| ![The overview on a phone](docs/screenshots/mobile.png) | **Phone-first where it counts.** Bottom navigation, a bottom-sheet panel, 44 px touch targets, no sideways scrolling down to 320 px. |

The other pages: **Companies** (list and detail, an age map per company), **Roles** (every filter is in the URL), **Compare** (up to three companies side by side), **Saved** (kept in your browser only, with undo) and **How it works**. Press **Ctrl+K** for the command palette.

## How it works

There is no backend server. A scheduled job does the work, and the website is a set of static files.

```
GitHub Actions, daily 02:30 UTC
  │
  ├─ collect    public Greenhouse, Lever and Ashby job-board APIs, 49 companies, India roles only
  │               └─ append-only history on a separate `data` branch
  ├─ score      plain, documented rules → listing age, risk score, label, evidence
  ├─ export     five versioned JSON files, each validated against a JSON Schema
  │               └─ refuses to publish if the latest scan failed or is older than 36 hours
  └─ build + deploy   web/ + the data files → GitHub Pages
                                                   │
                         your browser ◄────────────┘  draws everything itself
```

**Why static?** The data changes once a day, so a live server would add cost and failure modes and no benefit. The "backend" is a nightly script, the "database" is a git branch, and hosting is free. If a scan fails, the deploy stops and the live site keeps its last good version with its own timestamp.

### Scoring

Weights live in one file (`ghostjobs/scoring/config.py`, version `rules-v1`) and are **hypotheses to be tuned, not validated predictors**. The risk score is *not* the probability that a job is fake.

| Signal | Points | Strength |
|---|---|---|
| Listed 30 / 60 / 90 / 180+ days | 10 / 20 / 30 / 40 | context |
| Evergreen wording in the title ("talent community", "future opportunities") | +30 | strong |
| Reposted: an identical earlier posting closed (2 or more times) | +20 | strong |
| Reposted (one earlier posting) | +20 | weak |
| Vanished and came back | +10 | weak |
| Same title and place listed several times at once | +10 | weak |

Three things are kept apart: **listing age**, **risk score**, and the **label** a visitor reads.

| Label | Rule |
|---|---|
| New | listed under 30 days |
| Recent | 30 to 89 days |
| Old | 90 days or more |
| May not be hiring | 90+ days **and** one strong signal, or at least two weak ones from *different families* |

A young listing is never "may not be hiring", whatever its score. One weak signal alone leaves an old listing as plain "Old". Weak signals count as independent only if they are different kinds of behaviour, so two variations of reposting count once.

## Engineering notes

- **Failure-safe collection.** A company whose download fails is skipped, so a network error can never look like "all its jobs closed". This is unit-tested.
- **Honest history.** An append-only event log and scan log. The first scan is the *baseline* and is never reported as news. A role that stops appearing is "stopped appearing", never "filled", because we cannot know why.
- **A versioned data contract.** Five files (`summary`, `companies`, `jobs`, `events`, `trends`), each with `schema_version` and `generated_at`, validated against JSON Schema 2020-12 before anything is written. The frontend only reads those files.
- **One filter engine.** The radar, charts, figures, Roles page and URL share a single "lens". A link reproduces exactly what you were looking at, and invalid or stale links are repaired instead of showing zero results.
- **No framework, no build step.** Vanilla HTML, CSS and ES modules. The only library is ECharts (vendored, loaded on demand), and the radar is hand-built SVG. Fonts are self-hosted, and the site makes no third-party requests.
- **Safe by construction.** Every dynamic value is inserted as text, never as HTML. Listing links are `https` only and open with `noopener noreferrer`.
- **A real design system.** Colour, type, spacing and motion tokens in `web/css/tokens.css`. A test enforces WCAG AA contrast and bans raw colours in components. `web/styleguide.html` shows the system (dev-only, not deployed).
- **Accessibility.** [axe-core](https://github.com/dequelabs/axe-core) scans every page and the radar table, palette, panel and phone layouts. The suite also checks keyboard-only use (the radar, the palette, the panel's focus trap and focus return), one `h1` per page, and reduced motion. axe-core is a development-only dependency and is never shipped. The site has **not yet been tried with a real screen reader** (NVDA, VoiceOver or TalkBack).
- **Performance.** About 0.3 s to first paint on a laptop. The charting library (about 330 KB compressed, the largest file) is fetched when idle instead of blocking the page. The known weakness: the radar draws all ~1,000 roles as SVG shapes, which is smooth on a laptop but pauses briefly when a company is selected on a slow phone.
- **241 automated tests**: scoring, labels, events, scan handling, the export contract, the site build, a design-token check, and a Playwright browser suite that includes the accessibility scans. A test also fails if any page prints the text `null`, `undefined`, `NaN` or `[object` in any state.

## What this does not tell you

- **It is a risk score, not proof.** A role that disappears may have been filled.
- **Age is the job board's date.** The real first posting may be earlier, and companies can re-date or re-create listings.
- **Coverage is limited.** Only companies on Greenhouse, Lever or Ashby with a public board are included. Many large Indian employers use their own systems. LinkedIn and Naukri are deliberately not scraped.
- **Early-career is guessed from the title** (intern, associate, engineer I, and so on).
- **It is a sample, not the whole market.**

## Run it yourself

```bash
python -m venv .venv && .venv/Scripts/pip install -r requirements-dev.txt
.venv/Scripts/python -m pytest -q                                          # unit tests (browser tests are skipped without Playwright)

.venv/Scripts/python -m ghostjobs.collect --data data --limit 5            # fetch a few companies
.venv/Scripts/python -m ghostjobs.export --data data --out site/data       # build the five data files
.venv/Scripts/python scripts/serve_web.py                                  # preview at http://127.0.0.1:8123/
.venv/Scripts/python scripts/build_site.py --data site/data --out _site    # exactly what gets published
```

The collector uses only the Python standard library. For the browser and accessibility tests:

```bash
pip install playwright && playwright install chromium
npm install                                   # axe-core, for the tests only
python -m pytest tests/e2e -q
```

<details>
<summary>Project layout</summary>

```
ghostjobs/       collector, scoring rules, labels, event log, export and JSON Schemas
web/             the frontend: css/ (tokens, base, layout, components), js/ (router, store, lens, radar, views), fonts, vendor
scripts/         serve_web.py (local preview), build_site.py (assemble what is published), discover.py
tests/           backend tests, design-token test, and e2e/ (Playwright)
companies.json   the 49 tracked job boards
.github/         the daily workflow: test, collect, export, build, deploy
```
</details>

## Roadmap

1. After about 8 weeks of data, test whether the labels predict which postings are still open after 90 days or get reposted, using that as a proxy, and compare against the rules above.
2. Test how stable the company ranking is when the rule weights change.
3. Cover more companies, and try the site with real screen readers.
