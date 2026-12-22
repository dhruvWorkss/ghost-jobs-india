"""Remember every India job we have seen, and when we saw it.

State is a dict {job key: record}. One record per job:
  first_seen / last_seen   the days WE saw it (published_at is when the company says it went live)
  gone_on                  the first day a successful fetch no longer listed it (None while open)
  reappeared               how many times it vanished and came back
A company whose fetch FAILED is left untouched, so a network error never looks like "job removed".
"""
import json
from dataclasses import asdict
from pathlib import Path

from .model import Job, is_india


def load(path: Path) -> dict:
    if not path.exists():
        return {}
    return {r["key"]: r for r in map(json.loads, path.read_text(encoding="utf-8").splitlines() if path.stat().st_size else [])}


def save(path: Path, state: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = (json.dumps(state[k], sort_keys=True, ensure_ascii=False) for k in sorted(state))  # sorted = small git diffs
    path.write_text("\n".join(lines) + ("\n" if state else ""), encoding="utf-8")


def _company_key(source: str, company: str) -> str:
    return f"{source}:{company}"


def update(state: dict, results: dict, today: str) -> dict:
    """Apply one day's fetch results.

    results: {"source:company": [Job, ...]} for fetches that worked, or None for a fetch that failed.
    Returns counts: {"new", "gone", "back", "failed"}.
    """
    counts = {"new": 0, "gone": 0, "back": 0, "failed": 0}
    for ckey, jobs in results.items():
        if jobs is None:
            counts["failed"] += 1
            continue
        seen = set()
        for job in jobs:
            if not is_india(job.locations):
                continue
            seen.add(job.key)
            rec = state.get(job.key)
            fields = {**asdict(job), "locations": list(job.locations)}
            if rec is None:
                state[job.key] = {"key": job.key, **fields, "first_seen": today, "last_seen": today,
                                  "gone_on": None, "reappeared": 0}
                counts["new"] += 1
            else:
                if rec["gone_on"] is not None:
                    rec["reappeared"] += 1
                    counts["back"] += 1
                rec.update(fields)
                rec["last_seen"], rec["gone_on"] = today, None
        for key, rec in state.items():
            if _company_key(rec["source"], rec["company"]) == ckey and key not in seen and rec["gone_on"] is None:
                rec["gone_on"] = today
                counts["gone"] += 1
    return counts
