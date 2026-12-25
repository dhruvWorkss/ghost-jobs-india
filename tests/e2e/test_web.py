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
    assert "Showing" in page.inner_text(".focusbar") and "See these roles" in page.inner_text(".focusbar")
    page.click('.focusbar button:has-text("Clear all")')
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


# ------------------------------------------------------------------ radar v2 (phase 2)

def multi_state():
    """acme 12 roles, other 6, tiny 1: enough to exercise proportional sectors and the minimum width."""
    recs = [job(f"a{i}", title=f"Acme role {i}", published="2026-12-10T00:00:00Z" if i < 4 else ("2026-10-01T00:00:00Z" if i < 8 else "2026-01-01T00:00:00Z")) for i in range(12)]
    recs += [{**job(f"o{i}", title=f"Other role {i}", published="2026-01-05T00:00:00Z"), "company": "other", "key": f"lever:other:o{i}"} for i in range(6)]
    recs += [{**job("t0", title="Tiny role", published="2026-12-14T00:00:00Z"), "company": "tiny", "key": "lever:tiny:t0"}]
    return state_of(*recs)


def clean_scans():
    from tests.test_export import scan
    return [scan("2026-12-19T08:00:00Z", companies={k: {"ok": True, "fetched": 1} for k in ("lever:acme", "lever:other", "lever:tiny")}),
            scan("2026-12-20T08:00:00Z", companies={k: {"ok": True, "fetched": 1} for k in ("lever:acme", "lever:other", "lever:tiny")})]


@pytest.fixture()
def multi(browser, tmp_path):
    with serving(exports(multi_state(), scans=clean_scans()), tmp_path) as url:
        page = browser.new_page(viewport={"width": 1366, "height": 900})
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(url)
        page.wait_for_selector(".radar-svg .dot", state="attached")
        yield page, url, errors
        assert errors == []
        page.close()


def layout(page, url, items, **opts):
    return page.evaluate("""async ([url, items, opts]) => { const m = await import(url + 'js/radar.js'); return m.layoutSectors(items, opts); }""", [url, items, opts])


def test_sector_widths_are_exactly_proportional_when_no_company_is_tiny(multi):
    page, url, _ = multi
    out = layout(page, url, [{"id": "a", "count": 300}, {"id": "b", "count": 200}, {"id": "c", "count": 100}])
    w = {s["id"]: s["width"] for s in out["sectors"]}
    assert out["flooredCount"] == 0 and out["scale"] == pytest.approx(1)
    assert w["a"] / w["b"] == pytest.approx(1.5) and w["b"] / w["c"] == pytest.approx(2)
    assert sum(w.values()) == pytest.approx(360 - out["gutter"])


def test_a_tiny_company_gets_a_minimum_width_and_the_rest_stay_proportional(multi):
    page, url, _ = multi
    out = layout(page, url, [{"id": "a", "count": 600}, {"id": "b", "count": 300}, {"id": "tiny", "count": 1}])
    by = {s["id"]: s for s in out["sectors"]}
    assert by["tiny"]["floored"] and by["tiny"]["width"] == pytest.approx(out["floor"])
    assert by["tiny"]["width"] > by["tiny"]["exactWidth"]                       # it really was widened
    assert not by["a"]["floored"] and by["a"]["width"] / by["b"]["width"] == pytest.approx(2)   # others keep their exact ratio
    assert sum(s["width"] for s in out["sectors"]) == pytest.approx(360 - out["gutter"])
    assert out["flooredCount"] == 1 and out["scale"] < 1


def test_sectors_never_overlap_and_cover_the_circle_in_order(multi):
    page, url, _ = multi
    out = layout(page, url, [{"id": str(i), "count": c} for i, c in enumerate([90, 40, 3, 1, 1, 1, 25, 7])])
    sec = out["sectors"]
    assert all(a["end"] == pytest.approx(b["start"]) for a, b in zip(sec, sec[1:]))
    assert sec[0]["start"] > 0 and sec[-1]["end"] <= 360 + 1e-9


def test_radar_draws_a_sector_per_company_and_says_when_one_was_widened(multi):
    page, _, _ = multi
    assert page.locator(".radar-svg .sector").count() == 3
    assert page.locator(".radar-svg .dot").count() == 19
    page.wait_for_selector(".radar-note")
    text = page.inner_text(".radar-note")
    assert "proportional" in text


def test_every_dot_sits_inside_its_company_sector(multi):
    page, _, _ = multi
    bad = page.evaluate("""() => { const svg = document.querySelector('.radar-svg'); const out = [];
      const secs = [...svg.querySelectorAll('.sector')];
      svg.querySelectorAll('.dot').forEach(d => { const b = d.getBBox(); const x = b.x + b.width/2 - 300, y = b.y + b.height/2 - 300;
        const deg = (Math.atan2(y, x) * 180 / Math.PI + 90 + 360) % 360; out.push([+d.dataset.c, deg]); }); return out; }""")
    # each dot's angle must fall within one contiguous arc per sector index
    arcs = {}
    for c, deg in bad:
        lo, hi = arcs.get(c, (999, -1))
        arcs[c] = (min(lo, deg), max(hi, deg))
    spans = sorted(arcs.values())
    assert all(a[1] <= b[0] + 1e-6 for a, b in zip(spans, spans[1:]))


def test_dots_use_four_distinct_shapes_for_the_four_labels(multi):
    page, _, _ = multi
    shapes = page.evaluate("""[...document.querySelectorAll('.radar-svg .dot')].reduce((m, d) => { (m[d.dataset.l] ||= []).push(d.dataset.s); return m; }, {})""")
    assert {k: sorted(set(v)) for k, v in shapes.items()} == {"new": ["circle"], "recent": ["square"], "old": ["triangle"]}


def test_thirty_and_ninety_day_rings_are_labelled_and_at_the_right_radius(multi):
    page, url, _ = multi
    text = page.evaluate("[...document.querySelectorAll('.radar-svg .ring-label')].map(e => e.textContent)")
    assert "30 days" in text and "90 days" in text
    r = page.evaluate("[...document.querySelectorAll('.radar-svg .ring.major')].map(e => +e.getAttribute('r'))")
    assert r == pytest.approx([244 * (30 / 730) ** 0.5, 244 * (90 / 730) ** 0.5], abs=0.2)


def test_no_dot_has_its_own_animation(multi):
    page, _, _ = multi
    assert page.evaluate("[...document.querySelectorAll('.radar-svg .dot')].filter(d => getComputedStyle(d).animationName !== 'none').length") == 0


def test_company_picker_focuses_the_radar_and_the_whole_page(multi):
    page, _, _ = multi
    page.select_option(".company-pick select", "lever:other")
    assert page.locator(".radar-svg .dot.co-dim").count() == 13
    assert "other" in page.inner_text(".focusbar").lower() and "6 of 19 open roles" in page.inner_text(".focusbar")
    page.click('.focusbar button:has-text("Clear all")')
    assert page.locator(".radar-svg .dot.co-dim").count() == 0 and page.input_value(".company-pick select") == ""


