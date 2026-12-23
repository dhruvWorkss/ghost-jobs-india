import copy
import json

import pytest

from ghostjobs import scans as scan_log
from ghostjobs.export import ExportError, build_all, validate, write_all
from ghostjobs.export import __main__ as cli
from ghostjobs.export.build import build_companies, build_jobs, build_summary, build_trends, freshness, initials
from ghostjobs.summary import build as legacy_build

from tests.test_scoring import rec

NOW = "2026-12-20T09:00:00Z"
COUNTS = {"new": 0, "gone": 0, "back": 0}


def scan(started, status="success", companies=None, finished=None):
    companies = companies or {"lever:acme": {"ok": True, "fetched": 3}}
    if status == "failed":
        companies = {k: {"ok": False, "error": "down"} for k in companies}
    rec_ = scan_log.make_record(started, finished or started, started[:10], companies, COUNTS, 3)
    assert rec_["status"] == status
    return rec_


def state_of(*recs):
    return {r["key"]: r for r in recs}


def job(i, **kw):
    """A test job with a unique title (so no accidental 'listed several times' signal) and an https url."""
    kw.setdefault("title", f"Role {i}")
    return {**rec(i, **kw), "url": f"https://example.com/{i}"}


def sample_state():
    return state_of(
        job("1", published="2026-12-15T00:00:00Z"),                                   # 5 days: new
        job("2", published="2026-11-01T00:00:00Z"),                                   # 49 days: recent
        job("3", published="2026-01-01T00:00:00Z"),                                   # 353 days, no other signal: old
        job("4", title="Talent community", published="2026-01-01T00:00:00Z"),         # old + evergreen
        job("5", title="Gone Role", published="2026-10-01T00:00:00Z", gone="2026-12-15"),
        {**job("6", title="Ops"), "url": "http://insecure.example/6"},
        {**job("7", title="Data Analyst I"), "url": "https://ok.example/7", "company": "other", "key": "lever:other:7"},
    )


GOOD_SCANS = [scan("2026-12-20T08:00:00Z")]


def exports(state=None, history=None, scans=None, now=NOW):
    return build_all(state if state is not None else sample_state(), history or [], scans if scans is not None else GOOD_SCANS, now)


# ------------------------------------------------------------------ contract

def test_all_exports_match_their_schemas():
    for name, payload in exports().items():
        validate(name, payload)
        assert payload["schema_version"] == 1 and payload["generated_at"] == NOW


def test_scan_records_match_the_scan_schema():
    validate("scan", scan("2026-12-20T08:00:00Z"))
    validate("scan", scan("2026-12-20T08:00:00Z", "failed"))


def test_schema_rejects_broken_payloads():
    good = exports()
    broken = copy.deepcopy(good["summary"])
    del broken["schema_version"]
    with pytest.raises(ExportError, match="schema_version"):
        validate("summary", broken)
    bad_label = copy.deepcopy(good["jobs"])
    bad_label["jobs"][0]["label"] = "ghost"
    with pytest.raises(ExportError):
        validate("jobs", bad_label)
    extra = copy.deepcopy(good["companies"])
    extra["companies"][0]["surprise"] = 1
    with pytest.raises(ExportError):
        validate("companies", extra)


def test_write_all_writes_nothing_if_any_file_is_invalid(tmp_path):
    payloads = exports()
    payloads["trends"] = {"schema_version": 1}
    with pytest.raises(ExportError):
        write_all(payloads, tmp_path / "out")
    assert not (tmp_path / "out").exists()


def test_write_all_writes_every_json_file(tmp_path):
    paths = write_all(exports(), tmp_path / "out")
    assert sorted(p.name for p in paths) == ["companies.json", "events.json", "jobs.json", "summary.json", "trends.json"]
    assert json.loads((tmp_path / "out" / "summary.json").read_text())["totals"]["open_jobs"] == 6


# ------------------------------------------------------------------ jobs: age, risk and label stay separate

def test_job_records_keep_age_risk_label_and_source_status_apart():
    jobs = {j["id"].split(":")[-1]: j for j in build_jobs(sample_state(), NOW)["jobs"]}
    assert "5" not in jobs                                   # closed jobs are not in the open list
    old = jobs["3"]
    assert old["age_days"] == 353 and old["label"] == "old" and old["assessment"]["risk_level"] == "medium"
    assert old["source_status"] == "listed" and old["assessment"]["assessed_at"] == NOW
    flagged = jobs["4"]
    assert flagged["label"] == "may_not_be_hiring" and flagged["label_basis"] == "strong_signal"
    assert flagged["assessment"]["signal_keys"] == ["evergreen_title"]
    assert [x["key"] for x in flagged["assessment"]["signals"]] == ["listing_age", "evergreen_title"]
    assert all(x["evidence"] for x in flagged["assessment"]["signals"]) and flagged["assessment"]["weights_version"] == "rules-v1"
    assert old["label_basis"] == "age_only"
    assert jobs["1"]["label"] == "new" and jobs["1"]["assessment"]["score"] == 0


