"""Build the five versioned data files the new frontend will read.

    summary.json    headline numbers, label counts, scan status and data freshness
    companies.json  one entry per company
    jobs.json       one entry per open job: age, label, risk assessment, source status
    trends.json     a daily series built only from real scan history

Three ideas stay separate in every file: listing age, risk assessment, and the label a visitor reads
(see labels.py). Nothing here invents data: a trend with too little history says so instead of drawing a line.
"""
import statistics
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

from ..labels import LABEL_TEXT, LABELS, decide
from ..model import is_early_career
from ..scoring import age_days, score_all
from ..summary import display_name

SCHEMA_VERSION = 1
STALE_AFTER_HOURS = 36        # a daily scan older than this is treated as stale
TREND_MIN_DAYS = 7            # fewer observed days than this: trends are marked "insufficient_history"
MIN_OPEN_FOR_RANK = 5         # same threshold the old league table used

AGE_BUCKETS = (("0-29", "Under 30 days", 0, 29), ("30-59", "30 to 59 days", 30, 59), ("60-89", "60 to 89 days", 60, 89),
               ("90-179", "90 to 179 days", 90, 179), ("180+", "180 days or more", 180, None))

LABEL_DEFINITIONS = [
    {"key": "new", "text": LABEL_TEXT["new"], "rule": "Listed under 30 days ago."},
    {"key": "recent", "text": LABEL_TEXT["recent"], "rule": "Listed 30 to 89 days ago."},
    {"key": "old", "text": LABEL_TEXT["old"], "rule": "Listed 90 days or more ago."},
    {"key": "may_not_be_hiring", "text": LABEL_TEXT["may_not_be_hiring"],
     "rule": "Listed 90 days or more ago, and shows one strong warning signal or at least two independent weaker ones. "
             "A hint, not proof."},
]


EVENT_WINDOW_DAYS = 90
UNAVAILABLE_WINDOW_DAYS = 30


def _parse(ts: str) -> datetime:
    return datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def _pct(part, whole):
    return round(100 * part / whole, 1) if whole else 0.0


def initials(name: str) -> str:
    """Two letters for a company avatar. Used instead of external logos (no third-party requests)."""
    words = [w for w in name.replace("-", " ").split() if w[:1].isalnum()]
    if len(words) >= 2:
        return (words[0][0] + words[1][0]).upper()
    return (words[0][:2] if words else "?").upper()


# ---------------------------------------------------------------- scans and freshness

def _scan_brief(scan: dict | None):
    if scan is None:
        return None
    return {"scan_id": scan["scan_id"], "started_at": scan["started_at"], "finished_at": scan["finished_at"],
            "status": scan["status"], "companies_total": scan["companies_total"], "companies_ok": scan["companies_ok"],
            "companies_failed": scan["companies_failed"],
            "failed_companies": sorted(k for k, v in scan["companies"].items() if not v["ok"])}


def freshness(scans: list[dict], now: str) -> dict:
    """Can the data be shown as current? fresh | partial | stale | unknown, with a plain reason."""
    base = {"stale_after_hours": STALE_AFTER_HOURS}
    if not scans:
        return {**base, "status": "unknown", "data_as_of": None,
                "reason": "No scan has been logged yet, so the age of this data is unknown."}
    latest = scans[-1]
    usable = next((s for s in reversed(scans) if s["status"] in ("success", "partial")), None)
    as_of = usable["finished_at"] if usable else None
    if latest["status"] == "failed":
        when = f"The data shown is from {as_of}." if as_of else "No successful scan exists."
        return {**base, "status": "stale", "data_as_of": as_of, "reason": f"The latest scan failed. {when}"}
    hours = (_parse(now) - _parse(latest["finished_at"])).total_seconds() / 3600
    if hours > STALE_AFTER_HOURS:
        return {**base, "status": "stale", "data_as_of": as_of,
                "reason": f"The latest scan finished {hours:.0f} hours ago, which is more than {STALE_AFTER_HOURS}."}
    if latest["status"] == "partial":
        n = latest["companies_failed"]
        return {**base, "status": "partial", "data_as_of": as_of,
                "reason": f"{n} {'company' if n == 1 else 'companies'} could not be fetched in the latest scan; "
                          "their jobs are shown as last seen."}
    return {**base, "status": "fresh", "data_as_of": as_of, "reason": "The latest scan fetched every company."}


