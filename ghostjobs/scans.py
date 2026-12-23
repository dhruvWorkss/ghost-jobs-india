"""One record per collection run: when it ran, what happened, and which companies worked.

    success   every company was fetched
    partial   some companies were fetched and some failed
    failed    nothing could be fetched (the job state is left exactly as it was)

A failed or partial scan never marks anything as closed: companies that failed are skipped
(see state.update). The scan log is what lets the site say honestly how fresh its data is.
"""
import json
from pathlib import Path

SCHEMA_VERSION = 1


def classify(total: int, ok: int) -> str:
    if total == 0 or ok == 0:
        return "failed"
    return "success" if ok == total else "partial"


def make_record(started_at: str, finished_at: str, date: str, per_company: dict, counts: dict, open_now: int) -> dict:
    """per_company: {"source:token": {"ok": True, "fetched": 12} | {"ok": False, "error": "..."}}"""
    total = len(per_company)
    ok = sum(1 for r in per_company.values() if r["ok"])
    return {
        "schema_version": SCHEMA_VERSION,
        "scan_id": started_at,
        "started_at": started_at,
        "finished_at": finished_at,
        "date": date,
        "status": classify(total, ok),
        "companies_total": total,
        "companies_ok": ok,
        "companies_failed": total - ok,
        "new": counts["new"], "gone": counts["gone"], "back": counts["back"],
        "open": open_now,
        "companies": per_company,
    }


def append(path: Path, record: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, sort_keys=True, ensure_ascii=False) + "\n")


def load(path: Path) -> list[dict]:
    """All scan records, oldest first. A missing file means no scans have been logged yet."""
    if not path.exists() or not path.stat().st_size:
        return []
    return sorted((json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()),
                  key=lambda r: r["started_at"])
