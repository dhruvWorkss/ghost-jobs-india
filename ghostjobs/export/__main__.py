"""Command line: build the versioned exports.

    python -m ghostjobs.export --data data --out site/data --require-fresh

With --require-fresh the command exits with status 1 and writes NOTHING if the data is stale
or its age is unknown (the latest scan failed, or is older than 36 hours). In the daily workflow
that stops the deploy, so the live site keeps its previous version and its own honest timestamp
instead of showing old data as if it were collected today.
"""
import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path

from .. import events as event_log
from .. import scans as scan_log
from .. import state as st
from . import ExportError, build_all, write_all
from .build import freshness
import json


def _history(path: Path) -> list[dict]:
    if not path.exists() or not path.stat().st_size:
        return []
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def main(argv=None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--data", default="data")
    p.add_argument("--out", default="site/data")
    p.add_argument("--now", help="override the clock (UTC, YYYY-MM-DDTHH:MM:SSZ); for tests")
    p.add_argument("--require-fresh", action="store_true", help="exit 1 and write nothing if the data is stale or unknown")
    a = p.parse_args(argv)

    data = Path(a.data)
    now = a.now or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    scans = scan_log.load(data / "scans.jsonl")
    fresh = freshness(scans, now)
    if a.require_fresh and fresh["status"] in ("stale", "unknown"):
        print(f"REFUSING TO PUBLISH: data is {fresh['status']}. {fresh['reason']}", file=sys.stderr)
        return 1
    payloads = build_all(st.load(data / "jobs.jsonl"), _history(data / "history.jsonl"), scans, now,
                         event_log.load(data / "job_events.jsonl"))
    try:
        written = write_all(payloads, Path(a.out))
    except ExportError as e:
        print(e, file=sys.stderr)
        return 1
    s = payloads["summary"]
    print(f"exported {len(written)} files to {a.out}: {s['totals']['open_jobs']} open jobs, "
          f"freshness={fresh['status']}, trends={payloads['trends']['status']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
