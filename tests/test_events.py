import json

import pytest

from ghostjobs import events as ev
from ghostjobs import state as st
from ghostjobs.collect import run
from ghostjobs.export import build_all, validate
from ghostjobs.export.build import baseline_date, build_companies, build_events
from ghostjobs.model import Job
from ghostjobs.providers import FetchError

from tests.test_export import job as export_job
from tests.test_export import scan

C = "lever:acme"


def j(job_id, title="Backend Engineer", loc=("Pune",), published="2026-10-01T00:00:00Z"):
    return Job("lever", "acme", job_id, title, loc, "Eng", published, "https://x")


def collect(state, results, today):
    log = []
    counts = st.update(state, results, today, emit=lambda t, k, d: log.append((t, k, d)))
    return counts, log


def types(log):
    return [t for t, _, _ in log]


# ------------------------------------------------------------------ events from the state machine

def test_new_job_emits_first_seen():
    _, log = collect({}, {C: [j("1")]}, "2026-12-01")
    assert types(log) == ["first_seen"] and log[0][1] == "lever:acme:1"


def test_unchanged_job_emits_nothing():
    s = {}
    collect(s, {C: [j("1")]}, "2026-12-01")
    _, log = collect(s, {C: [j("1")]}, "2026-12-02")
    assert log == []


def test_title_and_location_changes_are_recorded_with_old_and_new_values():
    s = {}
    collect(s, {C: [j("1")]}, "2026-12-01")
    _, log = collect(s, {C: [j("1", title="Senior Backend Engineer", loc=("Pune", "Remote - India"))]}, "2026-12-02")
    assert types(log) == ["title_changed", "locations_changed"]
    assert log[0][2] == {"from": "Backend Engineer", "to": "Senior Backend Engineer"}
    assert log[1][2] == {"from": ["Pune"], "to": ["Pune", "Remote - India"]}
    assert s["lever:acme:1"]["title"] == "Senior Backend Engineer"


def test_location_order_alone_is_not_a_change():
    s = {}
    collect(s, {C: [j("1", loc=("Pune", "Remote - India"))]}, "2026-12-01")
    _, log = collect(s, {C: [j("1", loc=("Remote - India", "Pune"))]}, "2026-12-02")
    assert log == []


def test_job_that_disappears_is_unavailable_never_filled():
    s = {}
    collect(s, {C: [j("1"), j("2")]}, "2026-12-01")
    _, log = collect(s, {C: [j("1")]}, "2026-12-02")
    assert types(log) == ["unavailable_at_source"] and log[0][1] == "lever:acme:2" and log[0][2]["last_seen"] == "2026-12-01"
    assert "filled" not in json.dumps(log).lower()


def test_failed_fetch_emits_no_events():
    s = {}
    collect(s, {C: [j("1")]}, "2026-12-01")
    counts, log = collect(s, {C: None}, "2026-12-02")
    assert log == [] and counts["failed"] == 1


def test_job_that_comes_back_emits_reappeared():
    s = {}
    collect(s, {C: [j("1")]}, "2026-12-01")
    collect(s, {C: []}, "2026-12-02")
    _, log = collect(s, {C: [j("1")]}, "2026-12-03")
    assert types(log) == ["reappeared"] and log[0][2] == {"was_unavailable_since": "2026-12-02"}


def test_newer_identical_posting_after_a_closed_one_emits_reposted():
    s = {}
    collect(s, {C: [j("1", published="2026-10-01T00:00:00Z")]}, "2026-12-01")
    collect(s, {C: []}, "2026-12-02")
    _, log = collect(s, {C: [j("2", published="2026-12-03T00:00:00Z")]}, "2026-12-03")
    assert types(log) == ["first_seen", "reposted"]
    assert log[1][2] == {"earlier_job_id": "lever:acme:1", "earlier_closed_on": "2026-12-02", "earlier_postings": 1}


def test_older_posting_appearing_later_is_not_a_repost():
    s = {}
    collect(s, {C: [j("1", published="2026-11-01T00:00:00Z")]}, "2026-12-01")
    collect(s, {C: []}, "2026-12-02")
    _, log = collect(s, {C: [j("2", published="2026-09-01T00:00:00Z")]}, "2026-12-03")
    assert types(log) == ["first_seen"]


def test_event_records_reject_unknown_types():
    with pytest.raises(AssertionError):
        ev.make("filled", "k", "2026-12-01", "2026-12-01T00:00:00Z", "s")


# ------------------------------------------------------------------ the log on disk, written by the collector

def fetcher(batches):
    it = iter(batches)

    def fetch(source, token):
        r = next(it)
        if r is None:
            raise FetchError("down")
        return r
    return fetch


def test_first_scan_events_are_baseline_and_later_ones_are_not(tmp_path):
    comp = [{"source": "lever", "token": "acme"}]
    run(comp, tmp_path, "2026-12-01", pause=0, fetch=fetcher([[j("1")]]), now=lambda: "2026-12-01T02:00:00Z")
    run(comp, tmp_path, "2026-12-02", pause=0, fetch=fetcher([[j("1"), j("2")]]), now=lambda: "2026-12-02T02:00:00Z")
    log = ev.load(tmp_path / "job_events.jsonl")
    assert [(e["type"], e["baseline"], e["date"]) for e in log] == [("first_seen", True, "2026-12-01"), ("first_seen", False, "2026-12-02")]
    assert log[1]["scan_id"] == "2026-12-02T02:00:00Z" and log[1]["job_id"] == "lever:acme:2"


