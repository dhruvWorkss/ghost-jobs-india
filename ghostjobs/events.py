"""An append-only log of what happened to each job, one line per event (job_events.jsonl).

  first_seen              we saw the job for the first time
  title_changed           the title on the company page changed        detail: from, to
  locations_changed       the listed locations changed                 detail: from, to
  reposted                a new posting matches an earlier one that had closed
  unavailable_at_source   the job stopped appearing on the company page (NOT proof it was filled)
  reappeared              a job that had vanished came back

Events created by the very first scan ever are marked `baseline`: they describe the starting inventory,
not things that happened that day. Nothing is back-filled: for jobs first seen before this log existed,
the timeline simply starts with `first_seen` from the job record.
"""
import json
from pathlib import Path

TYPES = ("first_seen", "title_changed", "locations_changed", "reposted", "unavailable_at_source", "reappeared")


def make(type_: str, key: str, date: str, at: str, scan_id: str, detail: dict | None = None, baseline: bool = False) -> dict:
    assert type_ in TYPES, type_
    return {"type": type_, "job_id": key, "date": date, "at": at, "scan_id": scan_id,
            "detail": detail or {}, "baseline": baseline}


def append_all(path: Path, events: list[dict]) -> None:
    if not events:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        for e in events:
            f.write(json.dumps(e, sort_keys=True, ensure_ascii=False) + "\n")


def load(path: Path) -> list[dict]:
    if not path.exists() or not path.stat().st_size:
        return []
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]
