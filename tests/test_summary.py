from ghostjobs.summary import build


def rec(i, company="acme", title="Backend Engineer", published="2026-12-10T00:00:00Z", gone=None):
    return {"key": f"lever:{company}:{i}", "source": "lever", "company": company, "job_id": str(i), "title": title,
            "locations": ["Pune", f"loc{i}"], "published_at": published, "first_seen": "2026-12-10",
            "last_seen": "2026-12-20", "gone_on": gone, "reappeared": 0, "url": f"https://x/{i}"}


def test_totals_and_league_threshold():
    state = {r["key"]: r for r in [rec(i) for i in range(6)] + [rec(9, "tiny"), rec(10, gone="2026-12-15")]}
    out = build(state, [], "2026-12-20")
    assert out["totals"]["open_jobs"] == 7 and out["totals"]["closed_tracked"] == 1
    assert [c["company"] for c in out["league"]] == ["acme"]          # "tiny" has only 1 open job


def test_old_jobs_rank_first_and_early_career_counted():
    old = rec(1, title="Associate Software Engineer", published="2026-01-01T00:00:00Z")
    new = rec(2)
    out = build({old["key"]: old, new["key"]: new}, [], "2026-12-20")
    assert out["top_jobs"][0]["title"] == "Associate Software Engineer"
    assert out["totals"]["early_career_open"] == 1 and out["totals"]["early_career_over_90_pct"] == 100.0


def test_dots_are_one_per_open_job_and_names_are_readable():
    from ghostjobs.summary import display_name
    assert display_name("razorpaysoftwareprivatelimited") == "Razorpay" and display_name("openai") == "OpenAI"
    assert display_name("some-new_company") == "Some New Company"


def test_fresh_jobs_are_recent_and_low_risk():
    new = rec(1, title="Backend Engineer", published="2026-12-20T00:00:00Z")
    old = rec(2, title="Old Role", published="2025-01-01T00:00:00Z")
    out = build({new["key"]: new, old["key"]: old}, [], "2026-12-23")
    assert [j["title"] for j in out["fresh_jobs"]] == ["Backend Engineer"]
    assert len(out["dots"]) == 2
