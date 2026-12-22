"""Fetch public job-board APIs (Greenhouse, Lever, Ashby) and normalize them to `Job`.

Each `parse_*` function is pure (JSON in, jobs out) so it can be tested without the network.
"""
import json
import time
import urllib.error
import urllib.request

from .model import Job, to_utc_iso

# A generic client name: no personal details are sent to the job boards.
USER_AGENT = "job-board-research-client/0.1"
URLS = {
    "greenhouse": "https://boards-api.greenhouse.io/v1/boards/{token}/jobs",
    "lever": "https://api.lever.co/v0/postings/{token}?mode=json",
    "ashby": "https://api.ashbyhq.com/posting-api/job-board/{token}",
}


class FetchError(Exception):
    pass


def fetch_json(url: str, retries: int = 2, timeout: int = 30):
    last = None
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.load(resp)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                raise FetchError(f"404 {url}") from e   # board does not exist: do not retry
            last = e
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as e:
            last = e
        time.sleep(1.5 * (attempt + 1))
    raise FetchError(f"{url}: {last}")


def parse_greenhouse(token: str, data: dict) -> list[Job]:
    jobs = []
    for j in data.get("jobs", []):
        loc = (j.get("location") or {}).get("name", "")
        jobs.append(Job("greenhouse", token, str(j["id"]), j.get("title", ""), (loc,) if loc else (),
                        "", to_utc_iso(j.get("first_published")), j.get("absolute_url", "")))
    return jobs


def parse_lever(token: str, data: list) -> list[Job]:
    jobs = []
    for j in data:
        cats = j.get("categories") or {}
        locs = tuple(dict.fromkeys(cats.get("allLocations") or ([cats["location"]] if cats.get("location") else [])))
        jobs.append(Job("lever", token, str(j["id"]), j.get("text", ""), locs, cats.get("department") or "",
                        to_utc_iso(j.get("createdAt")), j.get("hostedUrl", "")))
    return jobs


def parse_ashby(token: str, data: dict) -> list[Job]:
    jobs = []
    for j in data.get("jobs", []):
        if j.get("isListed") is False:
            continue
        locs = [j.get("location") or ""] + [s.get("location", "") for s in j.get("secondaryLocations") or []]
        jobs.append(Job("ashby", token, str(j["id"]), j.get("title", ""),
                        tuple(dict.fromkeys(l for l in locs if l)), j.get("department") or "",
                        to_utc_iso(j.get("publishedAt")), j.get("jobUrl", "")))
    return jobs


PARSERS = {"greenhouse": parse_greenhouse, "lever": parse_lever, "ashby": parse_ashby}


def fetch_company(source: str, token: str) -> list[Job]:
    """Download one company's board. Raises FetchError if it cannot be fetched."""
    return PARSERS[source](token, fetch_json(URLS[source].format(token=token)))