def _last_verified(scans: list[dict]) -> dict:
    """{"source:token": finished_at of the latest scan in which that company was fetched OK}"""
    out = {}
    for s in scans:                          # oldest first, so later scans overwrite earlier ones
        for key, res in s["companies"].items():
            if res["ok"]:
                out[key] = s["finished_at"]
    return out


# ---------------------------------------------------------------- jobs and companies

def _assess(state: dict, now: str) -> list[dict]:
    today = now[:10]
    jobs = []
    for r in score_all(state, today):
        signals = r["signals"]
        label, basis = decide(r["age_days"], signals)
        jobs.append({
            "id": r["key"], "company_id": f"{r['source']}:{r['company']}", "company": display_name(r["company"]),
            "source": r["source"], "title": r["title"], "locations": list(r.get("locations") or []),
            "department": r.get("department") or "",
            "url": r["url"] if (r.get("url") or "").startswith("https://") else "",
            "published_at": r.get("published_at"), "first_seen": r["first_seen"], "last_seen": r["last_seen"],
            "age_days": r["age_days"], "early_career": is_early_career(r["title"]),
            "source_status": "listed",
            "label": label, "label_basis": basis,
            "assessment": {"score": r["score"], "risk_level": r["risk"], "weights_version": r["weights_version"],
                           "reasons": list(r["reasons"]), "signal_keys": list(r["signal_keys"]),
                           "signals": [dict(sg) for sg in signals], "assessed_at": now},
        })
    jobs.sort(key=lambda j: (-j["age_days"], j["id"]))
    return jobs


def _label_counts(jobs) -> dict:
    counts = {k: 0 for k in LABELS}
    for j in jobs:
        counts[j["label"]] += 1
    return counts


def build_jobs(state: dict, now: str) -> dict:
    return {"schema_version": SCHEMA_VERSION, "generated_at": now, "jobs": _assess(state, now)}


def build_companies(state: dict, scans: list[dict], now: str, jobs: list[dict] | None = None,
                    baseline: str | None = None) -> dict:
    jobs = jobs if jobs is not None else _assess(state, now)
    by_company = defaultdict(list)
    for j in jobs:
        by_company[j["company_id"]].append(j)
    verified = _last_verified(scans)
    today = date.fromisoformat(now[:10])
    gone_recent = defaultdict(int)
    for r in state.values():
        if r["gone_on"] and today - date.fromisoformat(r["gone_on"]) <= timedelta(days=UNAVAILABLE_WINDOW_DAYS):
            gone_recent[f"{r['source']}:{r['company']}"] += 1
    ids = set(by_company) | set(verified)
    if scans:
        ids |= set(scans[-1]["companies"])
    out = []
    for cid in sorted(ids):
        source, token = cid.split(":", 1)
        js = by_company.get(cid, [])
        ages = [j["age_days"] for j in js]
        name = display_name(token)
        out.append({
            "id": cid, "token": token, "source": source, "name": name, "initials": initials(name),
            "open_jobs": len(js), "ranked": len(js) >= MIN_OPEN_FOR_RANK,
            "label_counts": _label_counts(js),
            "median_age_days": int(statistics.median(ages)) if ages else None,
            "over_90_pct": _pct(sum(a >= 90 for a in ages), len(ages)) if ages else None,
            "high_risk_jobs": sum(j["assessment"]["risk_level"] == "high" for j in js),
            "avg_score": round(statistics.mean(j["assessment"]["score"] for j in js), 1) if js else None,
            "last_verified_at": verified.get(cid),
            # Jobs first seen after the starting inventory and within 7 days. null when we cannot tell what the
            # starting inventory was, because then "new" would be a guess.
            "new_observed_last_7_days": None if baseline is None else sum(
                1 for j in js if j["first_seen"] > baseline and today - date.fromisoformat(j["first_seen"]) <= timedelta(days=7)),
            "reposted_jobs": sum(1 for j in js if "reposted" in j["assessment"]["signal_keys"]),
            "unavailable_last_30_days": gone_recent.get(cid, 0),
        })
    return {"schema_version": SCHEMA_VERSION, "generated_at": now, "companies": out}


