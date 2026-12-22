"""One daily run: fetch every company's board, update the state files.

    python -m ghostjobs.collect --data data
"""
import argparse
import json
import time
from datetime import datetime, timezone
from pathlib import Path

from . import state as st
from .providers import FetchError, fetch_company


def run(companies: list[dict], data_dir: Path, today: str, pause: float = 0.5, fetch=fetch_company) -> dict:
    state = st.load(data_dir / "jobs.jsonl")
    results, failed = {}, []
    for c in companies:
        ckey = f"{c['source']}:{c['token']}"
        try:
            results[ckey] = fetch(c["source"], c["token"])
        except FetchError as e:
            results[ckey] = None            # leave this company's jobs untouched
            failed.append({"company": ckey, "error": str(e)[:200]})
        time.sleep(pause)
    counts = st.update(state, results, today)
    st.save(data_dir / "jobs.jsonl", state)

    open_now = sum(1 for r in state.values() if r["gone_on"] is None)
    row = {"date": today, **counts, "open": open_now, "companies": len(companies)}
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
