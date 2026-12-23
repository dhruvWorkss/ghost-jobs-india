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
    page.wait_for_function("document.querySelector('.stat .v').textContent === '10'")   # counts up to the real total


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


# ------------------------------------------------------------------ interactivity

def test_radar_plots_every_open_role_and_opens_the_drawer_on_click(site):
    page, _, _ = site
    page.wait_for_selector(".radar-svg .dot", state="attached")
    assert page.locator(".radar-svg .dot").count() == 10                 # one dot per open role in the fixture
    page.locator(".radar-svg .dot").first.dispatch_event("click")
    page.wait_for_selector('[role="dialog"] h2')
    assert "Why this label" in page.inner_text(".drawer")


def test_radar_hover_shows_the_role(site):
    page, _, _ = site
    dot = page.locator(".radar-svg .dot").first
    dot.scroll_into_view_if_needed()
    box = dot.bounding_box()
    page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    page.wait_for_selector(".radar-tip:not([hidden])")
    assert "listed" in page.inner_text(".radar-tip")


def test_focusing_a_label_dims_the_radar_and_updates_the_bar(site):
    page, _, _ = site
    page.click('.legend-btn:has-text("Old")')
    assert page.get_attribute(".radar-svg", "data-focus") == "old"
    assert "Focused on" in page.inner_text(".focusbar") and "See these roles" in page.inner_text(".focusbar")
    page.click('.focusbar button:has-text("Clear focus")')
    assert page.get_attribute(".radar-svg", "data-focus") == ""


def test_save_a_role_persists_across_reload_and_is_listed(site):
    page, url, _ = site
    page.goto(url + "#/jobs?label=may_not_be_hiring")
    page.click(".jobrow")
    page.click('.drawer button:has-text("Save role")')
    assert "Saved" in page.inner_text('.drawer button[aria-pressed="true"]')
    page.keyboard.press("Escape")
    assert page.inner_text("#saved-count") == "1"
    page.goto(url + "#/saved")
    page.reload()
    page.wait_for_selector(".jobrow")
    assert page.locator(".jobrow").count() == 1 and "Talent community" in page.inner_text("#view")
    page.click('.jobrow')
    page.click('.drawer button[aria-pressed="true"]')                      # toggle off
    page.keyboard.press("Escape")
    page.wait_for_selector("text=Nothing saved yet")


def test_compare_two_companies_side_by_side(browser, tmp_path):
    with serving(exports(sample_state()), tmp_path) as url:          # two companies: acme and other
        page = browser.new_page(viewport={"width": 1366, "height": 900})
        page.goto(url + "#/compare?c=lever%3Aacme%2Clever%3Aother")
        page.wait_for_selector("table.compare")
        text = page.inner_text("table.compare")
        assert "Acme" in text and "Other" in text and "Open roles in India" in text
        assert page.locator("table.compare .radar-svg").count() == 2
        page.close()


def test_compare_with_one_company_asks_for_more(site):
    page, url, _ = site
    page.goto(url + "#/compare?c=lever%3Aacme")
    assert "Pick at least two companies" in page.inner_text("#view")


def test_company_page_has_an_age_map(site):
    page, url, _ = site
    page.goto(url + "#/companies/lever%3Aacme")
    page.wait_for_selector(".explorer-detail .radar-svg")
    assert page.locator(".explorer-detail .radar-svg .dot").count() == 10


def test_reduced_motion_shows_everything_immediately(browser, tmp_path):
    with serving(exports(bigger_state()), tmp_path) as url:
        page = browser.new_page(reduced_motion="reduce", viewport={"width": 1366, "height": 900})
        page.goto(url)
        page.wait_for_selector(".stat .v")
        assert page.inner_text(".stat .v") == "10"
        assert page.evaluate("getComputedStyle(document.querySelector('.sr')).opacity") == "1"
        assert page.evaluate("getComputedStyle(document.querySelector('.radar-svg .sweep')).animationName") == "none"
        page.close()


# ------------------------------------------------------------------ design system (phase 1)