def test_only_https_urls_are_published_and_early_career_is_flagged():
    jobs = {j["id"].split(":")[-1]: j for j in build_jobs(sample_state(), NOW)["jobs"]}
    assert jobs["6"]["url"] == "" and jobs["7"]["url"] == "https://ok.example/7"
    assert jobs["7"]["early_career"] is True and jobs["6"]["early_career"] is False


def test_label_counts_add_up_to_open_jobs():
    s = build_summary(sample_state(), GOOD_SCANS, NOW)
    assert sum(s["label_counts"].values()) == s["totals"]["open_jobs"] == 6
    assert sum(b["count"] for b in s["age_buckets"]) == 6
    assert sum(s["risk_level_counts"].values()) == 6
    assert [d["key"] for d in s["label_definitions"]] == ["new", "recent", "old", "may_not_be_hiring"]


def test_warning_signal_count_is_separate_from_the_label_count():
    s = build_summary(sample_state(), GOOD_SCANS, NOW)
    assert s["totals"]["with_warning_signals"] == 1             # only the evergreen-title job has a non-age signal
    assert s["label_counts"]["may_not_be_hiring"] == 1


def test_unavailable_jobs_are_counted_but_never_called_filled():
    s = build_summary(sample_state(), GOOD_SCANS, NOW)
    assert s["totals"]["unavailable_last_30_days"] == 1       # job 5 vanished on 2026-12-15


# ------------------------------------------------------------------ freshness: never show stale data as fresh

def test_freshness_fresh_partial_stale_unknown():
    assert freshness([], NOW)["status"] == "unknown"
    assert freshness([scan("2026-12-20T08:00:00Z")], NOW)["status"] == "fresh"
    part = scan("2026-12-20T08:00:00Z", "partial", {"lever:a": {"ok": True, "fetched": 1}, "lever:b": {"ok": False, "error": "x"}})
    assert freshness([part], NOW)["status"] == "partial" and "1 company" in freshness([part], NOW)["reason"]
    assert freshness([scan("2026-12-18T08:00:00Z")], NOW)["status"] == "stale"      # 49 hours old


def test_a_failed_latest_scan_is_stale_and_points_to_the_last_good_data():
    ok, bad = scan("2026-12-19T08:00:00Z"), scan("2026-12-20T08:00:00Z", "failed")
    f = freshness([ok, bad], NOW)
    assert f["status"] == "stale" and f["data_as_of"] == ok["finished_at"] and "failed" in f["reason"]
    s = build_summary(sample_state(), [ok, bad], NOW)
    assert s["last_scan"]["status"] == "failed" and s["last_successful_scan"]["scan_id"] == ok["scan_id"]


def test_only_failed_scans_means_stale_with_no_data_date():
    f = freshness([scan("2026-12-20T08:00:00Z", "failed")], NOW)
    assert f["status"] == "stale" and f["data_as_of"] is None


def run_cli(tmp_path, *extra):
    return cli.main(["--data", str(tmp_path / "data"), "--out", str(tmp_path / "out"), "--now", NOW, *extra])


def seed(tmp_path, scans_):
    from ghostjobs import state as st
    (tmp_path / "data").mkdir()
    st.save(tmp_path / "data" / "jobs.jsonl", sample_state())
    for s in scans_:
        scan_log.append(tmp_path / "data" / "scans.jsonl", s)


def test_cli_publishes_when_fresh(tmp_path):
    seed(tmp_path, GOOD_SCANS)
    assert run_cli(tmp_path, "--require-fresh") == 0
    assert (tmp_path / "out" / "jobs.json").exists()


def test_cli_refuses_to_publish_stale_data(tmp_path, capsys):
    seed(tmp_path, [scan("2026-12-19T08:00:00Z"), scan("2026-12-20T08:00:00Z", "failed")])
    assert run_cli(tmp_path, "--require-fresh") == 1
    assert "REFUSING TO PUBLISH" in capsys.readouterr().err
    assert not (tmp_path / "out").exists()                      # nothing was written


