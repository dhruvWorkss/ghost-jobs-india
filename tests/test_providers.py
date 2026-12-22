from ghostjobs.providers import parse_ashby, parse_greenhouse, parse_lever


def test_greenhouse():
    data = {"jobs": [{"id": 1, "title": "Backend Engineer", "location": {"name": "Bengaluru"},
                      "first_published": "2026-12-15T11:14:49-05:00", "absolute_url": "https://x/1"}]}
    (job,) = parse_greenhouse("acme", data)
    assert (job.key, job.locations, job.published_at) == ("greenhouse:acme:1", ("Bengaluru",), "2026-12-15T16:14:49Z")


def test_lever_dedupes_locations_and_reads_created_at():
    data = [{"id": "abc", "text": "SDE", "createdAt": 1795675777902, "hostedUrl": "https://x/abc",
             "categories": {"department": "Eng", "allLocations": ["Pune", "Pune", "Remote"]}}]
    (job,) = parse_lever("acme", data)
    assert job.locations == ("Pune", "Remote") and job.department == "Eng" and job.published_at.startswith("2026-11-26")


def test_ashby_skips_unlisted_and_merges_secondary_locations():
    data = {"jobs": [
        {"id": "1", "title": "ML Engineer", "location": "Remote", "secondaryLocations": [{"location": "India"}],
         "publishedAt": "2026-01-02T00:00:00.000+00:00", "jobUrl": "https://x/1", "isListed": True},
        {"id": "2", "title": "Hidden", "location": "Remote", "isListed": False},
    ]}
    jobs = parse_ashby("acme", data)
    assert [j.job_id for j in jobs] == ["1"] and jobs[0].locations == ("Remote", "India")
