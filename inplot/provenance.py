"""The record of each poster: what made it, from which tables, and when."""

import json
import platform
from datetime import datetime, timezone
from pathlib import Path

from inplot import __version__


def base_record(script: str, version: str, src) -> dict:
    m = src.manifest
    return {"project": "SDG11-AIRBNB-INPLOT", "project_version": __version__, "script": script, "script_version": version,
            "finished_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "python": platform.python_version(), "city": src.city,
            "input": {k: m[k] for k in ("project", "script", "script_version", "exported_utc", "format", "files", "read_from")}}


def write_provenance(rec: dict, folder: Path, stem: str) -> Path:
    path = folder / f"{stem}_provenance.json"
    path.write_text(json.dumps(rec, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    return path
