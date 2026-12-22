from ghostjobs import state as st
from ghostjobs.model import Job


def job(job_id, title="Backend Engineer", loc=("Bengaluru",)):
    return Job("lever", "acme", job_id, title, loc, "Eng", "2026-10-01T00:00:00Z", "https://x")


C = "lever:acme"


def test_new_job_is_recorded_with_first_seen():
    s = {}
    counts = st.update(s, {C: [job("1")]}, "2026-12-01")
    assert counts["new"] == 1
    assert s["lever:acme:1"]["first_seen"] == "2026-12-01" and s["lever:acme:1"]["gone_on"] is None


def test_non_india_jobs_are_ignored():
    s = {}
    st.update(s, {C: [job("1", loc=("London",))]}, "2026-12-01")
    assert s == {}


def test_job_missing_after_successful_fetch_is_marked_gone():
    s = {}
    st.update(s, {C: [job("1"), job("2")]}, "2026-12-01")
    counts = st.update(s, {C: [job("1")]}, "2026-12-02")
    assert counts["gone"] == 1 and s["lever:acme:2"]["gone_on"] == "2026-12-02"
    assert s["lever:acme:1"]["last_seen"] == "2026-12-02"


def test_failed_fetch_never_marks_jobs_gone():
    s = {}
    st.update(s, {C: [job("1")]}, "2026-12-01")
    counts = st.update(s, {C: None}, "2026-12-02")
    assert counts == {"new": 0, "gone": 0, "back": 0, "failed": 1}
    assert s["lever:acme:1"]["gone_on"] is None and s["lever:acme:1"]["last_seen"] == "2026-12-01"


def test_job_that_comes_back_is_counted_as_reappeared():
    s = {}
    st.update(s, {C: [job("1")]}, "2026-12-01")
    st.update(s, {C: []}, "2026-12-02")
    counts = st.update(s, {C: [job("1")]}, "2026-12-03")
    assert counts["back"] == 1 and s["lever:acme:1"]["reappeared"] == 1 and s["lever:acme:1"]["gone_on"] is None


def test_other_companies_are_not_affected_by_one_companys_fetch():
    s = {}
    other = Job("greenhouse", "beta", "9", "SDE", ("Pune",), "", None, "")
    st.update(s, {C: [job("1")], "greenhouse:beta": [other]}, "2026-12-01")
    st.update(s, {C: [job("1")], "greenhouse:beta": None}, "2026-12-02")
    assert s["greenhouse:beta:9"]["gone_on"] is None


def test_save_and_load_roundtrip_is_sorted(tmp_path):
    s = {}
    st.update(s, {C: [job("2"), job("1")]}, "2026-12-01")
    p = tmp_path / "jobs.jsonl"
    st.save(p, s)
    assert [l.split('"key": "')[1].split('"')[0] for l in p.read_text().splitlines()] == ["lever:acme:1", "lever:acme:2"]
    assert st.load(p) == s