# ---------------------------------------------------------------- summary

HISTORY_MIN_DAYS = 7      # a role counts as "observed long enough" once we have watched it for this many days


def build_data_quality(state: dict, scans: list[dict], jobs: list[dict], now: str) -> dict:
    """How much of the picture is real observation? Lets a reader tell a genuine change in job availability from a
    problem in collecting the data. Purely descriptive: it changes no label or score."""
    today = date.fromisoformat(now[:10])
    latest = scans[-1] if scans else None
    verified = _last_verified(scans)
    ids = set(latest["companies"]) if latest else set()
    ok_now = sorted(k for k, v in (latest["companies"] if latest else {}).items() if v["ok"])
    failed_now = sorted(ids - set(ok_now))
    usable = next((s for s in reversed(scans) if s["status"] in ("success", "partial")), None)
    last_complete = next((s for s in reversed(scans) if s["status"] == "success"), None)
    observed = sum(1 for j in jobs if (today - date.fromisoformat(j["first_seen"])).days >= HISTORY_MIN_DAYS)
    return {
        "companies": {
            "tracked": len(ids), "checked_in_latest_scan": len(ok_now), "failed_in_latest_scan": len(failed_now),
            "failed_ids": failed_now, "never_verified": sum(1 for c in ids if c not in verified),
        },
        "scans_logged": len(scans),
        "latest_scan_status": latest["status"] if latest else None,
        "last_complete_scan": _scan_brief(last_complete),            # every company fetched
        "last_usable_scan": _scan_brief(usable),                    # complete or partial: the data shown comes from here
        "observation": {
            "first_scan_at": scans[0]["started_at"] if scans else None,
            "observed_days": (today - date.fromisoformat(scans[0]["started_at"][:10])).days if scans else 0,
            "min_history_days": HISTORY_MIN_DAYS,
            "jobs_observed_long_enough": observed, "jobs_total": len(jobs),
        },
    }

def build_summary(state: dict, scans: list[dict], now: str, jobs: list[dict] | None = None) -> dict:
    jobs = jobs if jobs is not None else _assess(state, now)
    ages = [j["age_days"] for j in jobs]
    early = [j for j in jobs if j["early_career"]]
    today = date.fromisoformat(now[:10])
    unavailable = sum(1 for r in state.values() if r["gone_on"] and
                      today - date.fromisoformat(r["gone_on"]) <= timedelta(days=30))
    buckets = [{"key": k, "label": text, "min_days": lo, "max_days": hi,
                "count": sum(1 for a in ages if a >= lo and (hi is None or a <= hi))} for k, text, lo, hi in AGE_BUCKETS]
    last_ok = next((s for s in reversed(scans) if s["status"] == "success"), None)
    return {
        "schema_version": SCHEMA_VERSION, "generated_at": now,
        "freshness": freshness(scans, now),
        "last_scan": _scan_brief(scans[-1] if scans else None),
        "last_successful_scan": _scan_brief(last_ok),
        "totals": {
            "open_jobs": len(jobs), "companies": len({j["company_id"] for j in jobs}),
            "median_age_days": int(statistics.median(ages)) if ages else None,
            "over_90_pct": _pct(sum(a >= 90 for a in ages), len(ages)) if ages else None,
            "early_career_open": len(early),
            "early_career_over_90_pct": _pct(sum(j["age_days"] >= 90 for j in early), len(early)) if early else None,
            "unavailable_last_30_days": unavailable,
            # jobs with at least one additional warning signal (any strength, any age). The label is stricter.
            "with_warning_signals": sum(1 for j in jobs if j["assessment"]["signal_keys"]),
        },
        "label_counts": _label_counts(jobs),
        "label_definitions": LABEL_DEFINITIONS,
        "risk_level_counts": {lv: sum(j["assessment"]["risk_level"] == lv for j in jobs) for lv in ("low", "medium", "high")},
        "age_buckets": buckets,
        "data_quality": build_data_quality(state, scans, jobs, now),
    }


# ---------------------------------------------------------------- trends