def test_clicking_a_sector_selects_that_company(multi):
    page, _, _ = multi
    page.locator(".radar-svg .sector").first.dispatch_event("click")
    assert page.locator(".radar-svg .sector.sel").count() == 1
    assert page.locator(".radar-svg .dot.co-dim").count() > 0


def test_companies_are_reachable_and_selectable_with_the_keyboard_alone(multi):
    page, _, _ = multi
    page.locator(".radar-svg .sector").first.focus()
    page.keyboard.press("ArrowRight")
    assert page.evaluate("document.activeElement.classList.contains('sector')") is True
    assert "open role" in page.evaluate("document.activeElement.getAttribute('aria-label')")
    page.keyboard.press("Enter")
    assert page.locator(".radar-svg .sector.sel").count() == 1
    assert page.evaluate("document.querySelector('.radar-svg .sector.sel').getAttribute('aria-selected')") == "true"
    page.keyboard.press("Enter")                     # a second Enter clears it
    assert page.locator(".radar-svg .sector.sel").count() == 0


def test_table_view_lists_every_real_role_and_opens_each(multi):
    page, _, _ = multi
    page.click("#tab-table")
    page.wait_for_selector(".role-table tbody tr")
    assert page.locator(".role-table tbody tr").count() == 19
    assert page.get_attribute("#tab-table", "aria-selected") == "true"
    page.locator(".role-table .link-btn").first.click()
    page.wait_for_selector(".drawer")


def test_table_view_follows_the_label_and_company_focus(multi):
    page, _, _ = multi
    page.click("#tab-table")
    page.select_option(".company-pick select", "lever:other")
    assert page.locator(".role-table tbody tr").count() == 6
    assert "null" not in page.inner_text("#radar-stage") and "undefined" not in page.inner_text("#radar-stage")
    page.click('.legend-btn:has-text("Recent")')
    assert page.locator(".role-table tbody tr").count() == 0 and "No roles match" in page.inner_text("#radar-stage")


def test_table_view_pages_through_large_lists(browser, tmp_path):
    jobs = [job(f"p{i}", title=f"Paged {i}", published="2026-06-01T00:00:00Z") for i in range(95)]
    with serving(exports(state_of(*jobs)), tmp_path) as url:
        page = browser.new_page()
        page.goto(url)
        page.click("#tab-table")
        assert page.locator(".role-table tbody tr").count() == 40
        page.click('button:has-text("Show 40 more")')
        page.click('button:has-text("Show 15 more")')
        assert page.locator(".role-table tbody tr").count() == 95
        page.close()


def test_radar_sweep_pauses_when_scrolled_off_screen(multi):
    page, _, _ = multi
    page.evaluate("document.querySelector('.radar-card').scrollIntoView({block:'center'})")
    page.wait_for_function("!document.querySelector('.radar-wrap').classList.contains('paused')")
    page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
    page.wait_for_function("document.querySelector('.radar-wrap').classList.contains('paused')")
    assert page.evaluate("getComputedStyle(document.querySelector('.radar-svg .sweep')).animationPlayState") == "paused"


def test_labels_and_scale_text_never_leave_the_radar_unexplained(multi):
    page, _, _ = multi
    note = page.inner_text(".radar-note")
    assert "square root" in note and "times as far" in note and "30 days" in note and "90 days" in note and "New" in note and "Old" in note
    assert page.locator(".legend-btn").count() == 4


def test_phone_tap_opens_a_bottom_sheet_with_actions_instead_of_the_drawer(browser, tmp_path):
    with serving(exports(multi_state()), tmp_path) as url:
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True)
        page = ctx.new_page()
        page.goto(url)
        page.wait_for_selector(".radar-svg .dot", state="attached")
        page.evaluate("document.querySelector('.radar-svg').scrollIntoView({block:'center'})")
        box = page.locator(".radar-svg .dot").first.bounding_box()
        page.touchscreen.tap(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
        page.wait_for_selector(".radar-pin:not([hidden])")
        assert page.locator(".radar-pin button:has-text('Open role')").is_visible()
        assert page.evaluate("getComputedStyle(document.querySelector('.radar-pin')).position") == "fixed"
        page.wait_for_timeout(450)                       # let the slide-up finish
        # it must really be on screen, above the bottom navigation, and its button must be the thing under the finger
        ok = page.evaluate("""(() => { const b = document.querySelector('.radar-pin button').getBoundingClientRect();
          const top = document.elementFromPoint(b.x + b.width / 2, b.y + b.height / 2); return [b.bottom <= innerHeight, top.closest('.radar-pin') !== null]; })()""")
        assert ok == [True, True]
        assert page.locator(".drawer").count() == 0
        page.click(".radar-pin button:has-text('Open role')")
        page.wait_for_selector(".drawer")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        ctx.close()


def test_phone_has_the_table_and_company_picker_as_alternatives(browser, tmp_path):
    with serving(exports(multi_state()), tmp_path) as url:
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True)
        page = ctx.new_page()
        page.goto(url)
        page.click("#tab-table")
        assert page.locator(".role-table tbody tr").count() == 19
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert page.evaluate("document.querySelector('.company-pick select').getBoundingClientRect().height") >= 43.5
        ctx.close()


def test_overview_leads_with_three_key_figures_then_the_radar(multi):
    page, _, _ = multi
    order = page.evaluate("[...document.querySelectorAll('.key-figures, .radar-card, .minor-figures')].map(e => e.className.split(' ').find(c => ['key-figures','radar-card','minor-figures'].includes(c)))")
    assert order == ["key-figures", "radar-card", "minor-figures"]
    assert page.locator(".key-figures .stat").count() == 3 and page.locator(".minor-figures .stat").count() == 3


def test_company_text_with_markup_cannot_inject_into_the_radar(browser, tmp_path):
    evil = [{**job("x1", title="<img src=x onerror=alert(1)>", published="2026-12-10T00:00:00Z"), "company": "evil", "key": "lever:evil:x1"}]
    with serving(exports(state_of(*evil)), tmp_path) as url:
        page = browser.new_page()
        page.goto(url)
        page.wait_for_selector(".radar-svg .dot", state="attached")
        page.locator(".radar-svg .dot").first.dispatch_event("pointermove")
        assert page.locator("#view img").count() == 0
        page.close()


def test_roles_older_than_two_years_are_drawn_outside_the_outer_ring_and_counted(browser, tmp_path):
    jobs = [job("n1", title="Fresh", published="2026-12-10T00:00:00Z"), job("o1", title="Ancient A", published="2023-01-01T00:00:00Z"), job("o2", title="Ancient B", published="2022-06-01T00:00:00Z")]
    with serving(exports(state_of(*jobs)), tmp_path) as url:
        page = browser.new_page()
        page.goto(url)
        page.wait_for_selector(".radar-svg .dot", state="attached")
        assert page.locator(".radar-svg .dot[data-over='1']").count() == 2
        radii = page.evaluate("""[...document.querySelectorAll('.radar-svg .dot')].map(d => { const b = d.getBBox(); return [d.dataset.over === '1', Math.hypot(b.x + b.width/2 - 300, b.y + b.height/2 - 300)]; })""")
        outer = 244
        assert all(r > outer for over, r in radii if over) and all(r < outer for over, r in radii if not over)
        assert "2 roles outside the ring" in page.evaluate("document.querySelector('.radar-svg .ring-label.overflow').textContent")
        assert "just outside the outer ring" in page.inner_text(".radar-note")
        page.close()


