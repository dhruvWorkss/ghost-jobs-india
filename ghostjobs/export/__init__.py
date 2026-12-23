"""Versioned JSON exports for the frontend: build, validate against JSON Schema, write.

    python -m ghostjobs.export --data data --out site/data --require-fresh
"""
import json
import os
from pathlib import Path

from .build import SCHEMA_VERSION, build_all

SCHEMA_DIR = Path(__file__).parent / "schemas"
FILES = ("summary", "companies", "jobs", "trends", "events")


class ExportError(Exception):
    pass


def schema(name: str) -> dict:
    return json.loads((SCHEMA_DIR / f"{name}.schema.json").read_text(encoding="utf-8"))


def validate(name: str, payload) -> None:
    """Raise ExportError (with readable messages) if `payload` does not match the named schema."""
    try:
        from jsonschema import Draft202012Validator
    except ImportError as e:                      # only the exporter needs it; the collector stays standard-library only
        raise ExportError("The 'jsonschema' package is required to validate exports: pip install jsonschema") from e
    errors = sorted(Draft202012Validator(schema(name)).iter_errors(payload), key=lambda e: list(e.absolute_path))
    if errors:
        lines = [f"{name}: {'/'.join(str(p) for p in e.absolute_path) or '(root)'}: {e.message[:160]}" for e in errors[:5]]
        raise ExportError("Export does not match its schema:\n  " + "\n  ".join(lines))


def write_all(payloads: dict, out_dir: Path) -> list[Path]:
    """Validate everything first, then write. If any file is invalid, nothing is written."""
    for name in FILES:
        validate(name, payloads[name])
    out_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for name in FILES:
        path = out_dir / f"{name}.json"
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(payloads[name], ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
        os.replace(tmp, path)
        written.append(path)
    return written


__all__ = ["SCHEMA_VERSION", "build_all", "validate", "write_all", "schema", "ExportError", "FILES"]
