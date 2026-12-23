import json

from ghostjobs import scans
from ghostjobs.collect import run
from ghostjobs.model import Job
from ghostjobs.providers import FetchError

TWO = [{"source": "lever", "token": "acme"}, {"source": "ashby", "token": "beta"}]


def job(i=1):
    return Job("lever", "acme", str(i), "SDE", ("Pune",), "", "2026-12-01T00:00:00Z", "")


def clock(*times):
    it = iter(times)
    return lambda: next(it)


def test_classify_success_partial_failed():
    assert scans.classify(49, 49) == "success"
    assert scans.classify(49, 48) == "partial"
    assert scans.classify(49, 0) == "failed"
    assert scans.classify(0, 0) == "failed"          # nothing to scan is not a success


def test_all_ok_is_a_success_scan(tmp_path):
    run(TWO, tmp_path, "2026-12-20", pause=0, fetch=lambda s, t: [job()] if t == "acme" else [],
        now=clock("2026-12-20T08:00:00Z", "2026-12-20T08:01:10Z"))
    (rec,) = scans.load(tmp_path / "scans.jsonl")
    assert rec["status"] == "success" and rec["companies_ok"] == 2 and rec["companies_failed"] == 0
    assert rec["started_at"] == "2026-12-20T08:00:00Z" and rec["finished_at"] == "2026-12-20T08:01:10Z"
    assert rec["companies"]["lever:acme"] == {"ok": True, "fetched": 1}
    assert rec["schema_version"] == scans.SCHEMA_VERSION and rec["open"] == 1 and rec["new"] == 1


def test_one_failure_is_a_partial_scan_and_keeps_that_companys_jobs(tmp_path):
    def day1(s, t):
        return [job()] if t == "acme" else [Job("ashby", "beta", "9", "QA", ("Pune",), "", None, "")]

    run(TWO, tmp_path, "2026-12-20", pause=0, fetch=day1, now=clock("2026-12-20T08:00:00Z", "2026-12-20T08:01:00Z"))

    def day2(s, t):
        if t == "beta":
            raise FetchError("boom")
        return [job()]

    row = run(TWO, tmp_path, "2026-12-21", pause=0, fetch=day2, now=clock("2026-12-21T08:00:00Z", "2026-12-21T08:01:00Z"))
    first, second = scans.load(tmp_path / "scans.jsonl")
    assert second["status"] == "partial" and row["status"] == "partial"
    assert second["companies"]["ashby:beta"]["ok"] is False and "boom" in second["companies"]["ashby:beta"]["error"]
    state = [json.loads(l) for l in (tmp_path / "jobs.jsonl").read_text().splitlines()]
    assert all(r["gone_on"] is None for r in state)            # the failed company was NOT marked closed


def test_total_failure_is_a_failed_scan_and_changes_no_jobs(tmp_path):
    run(TWO[:1], tmp_path, "2026-12-20", pause=0, fetch=lambda s, t: [job()],
        now=clock("2026-12-20T08:00:00Z", "2026-12-20T08:01:00Z"))
    before = (tmp_path / "jobs.jsonl").read_text()

    def down(s, t):
        raise FetchError("network down")

    row = run(TWO, tmp_path, "2026-12-21", pause=0, fetch=down, now=clock("2026-12-21T08:00:00Z", "2026-12-21T08:00:30Z"))
    assert row["status"] == "failed" and row["gone"] == 0 and row["open"] == 1
    assert (tmp_path / "jobs.jsonl").read_text() == before     # state untouched
    assert scans.load(tmp_path / "scans.jsonl")[-1]["status"] == "failed"


def test_one_scan_record_per_run_and_history_still_written(tmp_path):
    t = (f"2026-12-2{d}T0{h}:00:00Z" for d in (0, 1) for h in (8, 9))
    clk = lambda it=iter(list(t)): next(it)
    for day in ("2026-12-20", "2026-12-21"):
        run(TWO[:1], tmp_path, day, pause=0, fetch=lambda s, t: [job()], now=clk)
    assert len(scans.load(tmp_path / "scans.jsonl")) == 2
    history = [json.loads(l) for l in (tmp_path / "history.jsonl").read_text().splitlines()]
    assert len(history) == 2 and all(h["status"] == "success" for h in history)
    assert (tmp_path / "failed.json").exists()                  # older outputs keep working


def test_load_returns_oldest_first_and_handles_a_missing_file(tmp_path):
    assert scans.load(tmp_path / "nope.jsonl") == []
    for ts in ("2026-12-21T08:00:00Z", "2026-12-20T08:00:00Z"):
        scans.append(tmp_path / "s.jsonl", scans.make_record(ts, ts, ts[:10], {"lever:a": {"ok": True, "fetched": 0}},
                                                             {"new": 0, "gone": 0, "back": 0}, 0))
    assert [r["started_at"][:10] for r in scans.load(tmp_path / "s.jsonl")] == ["2026-12-20", "2026-12-21"]