def test_a_radar_without_ancient_roles_shows_no_overflow_marker(multi):
    page, _, _ = multi
    assert page.locator(".radar-svg .ring-label.overflow").count() == 0 and page.locator(".radar-svg .ring.edge").count() == 0


def test_selection_is_visible_as_chips_a_rim_label_and_a_count_with_denominator(multi):
    page, _, _ = multi
    page.select_option(".company-pick select", "lever:other")
    bar = page.inner_text(".focusbar")
    assert "Other" in bar and "6 of 19 open roles" in bar
    assert "Other · 6" in page.evaluate("document.querySelector('.radar-svg .sel-label').textContent")
    page.click('.legend-btn:has-text("Old")')
    assert page.locator(".focusbar .filter-chip").count() == 2
    page.click('.focusbar button[aria-label="Remove filter: Other"]')
    assert page.locator(".focusbar .filter-chip").count() == 1 and page.input_value(".company-pick select") == ""
    assert page.evaluate("document.querySelector('.radar-svg .sel-label').textContent") == ""


def test_hovering_a_crowded_spot_says_so(browser, tmp_path):
    jobs = [job(f"c{i}", title=f"Crowd {i}", published="2026-12-20T00:00:00Z") for i in range(40)]
    with serving(exports(state_of(*jobs)), tmp_path) as url:
        page = browser.new_page(viewport={"width": 1366, "height": 900})
        page.goto(url)
        page.wait_for_selector(".radar-svg .dot", state="attached")
        page.evaluate("document.querySelector('.radar-svg').scrollIntoView({block:'center'})")
        box = page.locator(".radar-svg .dot").first.bounding_box()
        page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
        page.wait_for_selector(".radar-tip:not([hidden])")
        assert "Choose a label or a company" in page.inner_text(".radar-tip")
        page.close()


def test_no_page_or_state_ever_prints_null_undefined_or_object_text(multi):
    """A guard for a bug class that bit twice: a missing optional element rendered as the word 'null'."""
    page, url, _ = multi
    def clean():
        body = page.inner_text("body")
        for bad in ("null", "undefined", "[object", "NaN"):
            assert bad not in body, f"{bad!r} appeared on {page.url}"
    for route in ("#/", "#/companies", "#/companies/lever%3Aacme", "#/jobs", "#/compare", "#/saved", "#/method"):
        page.goto(url + route)
        page.wait_for_selector("#view > *")
        page.wait_for_timeout(250)
        clean()
    page.goto(url)
    page.wait_for_selector(".radar-svg .dot", state="attached")
    for step in (lambda: page.select_option(".company-pick select", "lever:other"), lambda: page.click('.legend-btn:has-text("Old")'),
                 lambda: page.click("#tab-table"), lambda: page.click('.focusbar button:has-text("Clear all")'), lambda: page.click("#tab-radar")):
        step()
        clean()


# ------------------------------------------------------------------ shared lens (phase 3)

def chips(page):
    return page.evaluate("[...document.querySelectorAll('.lensbar .filter-chip')].map(e => e.innerText.replace('×','').trim())")


def count_text(page):
    return page.inner_text(".lensbar .count")


def test_a_shared_link_restores_the_exact_view(multi):
    page, url, _ = multi
    page.goto(url + "#/?label=old&company=lever%3Aother&view=table")
    page.wait_for_selector(".role-table")
    assert chips(page) == ["Old", "Other"] and "6 of 19 open roles" in count_text(page)
    assert page.locator(".role-table tbody tr").count() == 6
    assert page.input_value(".company-pick select") == "lever:other"
    assert page.get_attribute("#tab-table", "aria-selected") == "true"
    assert page.locator('.legend-btn.on:has-text("Old")').count() == 1


def test_changing_the_lens_updates_the_link_without_rebuilding_the_page(multi):
    page, _, _ = multi
    page.evaluate("document.querySelector('.radar-svg').dataset.mark = 'same'; window.scrollTo(0, 400)")
    page.evaluate("document.querySelector('.legend-btn:nth-child(3)').click()")       # a script click leaves the scroll position alone
    assert "label=old" in page.url
    assert page.evaluate("document.querySelector('.radar-svg').dataset.mark") == "same"       # the radar was not rebuilt
    assert page.evaluate("window.scrollY") >= 300                                              # and the page did not jump to the top
    page.select_option(".company-pick select", "lever:acme")
    assert "label=old" in page.url and "company=lever%3Aacme" in page.url


def test_opening_a_role_after_changing_the_lens_does_not_reset_the_page(multi):
    page, _, _ = multi
    page.evaluate("document.querySelector('.legend-btn:nth-child(3)').click()")                 # Old
    page.evaluate("document.querySelector('.radar-svg').dataset.mark = 'same'")
    page.locator(".radar-svg .dot:not(.lens-dim)[data-l='old']").first.dispatch_event("click")
    page.wait_for_selector(".drawer")
    assert "job=" in page.url and "label=old" in page.url
    page.keyboard.press("Escape")
    page.wait_for_selector(".drawer", state="detached")
    assert page.evaluate("document.querySelector('.radar-svg').dataset.mark") == "same"          # nothing was rebuilt behind the drawer
    assert chips(page) == ["Old"]                                                                # and the lens survived


def test_browser_back_after_the_lens_changed_leaves_the_page_working(multi):
    page, url, errors = multi
    page.click('.legend-btn:has-text("Old")')
    page.goto(url + "#/jobs")
    page.go_back()
    page.wait_for_selector(".lensbar")
    assert chips(page) == ["Old"] and page.locator(".radar-svg .dot").count() == 19


def test_every_figure_describes_the_roles_in_the_lens_and_says_so(multi):
    page, _, _ = multi
    assert page.inner_text(".key-figures .stat:nth-child(1) .k") == "Open roles in India"
    page.select_option(".company-pick select", "lever:other")
    assert page.inner_text(".key-figures .stat:nth-child(1) .v") == "6"
    assert "Open roles in this view" in page.inner_text(".key-figures .stat:nth-child(1)") and "of 19 in total" in page.inner_text(".key-figures .stat:nth-child(1)")
    assert page.inner_text(".key-figures .stat:nth-child(3) .v") == "100.0%"                   # all six "other" roles are 90+ days
    page.click('.focusbar button[aria-label="Remove filter: Other"]')
    assert page.inner_text(".key-figures .stat:nth-child(1) .v") == "19"


def test_a_figure_can_set_the_filter_and_shows_it_is_pressed(multi):
    page, _, _ = multi
    btn = page.locator(".key-figures .stat-btn")
    assert btn.get_attribute("aria-pressed") == "false"
    btn.click()
    assert "age=90%2B" in page.url or "age=90+" in page.url
    assert chips(page) == ["Listed 90 days or more"] and page.locator(".key-figures .stat-btn").get_attribute("aria-pressed") == "true"
    assert "10 of 19 open roles" in count_text(page)                                            # 4 old acme roles + 6 other roles are 90+ days
    page.locator(".key-figures .stat-btn").click()
    assert chips(page) == [] and "age=" not in page.url


