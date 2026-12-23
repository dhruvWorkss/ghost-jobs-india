"""Turn scored jobs into the small JSON file the dashboard reads.

    python -m ghostjobs.summary --data data --out site/summary.json
"""
import argparse
import json
import statistics
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from . import state as st
from .model import is_early_career
from .scoring import score_all

MIN_OPEN_FOR_LEAGUE = 5   # tiny boards are too noisy to rank

# Board tokens are lowercase with no spaces. Only the ones that read badly when title-cased need an entry.
NAMES = {
    "razorpaysoftwareprivatelimited": "Razorpay", "purestorage": "Pure Storage", "newrelic": "New Relic",
    "mongodb": "MongoDB", "elevenlabs": "ElevenLabs", "openai": "OpenAI", "gitlab": "GitLab", "inmobi": "InMobi",
    "sumologic": "Sumo Logic", "cred": "CRED", "nice": "NICE", "commvault": "Commvault", "netskope": "Netskope",
    "paytm": "Paytm", "five9": "Five9", "zscaler": "Zscaler",
}


def display_name(token: str) -> str:
    return NAMES.get(token, token.replace("-", " ").replace("_", " ").title())


def _pct(part, whole):
    return round(100 * part / whole, 1) if whole else 0.0


def build(state: dict, history: list, today: str) -> dict:
    jobs = score_all(state, today)
    by_company = defaultdict(list)
    for j in jobs:
        by_company[(j["source"], j["company"])].append(j)

    league = []
    for (source, company), js in by_company.items():
        if len(js) < MIN_OPEN_FOR_LEAGUE:
            continue
        ages = [j["age_days"] for j in js]
        league.append({
            "company": company, "name": display_name(company), "source": source, "open": len(js),
            "median_age": int(statistics.median(ages)),
            "over_90_pct": _pct(sum(a >= 90 for a in ages), len(js)),
            "high_risk": sum(j["risk"] == "high" for j in js),
            "avg_score": round(statistics.mean(j["score"] for j in js), 1),
        })
    league.sort(key=lambda c: (-c["avg_score"], -c["open"]))

    ages = [j["age_days"] for j in jobs]
    early = [j for j in jobs if is_early_career(j["title"])]
    top = sorted(jobs, key=lambda j: (-j["score"], -j["age_days"]))[:150]
    closed = [r for r in state.values() if r["gone_on"] is not None]
    # Recent, low-score jobs: the swipe game on the dashboard needs "looks alive" examples next to the ghosts.
    fresh = sorted((j for j in jobs if j["score"] < 15 and j["age_days"] < 30), key=lambda j: (j["age_days"], j["title"]))[:40]
    return {
        "generated": today,
        "totals": {
            "open_jobs": len(jobs), "companies": len(by_company),
            "median_age_days": int(statistics.median(ages)) if ages else 0,
            "over_60_pct": _pct(sum(a >= 60 for a in ages), len(ages)),
            "over_90_pct": _pct(sum(a >= 90 for a in ages), len(ages)),
            "high_risk": sum(j["risk"] == "high" for j in jobs),
            "early_career_open": len(early),
            "early_career_over_90_pct": _pct(sum(j["age_days"] >= 90 for j in early), len(early)),
            "closed_tracked": len(closed),
        },
        "league": league,
        "top_jobs": [{**{k: j[k] for k in ("company", "title", "locations", "score", "age_days", "reasons", "url")},
                      "name": display_name(j["company"]), "early": is_early_career(j["title"])} for j in top],
        "fresh_jobs": [{**{k: j[k] for k in ("company", "title", "locations", "score", "age_days", "reasons", "url")},
                        "name": display_name(j["company"]), "early": is_early_career(j["title"])} for j in fresh],
        # One entry per open job, [age in days, score, 1 if early-career]. The dashboard draws one dot for each.
        "dots": [[j["age_days"], j["score"], int(is_early_career(j["title"]))] for j in jobs],
        "history": history[-120:],
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--data", default="data")
    p.add_argument("--out", default="site/summary.json")
    a = p.parse_args()
    data = Path(a.data)
    hist_path = data / "history.jsonl"
    history = [json.loads(l) for l in hist_path.read_text().splitlines()] if hist_path.exists() else []
    out = build(st.load(data / "jobs.jsonl"), history, datetime.now(timezone.utc).date().isoformat())
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(out, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(out["totals"]))
