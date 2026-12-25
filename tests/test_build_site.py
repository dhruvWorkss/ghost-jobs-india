import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("build_site", ROOT / "scripts" / "build_site.py")
build_site = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build_site)


def fake_data(tmp_path, skip=()):
    d = tmp_path / "data"
    d.mkdir()
    for f in build_site.DATA_FILES:
        if f not in skip:
            (d / f).write_text(json.dumps({"schema_version": 1}), encoding="utf-8")
    return d


def test_the_published_site_is_the_frontend_plus_data_and_nothing_dev_only(tmp_path):
    files = build_site.build(ROOT / "web", fake_data(tmp_path), tmp_path / "out")
    assert "index.html" in files and "js/main.js" in files and "vendor/echarts.min.js" in files
    assert all(f"data/{f}" in files for f in build_site.DATA_FILES)
    assert "styleguide.html" not in files
    assert not any(f.startswith(("memes/", "node_modules/")) for f in files)


def test_it_refuses_to_build_without_every_data_file(tmp_path):
    with pytest.raises(SystemExit, match="missing data files.*trends.json"):
        build_site.build(ROOT / "web", fake_data(tmp_path, skip=("trends.json",)), tmp_path / "out")


def test_it_replaces_a_previous_build_instead_of_mixing_with_it(tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    (out / "stale.html").write_text("old")
    build_site.build(ROOT / "web", fake_data(tmp_path), out)
    assert not (out / "stale.html").exists()