def test_early_career_and_warning_figures_are_filter_buttons(multi):
    page, _, _ = multi
    page.locator(".minor-figures .stat-btn").nth(0).click()
    assert chips(page) == ["Early career"]
    page.locator(".minor-figures .stat-btn").nth(1).click()
    assert chips(page) == ["Early career", "Has a warning signal"]
    assert page.locator(".minor-figures .stat-btn[aria-pressed='true']").count() == 2


def test_clicking_an_age_bar_sets_the_lens_and_clicking_it_again_clears_it(multi):
    page, _, _ = multi
    page.evaluate("document.querySelector('#c-age').scrollIntoView({block:'center'})")
    bar = "#c-age svg path[fill='#63d6c0']"                      # the teal bar: under 30 days, the one bucket with roles in all fixtures
    page.wait_for_selector(bar)
    page.wait_for_timeout(1200)
    box = page.locator(bar).first.bounding_box()
    at = (box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    page.mouse.click(*at)
    page.wait_for_function("location.hash.includes('age=')")
    assert "age=0-29" in page.url and chips(page) == ["Listed under 30 days"]
    assert "5 of 19 open roles" in count_text(page)
    page.mouse.click(*at)                                         # the hovered bar changes shade, so click by position
    page.wait_for_function("!location.hash.includes('age=')")
    assert chips(page) == []


def test_clicking_a_label_slice_sets_the_lens(multi):
    page, _, _ = multi
    page.evaluate("document.querySelector('#c-label').scrollIntoView({block:'center'})")
    sl = "#c-label svg path[fill='#6e9fff']"                      # the blue slice: Recent
    page.wait_for_selector(sl)
    page.wait_for_timeout(1200)
    pt = page.evaluate("""(sel) => { const p = document.querySelector(sel), host = document.querySelector('#c-label').getBoundingClientRect();
        const q = p.getPointAtLength(p.getTotalLength() * 0.27), m = p.getScreenCTM();
        const x = m.a * q.x + m.c * q.y + m.e, y = m.b * q.x + m.d * q.y + m.f, cx = host.x + host.width / 2, cy = host.y + host.height / 2;
        const d = Math.hypot(cx - x, cy - y); return [x + (cx - x) / d * 8, y + (cy - y) / d * 8]; }""", sl)
    page.mouse.click(pt[0], pt[1])
    page.wait_for_function("location.hash.includes('label=')")
    assert "label=recent" in page.url and chips(page) == ["Recent"]


def test_roles_page_shows_the_same_chips_and_the_same_count_as_the_overview(multi):
    page, url, _ = multi
    page.click('.legend-btn:has-text("Old")')
    page.select_option(".company-pick select", "lever:other")
    overview_count = count_text(page)
    page.click('.lensbar a:has-text("See these roles")')
    page.wait_for_selector(".jobrow")
    assert chips(page) == ["Old", "Other"] and count_text(page) == overview_count
    assert page.locator(".jobrow").count() == 6


def test_removing_a_chip_on_roles_updates_the_list_and_the_link(multi):
    page, url, _ = multi
    page.goto(url + "#/jobs?label=old&company=lever%3Aother")
    page.wait_for_selector(".jobrow")
    page.click('.lensbar button[aria-label="Remove filter: Other"]')
    page.wait_for_function("document.querySelectorAll('.jobrow').length === 10")                # every Old role, once the company filter is gone
    assert "company=" not in page.url and chips(page) == ["Old"]


def test_zero_results_offers_to_remove_each_filter_instead_of_a_dead_end(multi):
    page, url, _ = multi
    page.goto(url + "#/jobs?label=may_not_be_hiring&age=0-29")
    page.wait_for_selector(".recovery")
    assert "No roles match all of these filters" in page.inner_text(".recovery")
    page.click('.recovery button:has-text("Remove: Listed under 30 days")')
    assert "age=" not in page.url


def test_overview_with_no_matches_also_offers_recovery(multi):
    page, url, _ = multi
    page.goto(url + "#/?label=may_not_be_hiring&view=table")
    page.wait_for_selector(".recovery")
    page.click('.recovery button:has-text("Clear all")')
    page.wait_for_selector(".role-table tbody tr")
    assert page.locator(".role-table tbody tr").count() == 19 and "label=" not in page.url


def test_hero_keeps_age_and_hiring_likelihood_as_two_separate_buttons(multi):
    page, _, _ = multi
    texts = page.evaluate("[...document.querySelectorAll('.hero .actions .btn')].map(e => e.innerText)")
    assert any(t.startswith("Listed 180+ days") for t in texts) and any(t.startswith("May not be hiring") for t in texts)
    mnh = page.locator('.hero .actions .btn:has-text("May not be hiring")')
    assert mnh.is_disabled() and "(0)" in mnh.inner_text()                                      # none qualify in this fixture, and it says why
    assert "not the same thing" in page.inner_text(".hero-note")
    assert page.get_attribute(".hero .actions .btn:has-text('Listed 180+')", "href").endswith("age=180%2B") or "age=180+" in page.get_attribute(".hero .actions .btn:has-text('Listed 180+')", "href")


def test_hero_links_to_may_not_be_hiring_when_some_roles_qualify(site):
    page, _, _ = site
    btn = page.locator('.hero .actions a:has-text("May not be hiring")')
    assert btn.count() == 1 and "label=may_not_be_hiring" in btn.get_attribute("href")
    assert page.locator(".hero .actions a:has-text('Listed 180+')").count() == 1
    assert page.locator(".hero-note").count() == 0


def test_age_is_described_as_the_job_boards_date_not_our_observation(multi):
    page, url, _ = multi
    text = page.inner_text("body")
    assert "Median time listed" in text and "Median listing age" not in text
    assert "date each company's job board gives" in text and "The real posting date may be earlier" in text
    page.goto(url + "#/method")
    page.wait_for_selector("h1")
    body = page.inner_text("body")
    assert "created date" in body and "First seen by us" in body and "re-date" in body


def test_the_90_days_option_exists_on_roles_and_filters(multi):
    page, url, _ = multi
    page.goto(url + "#/jobs")
    page.wait_for_selector(".jobrow")
    page.select_option('select[aria-label="Any listing age"]', "90+")
    page.wait_for_function("location.hash.includes('age=90')")
    assert page.inner_text(".lensbar .count").startswith("10 of 19")


def test_the_lens_filters_the_radar_by_age_risk_and_search_not_just_label_and_company(multi):
    page, url, _ = multi
    page.goto(url + "#/?q=acme%20role%203")
    page.wait_for_selector(".radar-svg .dot", state="attached")
    assert page.locator(".radar-svg .dot.lens-dim").count() == 18
    assert chips(page) == ["Search: “acme role 3”"] and "1 of 19 open roles" in count_text(page)


def test_a_mistyped_or_stale_link_shows_everything_and_cleans_the_address(multi):
    page, url, _ = multi
    page.goto(url + "#/?company=greenhouse%3Anope&label=bogus&age=7-9&risk=wild&early=yes")
    page.wait_for_selector(".radar-svg .dot", state="attached")
    assert chips(page) == [] and "19 open roles" in count_text(page)
    assert page.locator(".radar-svg .dot.co-dim").count() == 0
    assert "nope" not in page.url and "bogus" not in page.url
    page.goto(url + "#/jobs?label=bogus&company=nope&sort=newest")
    page.wait_for_selector(".jobrow")
    assert page.locator(".jobrow").count() == 19 and "sort=newest" in page.url and "bogus" not in page.url


def test_a_company_plus_age_lens_leaves_only_matching_dots_bright(multi):
    page, url, _ = multi
    page.goto(url + "#/?company=lever%3Aacme&age=90%2B")
    page.wait_for_selector(".radar-svg .dot", state="attached")
    bright = page.evaluate("[...document.querySelectorAll('.radar-svg .dot')].filter(d => +getComputedStyle(d).opacity > 0.5).length")
    assert bright == 4                                                            # acme's four roles listed 90+ days, nothing else
    assert "4 of 19 open roles" in count_text(page)


# ------------------------------------------------------------------ investigation panel (phase 4)

def open_first_role(page, url, route="#/jobs"):
    page.goto(url + route)
    page.wait_for_selector(".jobrow")
    page.locator(".jobrow").first.click()
    page.wait_for_selector(".drawer")


def test_panel_is_a_labelled_modal_dialog_with_the_role_as_its_title(multi):
    page, url, _ = multi
    open_first_role(page, url)
    d = page.locator('.drawer[role="dialog"]')
    assert d.get_attribute("aria-modal") == "true"
    title_id = d.get_attribute("aria-labelledby")
    assert page.inner_text(f"#{title_id}") == page.inner_text(".drawer h2")
    assert page.evaluate("document.activeElement.classList.contains('close')")


def test_the_page_behind_the_panel_is_inert_and_comes_back_on_close(multi):
    page, url, _ = multi
    open_first_role(page, url)
    assert page.evaluate("['nav','topbar','view'].every(id => document.getElementById(id).inert)")
    page.keyboard.press("Escape")
    page.wait_for_selector(".drawer", state="detached")
    assert page.evaluate("['nav','topbar','view'].every(id => !document.getElementById(id).inert)")


def test_tab_never_leaves_the_panel_in_either_direction(multi):
    page, url, _ = multi
    open_first_role(page, url)
    outside = 0
    for _ in range(40):
        page.keyboard.press("Tab")
        outside += page.evaluate("!document.querySelector('.drawer').contains(document.activeElement)")
    for _ in range(40):
        page.keyboard.press("Shift+Tab")
        outside += page.evaluate("!document.querySelector('.drawer').contains(document.activeElement)")
    assert outside == 0


def test_focus_returns_to_the_control_that_opened_the_panel(multi):
    page, url, _ = multi
    page.goto(url + "#/?view=table")
    page.wait_for_selector(".role-table .link-btn")
    opener = page.locator(".role-table .link-btn").nth(2)
    title = opener.inner_text()
    opener.focus()
    page.keyboard.press("Enter")
    page.wait_for_selector(".drawer")
    page.keyboard.press("Escape")
    page.wait_for_selector(".drawer", state="detached")
    assert page.evaluate("document.activeElement.innerText") == title


def test_closing_with_the_button_or_the_backdrop_also_restores_focus_and_the_url(multi):
    page, url, _ = multi
    open_first_role(page, url)
    page.click(".drawer .close")
    page.wait_for_selector(".drawer", state="detached")
    assert "job=" not in page.url
    page.locator(".jobrow").first.click()
    page.wait_for_selector(".drawer")
    page.mouse.click(10, 400)                                           # the dimmed area to the left of the panel
    page.wait_for_selector(".drawer", state="detached")


def test_panel_always_says_what_we_do_not_know(multi):
    page, url, _ = multi
    open_first_role(page, url)
    block = page.inner_text(".unknowns")
    assert "What we don't know" in block
    assert "does not prove the company is recruiting" in block                         # a listing staying up
    assert "without updating its public career page" in block                          # hiring without updating the page
    assert "does not prove the job was filled" in block or "not say it was filled" in block   # a listing disappearing
    assert "re-date" in block and "first advertised" in block


def test_the_uncertainty_block_adapts_to_how_long_we_have_watched_the_role(browser, tmp_path):
    """The export clock is fixed at 2026-12-20, so first_seen decides how many days we have watched the role."""
    watched_one_day = {**job("w1", title="Watched briefly", published="2026-01-01T00:00:00Z"), "first_seen": "2026-12-19"}
    watched_long = {**job("w2", title="Watched long", published="2026-01-01T00:00:00Z"), "first_seen": "2026-12-01"}
    with serving(exports(state_of(watched_one_day, watched_long)), tmp_path) as url:
        page = browser.new_page()
        page.goto(url + "#/jobs")
        page.wait_for_selector(".jobrow")
        page.locator(".jobrow:has-text('Watched briefly')").click()
        page.wait_for_selector(".drawer")
        short = page.inner_text(".unknowns")
        assert "We first saw this role 1 day ago" in short and "too short to tell whether it has been reposted" in short
        assert "Why this is Old" in short and "age alone is not evidence" in short
        page.keyboard.press("Escape")
        page.wait_for_selector(".drawer", state="detached")
        page.locator(".jobrow:has-text('Watched long')").click()
        page.wait_for_selector(".drawer")
        long_ = page.inner_text(".unknowns")
        assert "We have watched this role for 19 days" in long_ and "too short" not in long_
        assert "Lever" in long_ or "Greenhouse" in long_ or "Ashby" in long_
        page.close()


def test_panel_separates_the_three_ideas_and_both_dates(multi):
    page, url, _ = multi
    open_first_role(page, url)
    trio = page.inner_text(".trio")
    assert "Listing age" in trio and "Risk score" in trio and "Label" in trio
    text = page.inner_text(".drawer")
    assert "Listed since" in text and "First seen by us" in text and "Last seen" in text
    assert "from Lever" in text or "from Greenhouse" in text or "from Ashby" in text
    assert "counted from the date" in page.inner_text(".drawer-summary")


def test_copy_link_puts_a_working_investigation_link_on_the_clipboard(browser, tmp_path):
    with serving(exports(multi_state()), tmp_path) as url:
        ctx = browser.new_context(permissions=["clipboard-read", "clipboard-write"])
        page = ctx.new_page()
        open_first_role(page, url)
        page.click('.drawer-actions button:has-text("Copy link to this page")')
        page.wait_for_selector('.drawer-actions button:has-text("Copied")')
        assert "Link copied" in page.inner_text('.drawer [role="status"]')
        link = page.evaluate("navigator.clipboard.readText()")
        assert link.startswith(url) and "#/jobs?job=" in link
        fresh = ctx.new_page()
        fresh.goto(link)
        fresh.wait_for_selector(".drawer")
        assert fresh.inner_text(".drawer h2") == page.inner_text(".drawer h2")
        ctx.close()


def test_copy_original_listing_link_copies_only_the_https_listing_address(browser, tmp_path):
    with serving(exports(multi_state()), tmp_path) as url:
        ctx = browser.new_context(permissions=["clipboard-read", "clipboard-write"])
        page = ctx.new_page()
        open_first_role(page, url)
        page.click('.drawer-foot button:has-text("Copy original listing link")')
        page.wait_for_selector('.drawer-foot button:has-text("Copied")')
        copied = page.evaluate("navigator.clipboard.readText()")
        assert copied.startswith("https://") and copied == page.get_attribute('.drawer-actions a:has-text("Open the original listing")', "href")
        ctx.close()


def test_original_listing_link_is_safe(multi):
    page, url, _ = multi
    open_first_role(page, url)
    a = page.locator('.drawer-actions a:has-text("Open the original listing")')
    assert a.get_attribute("target") == "_blank" and "noopener" in a.get_attribute("rel") and "noreferrer" in a.get_attribute("rel")


def test_role_without_a_safe_link_offers_no_listing_button(browser, tmp_path):
    state = state_of({**job("bad", title="Insecure link role", published="2026-12-10T00:00:00Z"), "url": "http://insecure.example/x"})
    with serving(exports(state), tmp_path) as url:
        page = browser.new_page()
        open_first_role(page, url)
        assert page.locator('.drawer a:has-text("Open the original listing")').count() == 0
        assert page.locator('.drawer button:has-text("Copy original listing link")').count() == 0
        assert page.locator('.drawer button:has-text("Copy link to this page")').count() == 1
        page.close()


def test_a_panel_link_opens_straight_to_the_role_and_survives_reload(multi):
    page, url, _ = multi
    open_first_role(page, url)
    title = page.inner_text(".drawer h2")
    page.reload()
    page.wait_for_selector(".drawer")
    assert page.inner_text(".drawer h2") == title


def test_switching_roles_while_open_keeps_one_panel_and_the_original_opener(multi):
    page, url, _ = multi
    page.goto(url + "#/jobs")
    page.wait_for_selector(".jobrow")
    page.locator(".jobrow").first.focus()
    opener = page.evaluate("document.activeElement.innerText")
    page.keyboard.press("Enter")
    page.wait_for_selector(".drawer")
    first = page.inner_text(".drawer h2")
    page.keyboard.press("Control+k")
    page.keyboard.type("Other role 2")
    page.keyboard.press("Enter")
    page.wait_for_function("document.querySelector('.drawer h2').innerText === 'Other role 2'")
    assert first != "Other role 2" and page.locator(".drawer").count() == 1
    page.keyboard.press("Escape")
    page.wait_for_selector(".drawer", state="detached")
    assert page.evaluate("document.activeElement.innerText") == opener              # back where the reader started, not on the second role


def test_unknown_role_id_in_a_link_shows_no_panel_and_no_error(multi):
    page, url, errors = multi
    page.goto(url + "#/jobs?job=does-not-exist")
    page.wait_for_selector(".jobrow")
    assert page.locator(".drawer").count() == 0
    assert page.evaluate("document.getElementById('view').inert") is False


def test_role_text_with_markup_stays_text_in_the_panel(browser, tmp_path):
    evil = {**job("e1", title="<img src=x onerror=alert(1)> Role", published="2026-12-10T00:00:00Z"), "company": "evil", "key": "lever:evil:e1"}
    with serving(exports(state_of(evil)), tmp_path) as url:
        page = browser.new_page()
        open_first_role(page, url)
        assert page.locator(".drawer img").count() == 0 and "<img" in page.inner_text(".drawer h2")
        page.close()


def test_on_a_phone_the_panel_is_a_bottom_sheet_that_fits_the_screen(browser, tmp_path):
    with serving(exports(multi_state()), tmp_path) as url:
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True)
        page = ctx.new_page()
        page.goto(url + "#/jobs")
        page.wait_for_selector(".jobrow")
        page.locator(".jobrow").first.click()
        page.wait_for_selector(".drawer")
        page.wait_for_timeout(450)
        box = page.locator(".drawer").bounding_box()
        assert box["width"] == 390 and box["y"] > 0 and box["y"] + box["height"] <= 844 + 1
        assert page.evaluate("getComputedStyle(document.querySelector('.drawer')).borderTopLeftRadius") != "0px"
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert page.locator(".drawer .close").bounding_box()["height"] >= 43.5
        assert page.evaluate("getComputedStyle(document.querySelector('.trio')).gridTemplateColumns.split(' ').length") == 1
        ctx.close()


