from ghostjobs.model import is_early_career, is_india, to_utc_iso


def test_utc_conversion_from_offset_and_millis():
    assert to_utc_iso("2026-12-15T11:14:49-05:00") == "2026-12-15T16:14:49Z"
    assert to_utc_iso("2024-03-04T14:29:08.532+00:00") == "2024-03-04T14:29:08Z"
    assert to_utc_iso(1795675777902) == "2026-11-26T06:49:37Z"
    assert to_utc_iso(None) is None and to_utc_iso("") is None


def test_india_detection():
    assert is_india(["Bengaluru, Karnataka, India"])
    assert is_india(["Remote - India"])
    assert is_india(["Gurgaon"])
    assert not is_india(["Indiana, United States"])      # "India" inside "Indiana" must not match
    assert not is_india(["London, UK", "Remote"])
    assert is_india(["London, UK", "Pune"])              # any of several locations


def test_early_career_titles():
    assert is_early_career("Software Engineer I")
    assert is_early_career("Associate Software Engineer")
    assert is_early_career("Data Analyst Intern")
    assert not is_early_career("Senior Software Engineer")
    assert not is_early_career("Associate Director, Engineering")
    assert not is_early_career("Staff Engineer")
