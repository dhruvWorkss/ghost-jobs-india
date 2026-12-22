from ghostjobs.scoring import age_days, norm_title, score_all


def rec(job_id, title="Backend Engineer", published="2026-12-01T00:00:00Z", gone=None, locs=("Pune",), back=0):
    return {"key": f"lever:acme:{job_id}", "source": "lever", "company": "acme", "job_id": job_id, "title": title,
            "locations": list(locs), "published_at": published, "first_seen": "2026-12-01", "last_seen": "2026-12-20",
            "gone_on": gone, "reappeared": back}


def scored(*recs, today="2026-12-20"):
    return {r["job_id"]: r for r in score_all({r["key"]: r for r in recs}, today)}


def test_new_posting_is_low_risk():
    r = scored(rec("1"))["1"]
    assert r["score"] == 0 and r["risk"] == "low" and r["age_days"] == 19


def test_age_thresholds():
    assert scored(rec("1", published="2026-06-01T00:00:00Z"))["1"]["score"] == 40
    assert scored(rec("1", published="2026-09-01T00:00:00Z"))["1"]["score"] == 30
    assert scored(rec("1", published="2026-11-10T00:00:00Z"))["1"]["score"] == 10


def test_evergreen_title_adds_points():
    r = scored(rec("1", title="Join our Talent Community"))["1"]
    assert r["score"] == 30 and "evergreen title" in r["reasons"]


def test_repost_after_closed_identical_posting():
    old = rec("1", published="2026-03-01T00:00:00Z", gone="2026-11-30")
    new = rec("2", published="2026-12-01T00:00:00Z")
    r = scored(old, new)["2"]
    assert r["score"] == 20 and any("reposted" in x for x in r["reasons"])
    assert "1" not in scored(old, new)   # closed jobs are not scored


def test_duplicate_open_listings_get_small_penalty():
    a, b = scored(rec("1"), rec("2")).values()
    assert a["score"] == b["score"] == 10


def test_reappeared_and_cap_at_100():
    r = scored(rec("1", title="Talent Community", published="2025-01-01T00:00:00Z", back=2))["1"]
    assert r["score"] == 80 and r["risk"] == "high"


def test_helpers():
    assert norm_title("  Senior Backend Engineer (Pune) - II ") == "senior backend engineer pune ii"
    assert age_days({"published_at": None, "first_seen": "2026-12-10"}, "2026-12-20") == 10