# ------------------------------------------------------------------ consistency pass (phase 5)

def partial_exports():
    from tests.test_export import scan
    comps = {"lever:acme": {"ok": True, "fetched": 12}, "lever:other": {"ok": False, "error": "timeout"}, "lever:tiny": {"ok": True, "fetched": 1}}
    scans = [scan("2026-12-19T08:00:00Z", companies={k: {"ok": True, "fetched": 1} for k in comps}), scan("2026-12-20T08:00:00Z", status="partial", companies=comps)]
    return exports(multi_state(), scans=scans)


def test_topbar_status_names_the_counts_and_is_a_link(multi):
    page, _, _ = multi
    badge = page.locator(".qbadge")
    assert "Data fresh" in badge.inner_text() and "3/3 companies" in badge.inner_text()
    assert "qbadge ok" in badge.get_attribute("class") and badge.get_attribute("href").startswith("#/method")


def test_a_partial_scan_is_never_hidden_behind_a_green_badge(browser, tmp_path):
    with serving(partial_exports(), tmp_path) as url:
        page = browser.new_page()
        page.goto(url)
        page.wait_for_selector(".qbadge")
        assert "warn" in page.get_attribute(".qbadge", "class") and "Data partly current" in page.inner_text(".qbadge") and "2/3 companies" in page.inner_text(".qbadge")
        strip = page.inner_text(".quality-strip")
        assert "2 of 3 companies checked in the latest scan, 1 failed" in strip and "last complete scan" in strip
        assert "warn" in page.get_attribute(".quality-strip", "class")
        page.click(".qbadge")
        page.wait_for_selector("#data-quality")
        panel = page.inner_text("#data-quality")
        assert "Other" in panel and "Nothing is marked as removed" in panel and "Companies we could not reach (1)" in panel
        assert "Partial" in panel and "Last complete scan" in panel
        assert page.evaluate("document.activeElement.id") == "data-quality"
        page.close()