def test_inter_is_loaded_and_used_for_text_and_numerals(site):
    page, _, _ = site
    page.evaluate("document.fonts.ready")
    assert page.evaluate("document.fonts.check('16px Inter')") is True
    assert page.evaluate("getComputedStyle(document.body).fontFamily").startswith('Inter')
    assert page.evaluate("getComputedStyle(document.querySelector('.stat .v')).fontVariantNumeric") == "tabular-nums"


def test_one_brand_colour_on_every_page(site):
    """No per-page accents: the active nav indicator, links and focus ring are the same teal everywhere."""
    page, url, _ = site
    seen = set()
    for route in ("#/", "#/companies", "#/jobs", "#/compare", "#/saved", "#/method"):
        page.goto(url + route)
        page.wait_for_selector(".nav-links a[aria-current='page']")
        seen.add(page.evaluate("getComputedStyle(document.querySelector(\".nav-links a[aria-current='page'] svg\")).color"))
        assert page.evaluate("document.body.hasAttribute('data-page')") is False
    assert seen == {"rgb(99, 214, 192)"}


def test_label_chips_use_the_four_label_colours(site):
    page, url, _ = site
    page.goto(url + "#/jobs")
    page.wait_for_selector(".jobrow")
    colours = page.evaluate("""Object.fromEntries(['new','recent','old','may_not_be_hiring'].map(k => {
        const el = document.createElement('span'); el.className = 'chip ' + k; document.body.append(el);
        const c = getComputedStyle(el).color; el.remove(); return [k, c]; }))""")
    assert colours == {"new": "rgb(99, 214, 192)", "recent": "rgb(110, 159, 255)", "old": "rgb(233, 185, 120)", "may_not_be_hiring": "rgb(226, 127, 145)"}


def test_keyboard_focus_shows_a_teal_ring(site):
    page, _, _ = site
    page.keyboard.press("Tab")
    ring = page.evaluate("(() => { const s = getComputedStyle(document.activeElement); return [s.outlineStyle, s.outlineColor, s.outlineWidth]; })()")
    assert ring == ["solid", "rgb(99, 214, 192)", "2px"]


def test_primary_button_is_teal_with_dark_text(site):
    page, _, _ = site
    colours = page.evaluate("(() => { const s = getComputedStyle(document.querySelector('.btn.primary')); return [s.backgroundColor, s.color]; })()")
    assert colours == ["rgb(99, 214, 192)", "rgb(6, 33, 28)"]


def test_companies_have_neutral_monograms_not_arbitrary_colours(site):
    page, url, _ = site
    page.goto(url + "#/companies")
    page.wait_for_selector(".mono-badge")
    assert page.evaluate("[...new Set([...document.querySelectorAll('.mono-badge')].map(e => getComputedStyle(e).color))]") == ["rgb(99, 214, 192)"]


def test_touch_controls_are_at_least_44px_tall(browser, tmp_path):
    with serving(exports(bigger_state()), tmp_path) as url:
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True)
        page = ctx.new_page()
        page.goto(url + "#/jobs")
        page.wait_for_selector(".toolbar select")
        small = page.evaluate("[...document.querySelectorAll('.toolbar select, .toolbar input[type=search], .toolbar .btn')].filter(e => e.offsetParent && e.getBoundingClientRect().height < 43.5).length")
        assert small == 0
        ctx.close()


def test_reduced_motion_zeroes_the_motion_tokens(browser, tmp_path):
    with serving(exports(bigger_state()), tmp_path) as url:
        page = browser.new_page(reduced_motion="reduce")
        page.goto(url)
        page.wait_for_selector("h1")
        assert page.evaluate("getComputedStyle(document.documentElement).getPropertyValue('--t-med').trim()") == "0ms"
        page.close()


def test_style_guide_renders_every_swatch_without_errors(browser, tmp_path):
    with serving(exports(bigger_state()), tmp_path) as url:
        page = browser.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.goto(url + "styleguide.html")
        page.wait_for_selector(".sw")
        assert page.locator(".sw").count() == 5 and page.locator(".chip").count() == 4
        assert errors == []
        page.close()
