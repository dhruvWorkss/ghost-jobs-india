"""Ghost-risk score (0-100) for each open job. Plain rules, no black box.

This is a RISK score, not proof: we cannot see inside a company, and a job can also disappear
because someone was hired. The rules and weights are listed here so anyone can challenge them.

  Age (days since the company says it went live)   >=180: 40   >=90: 30   >=60: 20   >=30: 10
  Evergreen title ("talent community", ...)         +30
  Reposted (an earlier identical posting closed)    +20
  Same title and place listed several times         +10
  Vanished and came back                            +10

Risk bands: high = 50 or more, medium = 25-49, low = under 25.
"""
import re
from collections import defaultdict
from datetime import date

AGE_POINTS = ((180, 40), (90, 30), (60, 20), (30, 10))
EVERGREEN = re.compile(
    r"talent (community|network|pool|pipeline)|future (opportunit|opening|role)|general application|"
    r"open application|expression of interest|join our (talent|network|team of)|evergreen|"
    r"don'?t see (a|the) (role|position)", re.I)


def norm_title(title: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", (title or "").lower())).strip()


def age_days(rec: dict, today: str) -> int:
    start = (rec.get("published_at") or rec["first_seen"])[:10]
    return (date.fromisoformat(today) - date.fromisoformat(start)).days


def _group_key(rec: dict):
    return rec["company"], norm_title(rec["title"]), tuple(sorted(rec.get("locations") or []))


def score_all(state: dict, today: str) -> list[dict]:
    """Score every currently open job. Returns records with `score`, `risk`, `reasons`, `age_days`."""
    groups = defaultdict(list)
    for rec in state.values():
        groups[_group_key(rec)].append(rec)

    out = []
    for rec in state.values():
        if rec["gone_on"] is not None:
            continue
        points, reasons, signal_keys = 0, [], []   # signal_keys: the additional (non-age) signals, used by labels.py
        age = age_days(rec, today)
        for limit, pts in AGE_POINTS:
            if age >= limit:
                points += pts
                reasons.append(f"open {age} days")
                break
        if EVERGREEN.search(rec["title"]):
            points += 30
            reasons.append("evergreen title")
            signal_keys.append("evergreen_title")
        siblings = [r for r in groups[_group_key(rec)] if r["key"] != rec["key"]]
        mine = rec.get("published_at") or rec["first_seen"]
        if any(r["gone_on"] is not None and (r.get("published_at") or r["first_seen"]) < mine for r in siblings):
            points += 20
            reasons.append("reposted after an earlier identical posting closed")
            signal_keys.append("reposted")
        elif any(r["gone_on"] is None for r in siblings):
            points += 10
            reasons.append(f"same role listed {len(siblings) + 1} times")
            signal_keys.append("duplicate_listing")
        if rec.get("reappeared", 0) > 0:
            points += 10
            reasons.append("vanished and came back")
            signal_keys.append("reappeared")
        points = min(points, 100)
        out.append({**rec, "score": points, "age_days": age, "reasons": reasons, "signal_keys": signal_keys,
                    "risk": "high" if points >= 50 else "medium" if points >= 25 else "low"})
    return out
