#!/usr/bin/env python3
"""setup_from_airbnb.py — run once: bring your own settings from the Airbnb project (map layers, style, logo, wages, landmarks).

Usage (from the project root):
    python scripts/setup_from_airbnb.py                               # the project is beside this one
    python scripts/setup_from_airbnb.py --project /path/SDG11-TGU-AIRBNB
    python scripts/setup_from_airbnb.py --again                       # replace what was brought before

It only reads the Airbnb project. The map layers stay where they are; the config points to them.
"""
import argparse
import json
import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project", default="../SDG11-TGU-AIRBNB")
    ap.add_argument("--again", action="store_true")
    a = ap.parse_args()
    old = (ROOT / a.project).resolve()
    source = old / "config/aggregate/poster_map.json"
    if not source.exists():
        sys.exit(f"not found: {source}\nSay where the project is with --project")
    target = ROOT / "config/poster_map.json"
    if target.exists() and not a.again:
        sys.exit("config/poster_map.json is already here. To replace it and the other files, add --again")

    cfg = json.loads(source.read_text(encoding="utf-8-sig"))
    for k in ("aggregation_config", "exclusions", "catalog"):      # settled by the export
        cfg.pop(k, None)
    for k in ("points", "names", "chart_config"):
        cfg.get("building", {}).pop(k, None)
    folder = Path(cfg["gis"]["folder"]).expanduser()
    if not folder.is_absolute():
        cfg["gis"]["folder"] = Path(os.path.relpath(old / folder, ROOT)).as_posix()
    attractors = json.loads((ROOT / "config/poster_attractors.json").read_text(encoding="utf-8"))
    files = {cfg["palette"]["library"]: "catalogs/palettes_custom.yaml", cfg.get("wages", "config/wages.json"): "config/wages.json",
             "catalogs/focus_points.csv": "catalogs/focus_points.csv", attractors["places_file"]: attractors["places_file"]}
    logo = (cfg.get("signature") or {}).get("logo")
    if logo:
        files[logo] = f"config/{Path(logo).name}"
        cfg["signature"]["logo"] = files[logo]
    cfg["palette"]["library"], cfg["wages"] = "catalogs/palettes_custom.yaml", "config/wages.json"
    new = {"_about": "Common settings of every poster. city: the one drawn without --city. Another city: \"cities\": {\"SPS\": {\"gis\": {...}}}, with "
                     "its own map layers; any other setting can go there too.", "city": "TGU", "input": "data/input/{city}", **cfg, "cities": cfg.get("cities", {})}
    target.write_text(json.dumps(new, ensure_ascii=False, indent=2), encoding="utf-8")
    print("wrote config/poster_map.json")
    for a_, b in files.items():
        if not (old / a_).exists():
            print(f"  not found, left out: {a_}")
            continue
        (ROOT / b).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(old / a_, ROOT / b)
        print(f"  copied {b}")


if __name__ == "__main__":
    main()
