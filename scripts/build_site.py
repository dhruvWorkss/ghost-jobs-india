"""Assemble the folder that GitHub Pages publishes: the frontend in web/ plus the exported data files.

    python scripts/build_site.py --data site/data --out _site

Dev-only files (the style guide) are left out. The build refuses to produce a site that is missing the entry page or any
of the five data files, so a broken deploy fails here instead of going live. Standard library only."""
import argparse
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEV_ONLY = {"styleguide.html"}
DATA_FILES = ("summary.json", "companies.json", "jobs.json", "trends.json", "events.json")


def build(web: Path, data: Path, out: Path) -> list[str]:
    missing = [f for f in DATA_FILES if not (data / f).is_file()]
    if missing:
        raise SystemExit(f"Cannot build: missing data files in {data}: {', '.join(missing)}")
    if not (web / "index.html").is_file():
        raise SystemExit(f"Cannot build: {web / 'index.html'} not found")
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(web, out, ignore=shutil.ignore_patterns(*DEV_ONLY))
    (out / "data").mkdir()
    for f in DATA_FILES:
        shutil.copy2(data / f, out / "data" / f)
    return sorted(str(p.relative_to(out)).replace("\\", "/") for p in out.rglob("*") if p.is_file())


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--web", default=str(ROOT / "web"))
    ap.add_argument("--data", default=str(ROOT / "site" / "data"))
    ap.add_argument("--out", default=str(ROOT / "_site"))
    a = ap.parse_args(argv)
    files = build(Path(a.web), Path(a.data), Path(a.out))
    print(f"Built {a.out}: {len(files)} files")
    return 0


if __name__ == "__main__":
    sys.exit(main())