def test_a_failed_scan_writes_no_events(tmp_path):
    comp = [{"source": "lever", "token": "acme"}]
    run(comp, tmp_path, "2026-12-01", pause=0, fetch=fetcher([[j("1")]]), now=lambda: "2026-12-01T02:00:00Z")
    run(comp, tmp_path, "2026-12-02", pause=0, fetch=fetcher([None]), now=lambda: "2026-12-02T02:00:00Z")
    assert len(ev.load(tmp_path / "job_events.jsonl")) == 1


def test_missing_event_log_loads_as_empty(tmp_path):
    assert ev.load(tmp_path / "nope.jsonl") == []


# ------------------------------------------------------------------ the events export

NOW = "2026-12-20T09:00:00Z"


def event(type_, job_id, date, baseline=False, detail=None):
    return ev.make(type_, job_id, date, f"{date}T02:00:00Z", f"{date}T02:00:00Z", detail, baseline)


def test_baseline_events_are_never_exported_and_old_ones_age_out():
    state = {}
    log = [event("first_seen", "a", "2026-12-01", baseline=True),
           event("first_seen", "b", "2026-12-18"),
           event("title_changed", "b", "2026-12-19", detail={"from": "x", "to": "y"}),
           event("first_seen", "c", "2026-06-01")]                    # outside the 90-day window
    out = build_events(state, log, NOW)
    assert [(e["job_id"], e["type"]) for e in out["events"]] == [("b", "title_changed"), ("b", "first_seen")]
    validate("events", out)


def test_unavailable_listings_are_exported_with_a_neutral_status():
    state = {"lever:acme:5": {**export_job("5", published="2026-10-01T00:00:00Z", gone="2026-12-15"),
                              "first_seen": "2026-11-20", "last_seen": "2026-12-14"},
             "lever:acme:6": {**export_job("6", published="2026-10-01T00:00:00Z", gone="2026-10-01"),
                              "first_seen": "2026-09-01", "last_seen": "2026-09-30"}}      # outside 30 days
    out = build_events(state, [], NOW)
    assert [u["id"] for u in out["unavailable"]] == ["lever:acme:5"]
    u = out["unavailable"][0]
    assert u["source_status"] == "unavailable_at_source" and u["unavailable_since"] == "2026-12-15" and u["listed_days"] == 75
    assert "filled" not in json.dumps(out).lower()
    validate("events", out)


def test_empty_history_gives_an_empty_but_valid_export():
    out = build_events({}, [], NOW)
    assert out["events"] == [] and out["unavailable"] == []
    validate("events", out)


# ------------------------------------------------------------------ company analytics: never invent a baseline

def test_baseline_date_is_the_first_non_failed_scan():
    hist = [{"date": "2026-12-02", "status": "success"}, {"date": "2026-12-01", "status": "failed"},
            {"date": "2026-12-03", "status": "success"}]
    assert baseline_date(hist) == "2026-12-02" and baseline_date([]) is None


def test_new_in_last_7_days_excludes_the_starting_inventory_and_is_null_without_one():
    state = {r["key"]: r for r in [
        {**export_job("1"), "first_seen": "2026-12-01"},      # baseline day
        {**export_job("2"), "first_seen": "2026-12-18"},      # new, within 7 days
        {**export_job("3"), "first_seen": "2026-12-05"}]}     # new but older than 7 days
    from ghostjobs.export.build import build_jobs
    jobs = build_jobs(state, NOW)["jobs"]
    scans = [scan("2026-12-20T08:00:00Z")]
    acme = build_companies(state, scans, NOW, jobs, "2026-12-01")["companies"][0]
    assert acme["new_observed_last_7_days"] == 1
    unknown = build_companies(state, scans, NOW, jobs, None)["companies"][0]
    assert unknown["new_observed_last_7_days"] is None


def test_company_counts_reposted_jobs_and_recent_unavailable():
    earlier = {**export_job("0", title="Same Role", published="2026-10-01T00:00:00Z", gone="2026-12-10")}
    newer = {**export_job("1", title="Same Role", published="2026-12-12T00:00:00Z")}
    state = {earlier["key"]: earlier, newer["key"]: newer}
    from ghostjobs.export.build import build_jobs
    jobs = build_jobs(state, NOW)["jobs"]
    acme = build_companies(state, [scan("2026-12-20T08:00:00Z")], NOW, jobs, "2026-12-01")["companies"][0]
    assert acme["reposted_jobs"] == 1 and acme["unavailable_last_30_days"] == 1


def test_build_all_includes_the_events_file_and_validates():
    out = build_all({}, [], [scan("2026-12-20T08:00:00Z")], NOW, [])
    assert set(out) == {"summary", "companies", "jobs", "trends", "events"}
    for name, payload in out.items():
        validate(name, payload)