def test_cli_refuses_unknown_freshness_only_when_required(tmp_path):
    seed(tmp_path, [])
    assert run_cli(tmp_path, "--require-fresh") == 1
    assert run_cli(tmp_path) == 0                                # a local build without the flag still works
    assert json.loads((tmp_path / "out" / "summary.json").read_text())["freshness"]["status"] == "unknown"


# ------------------------------------------------------------------ companies

def test_company_last_verified_comes_from_the_scan_log():
    s1 = scan("2026-12-19T08:00:00Z", companies={"lever:acme": {"ok": True, "fetched": 4}, "lever:other": {"ok": True, "fetched": 1}})
    s2 = scan("2026-12-20T08:00:00Z", "partial", {"lever:acme": {"ok": True, "fetched": 4}, "lever:other": {"ok": False, "error": "x"}})
    c = {x["id"]: x for x in build_companies(sample_state(), [s1, s2], NOW)["companies"]}
    assert c["lever:acme"]["last_verified_at"] == "2026-12-20T08:00:00Z"
    assert c["lever:other"]["last_verified_at"] == "2026-12-19T08:00:00Z"      # failed on the 20th: keep the older proof


def test_company_with_no_scan_history_has_null_verification_and_names_are_plain():
    c = {x["id"]: x for x in build_companies(sample_state(), [], NOW)["companies"]}
    assert c["lever:acme"]["last_verified_at"] is None
    assert c["lever:acme"]["name"] == "Acme" and c["lever:acme"]["initials"] == "AC"
    assert c["lever:acme"]["ranked"] is True and c["lever:acme"]["open_jobs"] == 5      # 5 open jobs meets the threshold
    assert c["lever:other"]["ranked"] is False


def test_company_in_scan_but_with_no_open_jobs_is_listed_with_nulls():
    sc = scan("2026-12-20T08:00:00Z", companies={"ashby:empty": {"ok": True, "fetched": 0}})
    c = {x["id"]: x for x in build_companies(sample_state(), [sc], NOW)["companies"]}
    assert c["ashby:empty"]["open_jobs"] == 0 and c["ashby:empty"]["median_age_days"] is None


def test_initials():
    assert initials("Pure Storage") == "PS" and initials("Databricks") == "DA" and initials("") == "?"


# ------------------------------------------------------------------ trends: real history only

def row(date, new, gone=0, back=0, open_=100, status=None):
    r = {"date": date, "new": new, "gone": gone, "back": back, "open": open_, "failed": 0, "companies": 49}
    if status:
        r["status"] = status
    return r


def test_no_history_means_an_honest_empty_series():
    t = build_trends([], NOW)
    assert t["status"] == "insufficient_history" and t["days"] == [] and t["observed_days"] == 0
    validate("trends", t)


def test_first_scan_is_a_baseline_not_new_jobs():
    t = build_trends([row("2026-12-22", 1081, open_=1081), row("2026-12-23", 10, 18, open_=1073)], NOW)
    first, second = t["days"]
    assert first["baseline_jobs"] == 1081 and first["new"] == 0 and t["baseline_date"] == "2026-12-22"
    assert second["new"] == 10 and second["gone"] == 18 and second["baseline_jobs"] is None


def test_several_scans_on_one_day_are_combined_and_the_last_open_count_wins():
    hist = [row("2026-12-22", 1081, open_=1081), row("2026-12-23", 10, 18, open_=1073),
            row("2026-12-23", 2, 4, open_=1071), row("2026-12-23", 1, 4, open_=1068)]
    day = build_trends(hist, NOW)["days"][1]
    assert (day["new"], day["gone"], day["open"], day["scans"]) == (13, 26, 1068, 3)


def test_failed_scans_are_skipped_and_old_rows_without_status_count():
    hist = [row("2026-12-22", 50, open_=50), row("2026-12-23", 0, status="failed"), row("2026-12-24", 3, open_=53, status="success")]
    t = build_trends(hist, NOW)
    assert [d["date"] for d in t["days"]] == ["2026-12-22", "2026-12-24"]


def test_trends_are_ok_only_after_enough_days():
    hist = [row(f"2026-12-{d:02d}", 5, open_=100 + d) for d in range(10, 17)]
    assert build_trends(hist[:6], NOW)["status"] == "insufficient_history"
    t = build_trends(hist, NOW)
    assert t["status"] == "ok" and t["observed_days"] == 7 and t["note"] == ""


# ------------------------------------------------------------------ backward compatibility