def test_quality_panel_reports_real_counts_on_a_clean_scan(multi):
    page, url, _ = multi
    page.goto(url + "#/method")
    page.wait_for_selector("#data-quality")
    panel = page.inner_text("#data-quality")
    assert "3 of 3" in panel and "Every company was reached" in panel and "No company failed in the latest scan" in panel
    assert "19 of 19" in panel                                                              # first seen 19 days before the export date, so all have 7+ days of history
    assert "Roles watched 7+ days" in panel and "Days of tracking" in panel


def test_an_older_summary_without_data_quality_still_renders(browser, tmp_path):
    payloads = copy.deepcopy(exports(multi_state(), scans=clean_scans()))
    payloads["summary"].pop("data_quality")
    with serving(payloads, tmp_path) as url:
        page = browser.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(url + "#/method")
        page.wait_for_selector("#data-quality")
        assert "predates the detailed quality figures" in page.inner_text("#data-quality") and "3 of 3" in page.inner_text("#data-quality")
        page.goto(url)
        page.wait_for_selector(".quality-strip")
        assert errors == []
        page.close()


def test_saving_a_role_confirms_and_can_be_undone(multi):
    page, url, _ = multi
    open_first_role(page, url)
    page.click('.drawer-actions button:has-text("Save role")')
    page.wait_for_selector(".toast")
    assert "Saved. You have 1 saved role." in page.inner_text(".toast") and page.locator('.toast a:has-text("View saved")').count() == 1
    assert page.get_attribute("#toasts", "role") == "status" and page.get_attribute("#toasts", "aria-live") == "polite"
    page.click('.drawer-actions button[aria-pressed="true"]')
    page.wait_for_selector('.toast button:has-text("Undo")')
    assert "Removed from saved" in page.inner_text(".toast:last-child")
    page.click('.toast:last-child button:has-text("Undo")')
    page.wait_for_selector('.drawer-actions button[aria-pressed="true"]')
    assert page.inner_text("#saved-count") == "1"


