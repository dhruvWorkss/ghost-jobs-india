"""Scoring weights and thresholds in one place, so they can be challenged and tuned.

These numbers are HYPOTHESES, not validated predictors. The defaults reproduce the rules the public
dashboard has used since launch ("rules-v1"), so adopting this engine does not silently move any score.
To try other weights, build a ScoringConfig (or load one from JSON) with a new `version`; every
assessment records the version it was produced with.
"""
import json
from dataclasses import dataclass, fields
from pathlib import Path


@dataclass(frozen=True)
class ScoringConfig:
    version: str = "rules-v1"
    age_points: tuple = ((180, 40), (90, 30), (60, 20), (30, 10))   # (days, points), checked from the top
    evergreen_points: int = 30
    reposted_points: int = 20
    duplicate_points: int = 10
    reappeared_points: int = 10
    repost_strong_min_prior: int = 2     # a repost is "strong" evidence only if it has happened this many times
    medium_from: int = 25
    high_from: int = 50

    @classmethod
    def from_dict(cls, data: dict) -> "ScoringConfig":
        known = {f.name for f in fields(cls)}
        unknown = set(data) - known
        if unknown:
            raise ValueError(f"Unknown scoring settings: {sorted(unknown)}")
        data = dict(data)
        if "age_points" in data:
            data["age_points"] = tuple((int(d), int(p)) for d, p in data["age_points"])
        return cls(**data)

    @classmethod
    def from_file(cls, path) -> "ScoringConfig":
        return cls.from_dict(json.loads(Path(path).read_text(encoding="utf-8")))


DEFAULT = ScoringConfig()
