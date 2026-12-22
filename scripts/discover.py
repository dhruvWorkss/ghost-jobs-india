"""Find which candidate company names have a public job board with postings in India.

    python scripts/discover.py            # writes companies.json

One request at a time, with a pause, so we are polite to the job-board servers.
"""
import json, sys, time
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from ghostjobs.model import is_early_career, is_india
from ghostjobs.providers import FetchError, PARSERS, fetch_company

ROOT = Path(__file__).resolve().parent.parent
tokens = sorted(set((ROOT / "scripts" / "candidates.txt").read_text().split()))
found, probed = [], 0
for token in tokens:
    for source in PARSERS:
        probed += 1
        try:
            jobs = fetch_company(source, token)
        except FetchError:
            time.sleep(0.3)
            continue
        india = [j for j in jobs if is_india(j.locations)]
        if india:
            found.append({"source": source, "token": token, "total": len(jobs), "india": len(india),
                          "early_india": sum(is_early_career(j.title) for j in india)})
            print(f"{source:10} {token:36} total {len(jobs):4}  india {len(india):4}", flush=True)
        time.sleep(0.4)

found.sort(key=lambda c: -c["india"])
(ROOT / "companies.json").write_text(json.dumps({"checked": date.today().isoformat(), "companies": found}, indent=1) + "\n")
print(f"\n{len(found)} boards with India postings out of {probed} requests; "
      f"{sum(c['india'] for c in found)} India postings in total")