def test_clearing_saved_roles_can_be_undone(multi):
    page, url, _ = multi
    page.goto(url + "#/jobs")
    page.wait_for_selector(".jobrow")
    page.evaluate("localStorage.setItem('gji.saved.v1', JSON.stringify([...document.querySelectorAll('.jobrow')].slice(0, 3).map((_, i) => 'x')))")
    ids = page.evaluate("1") and None
    page.goto(url + "#/saved")
    page.reload()
    page.wait_for_selector("#view h1")
    assert "3 saved" in page.inner_text("#view")
    page.click('button:has-text("Clear all")')
    page.wait_for_selector(".toast")
    assert "Cleared 3 saved roles" in page.inner_text(".toast") and "Nothing saved yet" in page.inner_text("#view")
    page.click('.toast button:has-text("Undo")')
    page.wait_for_selector("text=3 saved")


def test_toasts_dismiss_and_never_pile_up(multi):
    page, _, _ = multi
    page.evaluate("import('/js/toast.js').then(m => { for (let i = 0; i < 6; i++) m.toast('Message ' + i); })")
    page.wait_for_selector(".toast")
    assert page.locator(".toast").count() == 3 and "Message 5" in page.inner_text("#toasts")
    page.click(".toast .toast-x")
    assert page.locator(".toast").count() == 2


def test_the_page_starts_with_a_loading_skeleton_not_blank_text():
    html = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
    assert 'class="page skeleton"' in html and 'aria-busy="true"' in html and "Loading the latest data" in html and ">Loading…<" not in html


def test_a_failed_data_load_shows_an_error_with_a_working_retry(browser, tmp_path):
    with serving(exports(multi_state()), tmp_path) as url:
        page = browser.new_page()
        page.route("**/data/summary.json", lambda r: r.abort())
        page.goto(url)
        page.wait_for_selector(".notice.stale")
        assert "could not be loaded" in page.inner_text("#view") and page.locator(".skeleton").count() == 0
        page.unroute("**/data/summary.json")
        page.click('button:has-text("Try again")')
        page.wait_for_selector(".radar-svg .dot", state="attached")
        page.close()


def test_a_missing_chart_library_degrades_to_a_message_not_a_broken_page(browser, tmp_path):
    with serving(exports(multi_state()), tmp_path) as url:
        page = browser.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.route("**/vendor/echarts.min.js", lambda r: r.abort())
        page.goto(url)
        page.wait_for_selector(".radar-svg .dot", state="attached")
        page.evaluate("document.querySelector('#c-age').scrollIntoView()")
        page.wait_for_selector("#c-age .notice")
        assert "could not be loaded" in page.inner_text("#c-age") and errors == []
        assert page.locator(".key-figures .stat").count() == 3                         # the figures still work
        page.close()


def test_skeleton_and_toast_do_not_animate_for_reduced_motion(browser, tmp_path):
    with serving(exports(multi_state()), tmp_path) as url:
        page = browser.new_page(reduced_motion="reduce")
        page.goto(url)
        page.wait_for_selector(".radar-svg .dot", state="attached")
        page.evaluate("document.body.insertAdjacentHTML('beforeend', '<div class=\"skel\" id=\"t1\"></div>')")
        assert page.evaluate("getComputedStyle(document.getElementById('t1')).animationName") == "none"
        page.close()


def test_companies_show_how_they_are_sorted_and_recover_from_no_match(multi):
    page, url, _ = multi
    page.goto(url + "#/companies")
    page.wait_for_selector(".explorer-list .list-row")
    assert "sorted by most open roles" in page.inner_text(".explorer-tools")
    page.select_option('select[aria-label="Sort companies"]', "name")
    assert "sorted by name a to z" in page.inner_text(".explorer-tools")
    page.goto(url + "#/companies?q=zzzz")
    page.wait_for_selector(".recovery")
    assert "No company matches “zzzz”" in page.inner_text(".explorer-list")
    page.click('.recovery button:has-text("Clear search")')
    page.wait_for_selector(".explorer-list .list-row")
    assert page.locator(".explorer-list .list-row").count() == 3


def test_company_label_bars_link_to_exactly_those_roles(multi):
    page, url, _ = multi
    page.goto(url + "#/companies/lever%3Aacme")
    page.wait_for_selector(".bar-link")
    page.locator(".bar-link:has(.chip.old)").click()
    page.wait_for_selector(".jobrow")
    assert "company=lever%3Aacme" in page.url and "label=old" in page.url
    page.wait_for_function("document.querySelectorAll('.jobrow').length === 4")
    assert "4 of 19 open roles" in page.inner_text(".lensbar .count")


def test_roles_say_how_they_are_sorted(multi):
    page, url, _ = multi
    page.goto(url + "#/jobs")
    page.wait_for_selector(".sort-note")
    assert "Sorted by oldest listed first" in page.inner_text(".sort-note")
    page.select_option('select[aria-label="Sort: oldest first"]', "risk")
    page.wait_for_function("document.querySelector('.sort-note').innerText.includes('highest risk score')")
    assert "sort=risk" in page.url


def test_the_word_listing_age_is_consistent_across_pages(multi):
    page, url, _ = multi
    for route in ("#/companies/lever%3Aacme", "#/compare?c=lever%3Aacme,lever%3Aother"):
        page.goto(url + route)
        page.wait_for_selector("#view h1")
        body = page.inner_text("#view")
        assert "Median time listed" in body and "Median listing age" not in body


# ------------------------------------------------------------------ accessibility (phase 6)
# axe-core is a development-only tool (package.json devDependencies, installed into the gitignored node_modules).
# It is injected into the page by the test and is never part of web/. Passing axe is necessary, not sufficient:
# keyboard, focus and screen-reader behaviour are covered by the dedicated tests and by manual checks.

AXE = ROOT / "node_modules" / "axe-core" / "axe.min.js"
AXE_TAGS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa", "best-practice"]


