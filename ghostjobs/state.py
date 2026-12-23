"""Remember every India job we have seen, and when we saw it.

State is a dict {job key: record}. One record per job:
  first_seen / last_seen   the days WE saw it (published_at is when the company says it went live)
  gone_on                  the first day a successful fetch no longer listed it (None while open)
  reappeared               how many times it vanished and came back
A company whose fetch FAILED is left untouched, so a network error never looks like "job removed".
"""
import json
from collections import defaultdict
from dataclasses import asdict
from pathlib import Path

from .model import Job, is_india
from .scoring.engine import group_key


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


def _published(rec: dict) -> str:
    return rec.get("published_at") or rec["first_seen"]


def update(state: dict, results: dict, today: str, emit=None) -> dict:
    """Apply one day's fetch results.

    results: {"source:company": [Job, ...]} for fetches that worked, or None for a fetch that failed.
    emit: optional callable emit(type, job_key, detail) that receives one event per change (see events.py).
    Returns counts: {"new", "gone", "back", "failed"}.
    """
    emit = emit or (lambda *a, **k: None)
    counts = {"new": 0, "gone": 0, "back": 0, "failed": 0}
    closed_by_group = defaultdict(list)                 # closed postings, to spot reposts of new jobs
    for r in state.values():
        if r["gone_on"] is not None:
            closed_by_group[group_key(r)].append(r)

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
                state[job.key] = rec = {"key": job.key, **fields, "first_seen": today, "last_seen": today,
                                        "gone_on": None, "reappeared": 0}
                counts["new"] += 1
                emit("first_seen", job.key, {"title": job.title, "company": job.company, "source": job.source})
                earlier = [r for r in closed_by_group.get(group_key(rec), []) if _published(r) < _published(rec)]
                if earlier:
                    last = max(earlier, key=lambda r: r["gone_on"])
                    emit("reposted", job.key, {"earlier_job_id": last["key"], "earlier_closed_on": last["gone_on"],
                                               "earlier_postings": len(earlier)})
            else:
                if rec["title"] != job.title:
                    emit("title_changed", job.key, {"from": rec["title"], "to": job.title})
                if sorted(rec.get("locations") or []) != sorted(job.locations):
                    emit("locations_changed", job.key, {"from": list(rec.get("locations") or []), "to": list(job.locations)})
                if rec["gone_on"] is not None:
                    rec["reappeared"] += 1
                    counts["back"] += 1
                    emit("reappeared", job.key, {"was_unavailable_since": rec["gone_on"]})
                rec.update(fields)
                rec["last_seen"], rec["gone_on"] = today, None
        for key, rec in state.items():
            if _company_key(rec["source"], rec["company"]) == ckey and key not in seen and rec["gone_on"] is None:
                rec["gone_on"] = today
                counts["gone"] += 1
                emit("unavailable_at_source", key, {"last_seen": rec["last_seen"]})
    return counts
