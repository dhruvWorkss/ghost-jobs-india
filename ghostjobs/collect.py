"""One daily run: fetch every company's board, update the state files, log the scan.

    python -m ghostjobs.collect --data data
"""
import argparse
import json
import time
from datetime import datetime, timezone
from pathlib import Path

from . import events as ev
from . import scans
from . import state as st
from .providers import FetchError, fetch_company


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def run(companies: list[dict], data_dir: Path, today: str, pause: float = 0.5, fetch=fetch_company,
        now=_utc_now) -> dict:
    started_at = now()
    state = st.load(data_dir / "jobs.jsonl")
    results, failed, per_company = {}, [], {}
    for c in companies:
        ckey = f"{c['source']}:{c['token']}"
        try:
            jobs = fetch(c["source"], c["token"])
            results[ckey] = jobs
            per_company[ckey] = {"ok": True, "fetched": len(jobs)}
        except FetchError as e:
            results[ckey] = None            # leave this company's jobs untouched
            failed.append({"company": ckey, "error": str(e)[:200]})
            per_company[ckey] = {"ok": False, "error": str(e)[:200]}
        time.sleep(pause)
    baseline = not state                    # the very first scan lists everything as "first seen": mark those events
    log = []
    counts = st.update(state, results, today,
                       emit=lambda t, key, detail: log.append(ev.make(t, key, today, started_at, started_at, detail, baseline)))
    st.save(data_dir / "jobs.jsonl", state)
    ev.append_all(data_dir / "job_events.jsonl", log)

    open_now = sum(1 for r in state.values() if r["gone_on"] is None)
    scan = scans.make_record(started_at, now(), today, per_company, counts, open_now)
    scans.append(data_dir / "scans.jsonl", scan)

    # history.jsonl is the older, simpler log. Kept as it was, plus the scan status.
    row = {"date": today, **counts, "open": open_now, "companies": len(companies), "status": scan["status"]}
    with (data_dir / "history.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps(row) + "\n")
    (data_dir / "failed.json").write_text(json.dumps(failed, indent=1) + "\n", encoding="utf-8")
    return row


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--data", default="data")
    p.add_argument("--companies", default="companies.json")
    p.add_argument("--limit", type=int, default=0, help="only the first N companies (for a quick test)")
    a = p.parse_args()
    comps = json.loads(Path(a.companies).read_text())["companies"]
    if a.limit:
        comps = comps[: a.limit]
    Path(a.data).mkdir(parents=True, exist_ok=True)
    print(run(comps, Path(a.data), datetime.now(timezone.utc).date().isoformat()))
