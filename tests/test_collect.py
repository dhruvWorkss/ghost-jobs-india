import json

from ghostjobs.collect import run
from ghostjobs.model import Job
from ghostjobs.providers import FetchError

COMPANIES = [{"source": "lever", "token": "acme"}, {"source": "ashby", "token": "beta"}]


def fake_fetch(source, token):
    if token == "beta":
        raise FetchError("boom")
    return [Job("lever", "acme", "1", "SDE", ("Pune",), "", "2026-12-01T00:00:00Z", "")]


def test_run_writes_state_history_and_failures(tmp_path):
    row = run(COMPANIES, tmp_path, "2026-12-20", pause=0, fetch=fake_fetch)
    assert row["new"] == 1 and row["failed"] == 1 and row["open"] == 1
    assert (tmp_path / "jobs.jsonl").read_text().count("\n") == 1
    assert json.loads((tmp_path / "failed.json").read_text())[0]["company"] == "ashby:beta"
    run(COMPANIES, tmp_path, "2026-12-21", pause=0, fetch=fake_fetch)
    assert (tmp_path / "history.jsonl").read_text().count("\n") == 2   # one line per day
