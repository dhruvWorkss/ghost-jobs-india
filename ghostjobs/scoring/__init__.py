"""Explainable rule-based risk scoring. `from ghostjobs.scoring import score_all` works as it always has."""
from .config import DEFAULT, ScoringConfig
from .engine import AGE_POINTS, age_days, group_key, norm_title, score_all
from .signals import EVERGREEN, Signal

__all__ = ["DEFAULT", "ScoringConfig", "AGE_POINTS", "age_days", "norm_title", "group_key", "score_all", "EVERGREEN", "Signal"]
