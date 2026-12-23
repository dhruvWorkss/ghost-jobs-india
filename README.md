# Ghost Jobs India

Which companies leave India job postings open for months, or keep reposting the same role?

Job seekers spend hours on postings that may never lead to a hire. This project watches public company job boards every day and scores each open India posting for **ghost risk**, then ranks companies and publishes a dashboard.

**Dashboard:** https://dhruvworkss.github.io/ghost-jobs-india/ , updated daily on GitHub Pages. It is styled as a tabloid newspaper, "The Ghost Times": a breaking-news ticker built from the day's numbers, a front page where every open job is one ink dot that regroups as you scroll (age histogram, entry-level roles, then an age-versus-risk chart that isolates the likely ghosts), a Viral Desk of nine well-known meme templates with captions generated from the live data, a swipe-the-job game, classified-ad cards for the riskiest jobs, a company ranking and an obituary page for vanished postings. Plain HTML, canvas and JavaScript, no framework or server. Meme images (in `site/memes/`) belong to their owners and come from imgflip's public template list; they are used as commentary and parody, and the jokes are about the data, not any company. Checked in headless Edge screenshots (desktop and phone width), not on real devices.

## How it works

1. **Collect.** Once a day a GitHub Action downloads the public job boards of about 50 companies that hire in India (Greenhouse, Lever and Ashby public APIs, one request per company per day). It keeps only India postings.
2. **Remember.** Each job gets `first_seen`, `last_seen` and `gone_on` dates. A company whose download failed is skipped, so a network error never looks like "all jobs closed" (this is unit-tested).
3. **Score.** Plain rules, listed in `ghostjobs/scoring.py`:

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

## What this does not tell you

- **It is a risk score, not proof.** Nobody outside a company can know if a role is real. A job that disappears may have been filled.
- **Coverage is limited.** Only companies that use Greenhouse, Lever or Ashby with a public board are included. Many large Indian companies use their own systems and are not covered. LinkedIn and Naukri are deliberately not scraped.
- **Early-career is guessed from the title** (intern, associate, engineer I, and so on).
- **Repost and "came back" signals need weeks of history.** Age and evergreen titles work from day one.

## Run it yourself

```bash
python -m venv .venv && .venv/Scripts/pip install pytest      # Windows
.venv/Scripts/python -m pytest -q                              # 23 tests
.venv/Scripts/python -m ghostjobs.collect --data data --limit 5
.venv/Scripts/python -m ghostjobs.summary --data data --out site/summary.json
# then open site/index.html through any static server, for example: python -m http.server -d site
```

The collector uses only the Python standard library.

## Roadmap

1. After about 8 weeks of data, train a model to predict which postings are still open after 90 days or get reposted, using that as a proxy label, and compare it with the rules above.
2. Test how stable the company ranking is when the rule weights change.
3. Add more companies, and a page that explains each company's score.