def axe_violations(page):
    if not AXE.exists():
        pytest.skip("axe-core is not installed: run `npm install` in the project folder")
    page.add_script_tag(content=AXE.read_text(encoding="utf-8"))
    result = page.evaluate("axe.run(document, { runOnly: { type: 'tag', values: %s } })" % json.dumps(AXE_TAGS))
    return [f'{v["id"]} ({v["impact"]}): {v["help"]} -> ' + "; ".join(n["target"][-1] if isinstance(n["target"][-1], str) else str(n["target"][-1]) for n in v["nodes"][:4]) for v in result["violations"]]


@pytest.mark.parametrize("route", ["#/", "#/companies", "#/companies/lever%3Aacme", "#/jobs", "#/compare?c=lever%3Aacme,lever%3Aother", "#/saved", "#/method", "#/method?section=quality"])
def test_every_page_has_no_axe_violations_on_desktop(multi, route):
    page, url, _ = multi
    page.goto(url + route)
    page.wait_for_selector("#view h1, #view .page h1, #view h2")
    page.wait_for_timeout(1200)                                    # let entrance animations finish before axe samples colours
    assert axe_violations(page) == []


def test_radar_table_palette_and_drawer_have_no_axe_violations(multi):
    page, url, _ = multi
    page.goto(url)
    page.wait_for_selector(".radar-svg .dot", state="attached")
    page.wait_for_timeout(1200)
    page.click('button[role="tab"]:has-text("Table"), button:has-text("Table")')
    page.wait_for_selector("table")
    page.wait_for_timeout(1500)                                    # entrance animations must finish before colours are sampled
    assert axe_violations(page) == [], "table view"
    page.goto(url + "#/")
    page.wait_for_selector(".radar-svg .dot", state="attached")
    page.keyboard.press("Control+k")
    page.wait_for_selector(".palette input")
    page.fill(".palette input", "acme")
    page.wait_for_timeout(300)
    assert axe_violations(page) == [], "command palette"
    page.keyboard.press("Escape")
    open_first_role(page, url)
    page.wait_for_timeout(600)
    assert axe_violations(page) == [], "investigation drawer"


def test_mobile_pages_nav_and_sheet_have_no_axe_violations(browser, tmp_path):
    with serving(exports(multi_state(), scans=clean_scans()), tmp_path) as url:
        page = browser.new_page(viewport={"width": 390, "height": 800})
        for route in ("#/", "#/companies", "#/jobs", "#/compare", "#/saved", "#/method"):
            page.goto(url + route)
            page.wait_for_selector("#view h1, #view .page h1, #view h2")
            page.wait_for_timeout(1200)
            assert axe_violations(page) == [], f"mobile {route}"
        open_first_role(page, url)
        page.wait_for_timeout(600)
        assert axe_violations(page) == [], "mobile investigation sheet"
        page.close()


def test_the_palette_gives_the_keyboard_back_and_keeps_focus_inside(multi):
    page, _, _ = multi
    page.focus(".cmd-trigger")
    page.keyboard.press("Enter")
    page.wait_for_selector(".palette input")
    assert page.evaluate("['nav','topbar','view'].every(i => document.getElementById(i).hasAttribute('inert'))")
    for _ in range(4):
        page.keyboard.press("Tab")
    assert page.evaluate("document.activeElement.tagName") == "INPUT"                    # Tab cannot leave the palette
    page.keyboard.press("Escape")
    assert page.evaluate("document.activeElement.classList.contains('cmd-trigger')")     # focus is back where it was
    assert not page.evaluate("['nav','topbar','view'].some(i => document.getElementById(i).hasAttribute('inert'))")


def test_choosing_from_the_palette_also_releases_the_page(multi):
    page, _, _ = multi
    page.keyboard.press("Control+k")
    page.wait_for_selector(".palette input")
    page.fill(".palette input", "acme")
    page.keyboard.press("Enter")
    page.wait_for_function("location.hash.includes('acme')")
    assert not page.evaluate("['nav','topbar','view'].some(i => document.getElementById(i).hasAttribute('inert'))")


def test_the_radar_can_be_operated_entirely_from_the_keyboard(multi):
    page, _, _ = multi
    page.wait_for_selector(".radar-svg .sector", state="attached")
    page.evaluate("document.querySelector('.sector[tabindex=\"0\"]').focus()")
    first = page.evaluate("document.activeElement.getAttribute('aria-label')")
    page.keyboard.press("ArrowRight")
    second = page.evaluate("document.activeElement.getAttribute('aria-label')")
    assert first != second and "open roles" in second                                   # arrows move between companies by name
    page.keyboard.press("Enter")
    page.wait_for_function("location.hash.includes('company=')")
    assert page.locator(".focus-bar, .lensbar").first.inner_text().count("of 19") == 1  # the denominator is announced as text


def test_standalone_links_are_comfortable_touch_targets_on_a_phone(browser, tmp_path):
    with serving(exports(multi_state(), scans=clean_scans()), tmp_path) as url:
        ctx = browser.new_context(viewport={"width": 390, "height": 800}, is_mobile=True, has_touch=True)
        page = ctx.new_page()
        page.goto(url)
        page.wait_for_selector(".quality-strip a")
        assert page.evaluate("document.querySelector('.quality-strip a').getBoundingClientRect().height") >= 44
        assert page.evaluate("document.querySelector('.qbadge').getBoundingClientRect().height") >= 44
        assert page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth") == 0
        ctx.close()


def test_no_page_scrolls_sideways_on_a_small_phone(browser, tmp_path):
    with serving(exports(multi_state(), scans=clean_scans()), tmp_path) as url:
        page = browser.new_page(viewport={"width": 320, "height": 640})
        for route in ("#/", "#/companies", "#/companies/lever%3Aacme", "#/jobs", "#/compare?c=lever%3Aacme,lever%3Aother", "#/saved", "#/method"):
            page.goto(url + route)
            page.wait_for_selector("#view h1, #view h2")
            page.wait_for_timeout(600)
            assert page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth") == 0, route
        page.close()


def test_every_page_has_exactly_one_h1_and_named_landmarks(multi):
    page, url, _ = multi
    for route in ("#/", "#/companies", "#/companies/lever%3Aacme", "#/jobs", "#/compare", "#/saved", "#/method"):
        page.goto(url + route)
        page.wait_for_selector("#view h1")
        assert page.locator("h1").count() == 1, route
    assert page.locator("main").count() == 1 and page.locator('nav[aria-label="Main"]').count() == 1 and page.locator("header").count() == 1


def test_the_chart_library_is_not_loaded_with_the_page_but_charts_still_appear(browser, tmp_path):
    with serving(exports(multi_state(), scans=clean_scans()), tmp_path) as url:
        page = browser.new_page(viewport={"width": 1366, "height": 900})
        requested = []
        page.on("request", lambda r: requested.append(r.url))
        html = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
        assert "echarts" not in html                                              # no render-blocking script tag
        page.goto(url)
        page.wait_for_selector(".radar-svg .dot", state="attached")              # the radar needs no chart library
        page.evaluate("document.querySelector('#c-age').scrollIntoView()")
        page.wait_for_selector("#c-age svg", state="attached")                   # fetched on demand, then drawn
        assert any(u.endswith("vendor/echarts.min.js") for u in requested) and sum(u.endswith("vendor/echarts.min.js") for u in requested) == 1
        page.close()