def build_trends(history: list[dict], now: str) -> dict:
    """A daily series from the scan history, and nothing else.

    The very first scan ever recorded lists every job as "new". That is the starting inventory, not
    jobs that appeared that day, so it is reported as `baseline_jobs` and kept out of `new`.
    Days where every scan failed are skipped. Rows from before scan status was logged count as usable.
    """
    rows = [r for r in history if r.get("status", "success") != "failed"]
    rows.sort(key=lambda r: r["date"])          # stable: runs on the same day keep their order
    days, baseline_date = {}, rows[0]["date"] if rows else None
    for i, r in enumerate(rows):
        d = days.setdefault(r["date"], {"date": r["date"], "open": 0, "new": 0, "gone": 0, "reappeared": 0,
                                        "scans": 0, "baseline_jobs": None})
        if i == 0:
            d["baseline_jobs"] = r["new"]       # starting inventory, not newly published jobs
        else:
            d["new"] += r["new"]
        d["gone"] += r["gone"]
        d["reappeared"] += r["back"]
        d["open"] = r["open"]                    # the last scan of the day wins
        d["scans"] += 1
    series = list(days.values())
    ok = len(series) >= TREND_MIN_DAYS
    return {
        "schema_version": SCHEMA_VERSION, "generated_at": now,
        "status": "ok" if ok else "insufficient_history",
        "min_days": TREND_MIN_DAYS, "observed_days": len(series), "baseline_date": baseline_date,
        "note": ("" if ok else f"Only {len(series)} day{'s' if len(series) != 1 else ''} of scan history so far. "
                 f"Trend charts need at least {TREND_MIN_DAYS} days to be meaningful."),
        "days": series,
    }


def baseline_date(history: list[dict]) -> str | None:
    """The date of the first usable scan: the starting inventory, not newly published jobs."""
    rows = sorted((r for r in history if r.get("status", "success") != "failed"), key=lambda r: r["date"])
    return rows[0]["date"] if rows else None


def build_events(state: dict, events: list[dict], now: str) -> dict:
    """Recent lifecycle events and recently unavailable listings. Never says a job was "filled"."""
    today = date.fromisoformat(now[:10])
    recent = [e for e in events if not e["baseline"] and today - date.fromisoformat(e["date"]) <= timedelta(days=EVENT_WINDOW_DAYS)]
    recent.sort(key=lambda e: (e["at"], e["job_id"], e["type"]), reverse=True)
    out_events = [{"job_id": e["job_id"], "type": e["type"], "date": e["date"], "at": e["at"], "detail": e["detail"]}
                  for e in recent[:5000]]
    unavailable = []
    for r in state.values():
        if r["gone_on"] and today - date.fromisoformat(r["gone_on"]) <= timedelta(days=UNAVAILABLE_WINDOW_DAYS):
            unavailable.append({
                "id": r["key"], "company_id": f"{r['source']}:{r['company']}", "company": display_name(r["company"]),
                "title": r["title"], "locations": list(r.get("locations") or []),
                "url": r["url"] if (r.get("url") or "").startswith("https://") else "",
                "first_seen": r["first_seen"], "last_seen": r["last_seen"], "unavailable_since": r["gone_on"],
                "listed_days": age_days(r, r["gone_on"]), "source_status": "unavailable_at_source"})
    unavailable.sort(key=lambda u: (u["unavailable_since"], u["id"]), reverse=True)
    return {"schema_version": SCHEMA_VERSION, "generated_at": now, "event_window_days": EVENT_WINDOW_DAYS,
            "unavailable_window_days": UNAVAILABLE_WINDOW_DAYS, "events": out_events, "unavailable": unavailable}


def build_all(state: dict, history: list[dict], scans: list[dict], now: str, events: list[dict] | None = None) -> dict:
    jobs = _assess(state, now)
    return {
        "summary": build_summary(state, scans, now, jobs),
        "companies": build_companies(state, scans, now, jobs, baseline_date(history)),
        "jobs": {"schema_version": SCHEMA_VERSION, "generated_at": now, "jobs": jobs},
        "trends": build_trends(history, now),
        "events": build_events(state, events or [], now),
    }