def test_the_existing_dashboard_summary_is_unchanged():
    legacy = legacy_build(sample_state(), [], "2026-12-20")
    assert {"generated", "totals", "league", "top_jobs", "fresh_jobs", "dots", "history"} <= set(legacy)
    assert legacy["generated"] == "2026-12-20"
    assert {"open_jobs", "median_age_days", "high_risk", "early_career_open"} <= set(legacy["totals"])


def test_a_lone_duplicate_on_an_old_job_stays_old_in_the_export():
    state = state_of(job("1", title="Same Role", published="2026-01-01T00:00:00Z"),
                     job("2", title="Same Role", published="2026-01-01T00:00:00Z"))
    jobs = build_jobs(state, NOW)["jobs"]
    assert {j["label"] for j in jobs} == {"old"} and {j["assessment"]["risk_level"] for j in jobs} == {"high"}
    validate("jobs", {"schema_version": 1, "generated_at": NOW, "jobs": jobs})


# ------------------------------------------------------------------ data quality (additive summary field)

def test_data_quality_counts_checked_failed_and_never_verified_companies():
    scans = [scan("2026-12-18T08:00:00Z", companies={"lever:acme": {"ok": True, "fetched": 3}, "lever:other": {"ok": True, "fetched": 1}}),
             scan("2026-12-20T08:00:00Z", status="partial", companies={"lever:acme": {"ok": True, "fetched": 3}, "lever:other": {"ok": False, "error": "x"}, "lever:new": {"ok": False, "error": "y"}})]
    dq = build_summary(sample_state(), scans, NOW)["data_quality"]
    assert dq["companies"] == {"tracked": 3, "checked_in_latest_scan": 1, "failed_in_latest_scan": 2,
                               "failed_ids": ["lever:new", "lever:other"], "never_verified": 1}
    assert dq["latest_scan_status"] == "partial" and dq["scans_logged"] == 2


def test_last_complete_and_last_usable_scan_are_different_when_the_latest_was_partial():
    scans = [scan("2026-12-18T08:00:00Z"),
             scan("2026-12-20T08:00:00Z", status="partial", companies={"lever:acme": {"ok": True, "fetched": 1}, "lever:other": {"ok": False, "error": "x"}})]
    dq = build_summary(sample_state(), scans, NOW)["data_quality"]
    assert dq["last_complete_scan"]["scan_id"] == "2026-12-18T08:00:00Z"
    assert dq["last_usable_scan"]["scan_id"] == "2026-12-20T08:00:00Z"


def test_a_failed_latest_scan_has_no_usable_newer_data():
    scans = [scan("2026-12-18T08:00:00Z"), scan("2026-12-20T08:00:00Z", status="failed", companies={"lever:acme": {"ok": False, "error": "x"}})]
    dq = build_summary(sample_state(), scans, NOW)["data_quality"]
    assert dq["latest_scan_status"] == "failed" and dq["last_usable_scan"]["scan_id"] == "2026-12-18T08:00:00Z"
    assert dq["companies"]["checked_in_latest_scan"] == 0


def test_observation_history_only_counts_roles_we_have_watched_for_seven_days():
    old = job("1", published="2026-01-01T00:00:00Z"); old["first_seen"] = "2026-12-01"
    fresh = job("2", published="2026-01-01T00:00:00Z"); fresh["first_seen"] = "2026-12-18"
    scans = [scan("2026-12-01T08:00:00Z")]
    obs = build_summary(state_of(old, fresh), scans, NOW)["data_quality"]["observation"]
    assert obs["min_history_days"] == 7 and obs["jobs_total"] == 2 and obs["jobs_observed_long_enough"] == 1
    assert obs["first_scan_at"] == "2026-12-01T08:00:00Z" and obs["observed_days"] == 19


def test_data_quality_with_no_scans_is_empty_but_valid():
    s = build_summary(sample_state(), [], NOW)
    dq = s["data_quality"]
    assert dq["scans_logged"] == 0 and dq["companies"]["tracked"] == 0 and dq["last_complete_scan"] is None
    validate("summary", s)


def test_data_quality_is_optional_so_older_summaries_still_validate():
    s = build_summary(sample_state(), GOOD_SCANS, NOW)
    s.pop("data_quality")
    validate("summary", s)


def test_data_quality_is_validated_against_the_schema():
    s = build_summary(sample_state(), GOOD_SCANS, NOW)
    validate("summary", s)
    s["data_quality"]["observation"]["jobs_total"] = -1
    with pytest.raises(ExportError):
        validate("summary", s)
