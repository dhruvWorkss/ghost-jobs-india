import json

import pytest

from ghostjobs.labels import decide
from ghostjobs.scoring import DEFAULT, ScoringConfig, score_all

from tests.test_scoring import rec


def one(*recs, today="2026-12-20", config=DEFAULT, job="1"):
    return {r["job_id"]: r for r in score_all({r["key"]: r for r in recs}, today, config)}[job]


def sig(result, key):
    return next(s for s in result["signals"] if s["key"] == key)


def test_every_signal_carries_points_strength_family_and_evidence():
    r = one(rec("1", title="Talent community", published="2026-01-01T00:00:00Z"))
    assert {s["key"] for s in r["signals"]} == {"listing_age", "evergreen_title"}
    for s in r["signals"]:
        assert set(s) == {"key", "family", "strength", "points", "evidence"} and s["evidence"]
    assert sig(r, "listing_age")["strength"] == "context" and sig(r, "listing_age")["points"] == 40
    ev = sig(r, "evergreen_title")
    assert ev["strength"] == "strong" and "talent community" in ev["evidence"].lower() and ev["points"] == 30
    assert r["score"] == sum(s["points"] for s in r["signals"]) == 70
    assert r["weights_version"] == "rules-v1"


def test_age_evidence_names_the_publish_date():
    r = one(rec("1", published="2026-06-01T00:00:00Z"))
    assert "2026-06-01" in sig(r, "listing_age")["evidence"] and "202 days" in sig(r, "listing_age")["evidence"]


def test_default_scores_match_the_rules_the_dashboard_has_always_used():
    assert one(rec("1", published="2026-06-01T00:00:00Z"))["score"] == 40
    assert one(rec("1", published="2026-09-01T00:00:00Z"))["score"] == 30
    assert one(rec("1"))["score"] == 0 and one(rec("1"))["signals"] == []
    r = one(rec("1", back=2))
    assert r["score"] == 10 and r["reasons"] == ["vanished and came back"]


def test_a_single_repost_is_weak_and_repeated_reposts_are_strong():
    one_prior = one(rec("1", published="2026-12-05T00:00:00Z"),
                    rec("0", published="2026-11-01T00:00:00Z", gone="2026-12-01"))
    assert sig(one_prior, "reposted")["strength"] == "weak" and "1 earlier identical posting closed" in sig(one_prior, "reposted")["evidence"]
    two_priors = one(rec("1", published="2026-12-05T00:00:00Z"),
                     rec("0", published="2026-11-01T00:00:00Z", gone="2026-12-01"),
                     rec("00", published="2026-10-01T00:00:00Z", gone="2026-10-20"))
    s = sig(two_priors, "reposted")
    assert s["strength"] == "strong" and "2 earlier identical postings closed" in s["evidence"] and "2026-12-01" in s["evidence"]


def test_a_duplicate_listing_is_a_weak_signal_with_evidence():
    r = one(rec("1"), rec("2"))
    s = sig(r, "duplicate_listing")
    assert s["strength"] == "weak" and s["family"] == "parallel_listings" and "2 times at once" in s["evidence"]


def test_old_job_with_only_a_duplicate_is_not_labelled_may_not_be_hiring():
    r = one(rec("1", published="2026-06-01T00:00:00Z"), rec("2", published="2026-06-01T00:00:00Z"))
    assert r["score"] == 50 and r["risk"] == "high"                  # risk is high...
    assert decide(r["age_days"], r["signals"]) == ("old", "age_only")   # ...but one weak signal does not earn the label


def test_old_job_with_duplicate_and_reappeared_gets_the_label_through_two_families():
    r = one(rec("1", published="2026-06-01T00:00:00Z", back=1), rec("2", published="2026-06-01T00:00:00Z"))
    assert {sig(r, k)["family"] for k in ("duplicate_listing", "reappeared")} == {"parallel_listings", "repost_behavior"}
    assert decide(r["age_days"], r["signals"]) == ("may_not_be_hiring", "independent_weak_signals")


def test_weights_are_configurable_and_the_version_is_recorded():
    cfg = ScoringConfig(version="trial-2", evergreen_points=5, high_from=40)
    r = one(rec("1", title="Talent community", published="2026-06-01T00:00:00Z"), config=cfg)
    assert r["score"] == 45 and r["risk"] == "high" and r["weights_version"] == "trial-2"
    assert one(rec("1", title="Talent community", published="2026-06-01T00:00:00Z"))["score"] == 70   # default untouched


def test_config_loads_from_json_and_rejects_unknown_settings(tmp_path):
    p = tmp_path / "w.json"
    p.write_text(json.dumps({"version": "file-1", "duplicate_points": 3, "age_points": [[100, 25]]}))
    cfg = ScoringConfig.from_file(p)
    assert cfg.duplicate_points == 3 and cfg.age_points == ((100, 25),) and cfg.version == "file-1"
    with pytest.raises(ValueError, match="Unknown scoring settings"):
        ScoringConfig.from_dict({"evergren_points": 1})


def test_score_is_capped_at_100():
    cfg = ScoringConfig(evergreen_points=90)
    assert one(rec("1", title="Talent community", published="2026-01-01T00:00:00Z"), config=cfg)["score"] == 100
