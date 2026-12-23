"""Browser tests for the frontend in web/. Skipped automatically when Playwright is not installed
(the daily workflow does not install it). Run locally with: python -m pytest tests/e2e -q"""
import copy
import importlib.util
import json
import threading
from contextlib import contextmanager
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

pw = pytest.importorskip("playwright.sync_api")

from ghostjobs.export import write_all          # noqa: E402
from tests.test_export import exports, job, sample_state, state_of   # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("serve_web", ROOT / "scripts" / "serve_web.py")
serve_web = importlib.util.module_from_spec(spec)
spec.loader.exec_module(serve_web)


@contextmanager
def serving(payloads, tmp):
    data = Path(tmp) / "data"
    write_all(payloads, data)

    class H(serve_web.Handler):
        data_dir = data.resolve()

        def log_message(self, *a):
            pass

    srv = ThreadingHTTPServer(("127.0.0.1", 0), partial(H, directory=str(ROOT / "web")))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{srv.server_address[1]}/"
    finally:
        srv.shutdown()
        srv.server_close()


@pytest.fixture(scope="session")
def browser():
    with pw.sync_playwright() as p:
        try:
            b = p.chromium.launch()
        except Exception as e:          # browsers not downloaded
            pytest.skip(f"Chromium not available: {e}")
        yield b
        b.close()


def bigger_state():
    jobs = [job(str(i), title=f"Engineer {i}", published="2026-01-01T00:00:00Z") for i in range(8)]
    jobs.append(job("9", title="Talent community", published="2026-01-01T00:00:00Z"))
    jobs.append(job("10", title="Fresh Grad Analyst", published="2026-12-15T00:00:00Z"))
    return state_of(*jobs)


@pytest.fixture()
def site(browser, tmp_path):
    errors = []
    with serving(exports(bigger_state()), tmp_path) as url:
        page = browser.new_page(viewport={"width": 1366, "height": 900})
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.goto(url)
        page.wait_for_selector("h1")
        yield page, url, errors
        page.close()
    assert errors == [], errors


def test_overview_shows_the_tagline_freshness_and_real_totals(site):
    page, _, _ = site
    assert page.locator("h1").first.inner_text() == "See beyond the job listing."
    assert "Data is current" in page.locator(".notice").first.inner_text()
    assert page.locator(".stat .v").first.inner_text() == "10"        # open roles in the fixture


def test_trends_show_an_honest_empty_state_without_history(site):
    page, _, _ = site
    assert "Not enough history for trends yet" in page.inner_text("#view")


def test_clicking_a_company_keeps_the_list_and_shows_detail(site):
    page, _, _ = site
    page.click('.nav-links a[data-path="/companies"]')
    page.click('button[role="option"]:has-text("Acme")')
    page.wait_for_selector(".explorer-detail h1")
    assert page.locator(".explorer-detail h1").inner_text() == "Acme"
    assert page.locator('button[role="option"]').count() >= 1          # list still there
    assert page.locator('button[role="option"][aria-selected="true"]').count() == 1


def test_label_filter_updates_results_and_the_url(site):
    page, _, _ = site
    page.click('.nav-links a[data-path="/jobs"]')
    page.wait_for_selector(".count")
    page.select_option('select[aria-label="Any label"]', "may_not_be_hiring")
    page.wait_for_function("document.querySelector('.count').textContent.startsWith('1 of')")
    assert "label=may_not_be_hiring" in page.url
    assert page.locator(".jobrow").count() == 1


def test_job_drawer_opens_explains_and_closes_with_escape(site):
    page, _, _ = site
    page.goto(page.url.split("#")[0] + "#/jobs?label=may_not_be_hiring")
    page.click(".jobrow")
    page.wait_for_selector('[role="dialog"] h2')
    text = page.inner_text(".drawer")
    assert "Why this label" in text and "Risk score" in text and "Talent-pool wording" in text
    assert "not the chance that this job is fake" in text
    assert "job=" in page.url
    page.keyboard.press("Escape")
    page.wait_for_selector(".drawer", state="detached")
    assert "job=" not in page.url and "label=may_not_be_hiring" in page.url


def test_command_palette_opens_with_ctrl_k_and_navigates(site):
    page, _, _ = site
    page.keyboard.press("Control+k")
    page.wait_for_selector(".palette input")
    page.fill(".palette input", "acme")
    page.keyboard.press("Enter")
    page.wait_for_selector(".explorer-detail h1")
    assert "/companies/" in page.url


def test_palette_closes_with_escape(site):
    page, _, _ = site
    page.keyboard.press("Control+k")
    page.wait_for_selector(".palette")
    page.keyboard.press("Escape")
    assert page.locator("#palette").is_hidden()


def test_mobile_company_detail_is_full_screen_with_a_back_button(browser, tmp_path):
    with serving(exports(bigger_state()), tmp_path) as url:
        page = browser.new_page(viewport={"width": 390, "height": 800})
        page.goto(url + "#/companies")
        page.wait_for_selector('button[role="option"]')
        assert page.locator(".back-btn").is_hidden() and page.locator(".explorer-detail").is_hidden()
        page.click('button[role="option"]:has-text("Acme")')
        page.wait_for_selector(".explorer-detail h1")
        assert page.locator(".explorer-detail").is_visible() and page.locator(".back-btn").is_visible()
        page.click(".back-btn")
        page.wait_for_selector('button[role="option"]')
        assert page.locator(".explorer-detail").is_hidden()
        overflow = page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
        assert overflow <= 0
        page.close()


def test_stale_data_is_announced_not_hidden(browser, tmp_path):
    payloads = copy.deepcopy(exports(bigger_state()))
    payloads["summary"]["freshness"].update(status="stale", reason="The latest scan failed.")
    with serving(payloads, tmp_path) as url:
        page = browser.new_page()
        page.goto(url)
        page.wait_for_selector(".notice")
        assert "Data is out of date" in page.inner_text(".notice") and "latest scan failed" in page.inner_text(".notice")
        page.close()


def test_hostile_titles_are_shown_as_text_and_never_executed(browser, tmp_path):
    payloads = copy.deepcopy(exports(bigger_state()))
    evil = '<img src=x onerror="window.__pwned=1"><script>window.__pwned=1</script>'
    payloads["jobs"]["jobs"][0]["title"] = evil
    payloads["jobs"]["jobs"][0]["company"] = evil
    with serving(payloads, tmp_path) as url:
        page = browser.new_page()
        page.goto(url + "#/jobs")
        page.wait_for_selector(".jobrow")
        assert page.evaluate("window.__pwned") is None
        assert page.locator(".jobrow img").count() == 0
        assert evil in page.inner_text("#view")
        page.close()


def test_a_missing_data_file_shows_an_error_and_no_numbers(browser, tmp_path):
    payloads = exports(bigger_state())
    with serving(payloads, tmp_path) as url:
        (Path(tmp_path) / "data" / "jobs.json").write_text("not json")
        page = browser.new_page()
        page.goto(url)
        page.wait_for_selector(".notice")
        assert "could not be loaded" in page.inner_text("#view") and page.locator(".stat").count() == 0
        page.close()
