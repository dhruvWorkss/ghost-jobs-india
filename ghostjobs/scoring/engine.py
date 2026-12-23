"""Ghost-risk score (0-100) for each open job. Plain rules, no black box.

This is a RISK score, not proof: we cannot see inside a company, and a job can also disappear
because someone was hired. It is NOT the probability that a job is fake or inactive.

Default weights ("rules-v1", see config.py; all are hypotheses to be tuned, not validated predictors):

  Age (days since the company says it went live)   >=180: 40   >=90: 30   >=60: 20   >=30: 10
  Evergreen title ("talent community", ...)         +30   strong signal
  Reposted (an earlier identical posting closed)    +20   strong if it happened 2+ times, else weak
  Same title and place listed several times         +10   weak signal
  Vanished and came back                            +10   weak signal

Risk levels: high = 50 or more, medium = 25-49, low = under 25.
The label a visitor reads is decided separately in labels.py from age and signal strength.
"""
import re
from collections import defaultdict
from datetime import date

from .config import DEFAULT, ScoringConfig
from .signals import EVERGREEN, age_signal, duplicate_signal, evergreen_signal, reappeared_signal, repost_signal

AGE_POINTS = DEFAULT.age_points     # kept for older imports


def norm_title(title: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", (title or "").lower())).strip()


def age_days(rec: dict, today: str) -> int:
    start = (rec.get("published_at") or rec["first_seen"])[:10]
    return (date.fromisoformat(today) - date.fromisoformat(start)).days


def _group_key(rec: dict):
    return rec["company"], norm_title(rec["title"]), tuple(sorted(rec.get("locations") or []))


def _published(rec: dict) -> str:
    return rec.get("published_at") or rec["first_seen"]


def score_all(state: dict, today: str, config: ScoringConfig = DEFAULT) -> list[dict]:
    """Score every currently open job.

    Returns the job record plus: score, risk, age_days, reasons (short plain strings),
    signals (every contribution with strength, family, points and evidence),
    signal_keys (keys of the additional, non-age warning signals) and weights_version.
    """
    groups = defaultdict(list)
    for rec in state.values():
        groups[_group_key(rec)].append(rec)

    out = []
    for rec in state.values():
        if rec["gone_on"] is not None:
            continue
        age = age_days(rec, today)
        siblings = [r for r in groups[_group_key(rec)] if r["key"] != rec["key"]]
        mine = _published(rec)
        closed_earlier = [r for r in siblings if r["gone_on"] is not None and _published(r) < mine]
        open_siblings = [r for r in siblings if r["gone_on"] is None]

        signals, reasons = [], []
        a = age_signal(age, _published(rec), config)
        if a:
            signals.append(a)
            reasons.append(f"open {age} days")
        if (s := evergreen_signal(rec["title"], config)):
            signals.append(s)
            reasons.append("evergreen title")
        if closed_earlier:                                   # a repost takes precedence over a plain duplicate
            signals.append(repost_signal(closed_earlier, config))
            reasons.append("reposted after an earlier identical posting closed")
        elif (s := duplicate_signal(len(open_siblings), config)):
            signals.append(s)
            reasons.append(f"same role listed {len(open_siblings) + 1} times")
        if (s := reappeared_signal(rec.get("reappeared", 0), config)):
            signals.append(s)
            reasons.append("vanished and came back")

        points = min(sum(s.points for s in signals), 100)
        out.append({**rec, "score": points, "age_days": age, "reasons": reasons,
                    "signals": [s.as_dict() for s in signals],
                    "signal_keys": [s.key for s in signals if s.strength != "context"],
                    "weights_version": config.version,
                    "risk": "high" if points >= config.high_from else "medium" if points >= config.medium_from else "low"})
    return out
