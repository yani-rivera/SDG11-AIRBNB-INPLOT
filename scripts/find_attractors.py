#!/usr/bin/env python3
"""find_attractors.py — propose the position of each attractor (malls, university, Embassy) from the Overture places.

Usage (from the project root):
    python scripts/find_attractors.py                                      # list the candidates, with a link to each
    python scripts/find_attractors.py --accept "Multiplaza=1" "City Mall=2"  # save the ones you have checked on the map

The first command changes nothing. The second writes your choice to catalogs/focus_points.csv with checked = yes, and keeps
the earlier file as focus_points.csv.bak. The words of the titles stay in catalogs/attractors.csv, which is not touched.
Settings: config/attractor_places.json.
"""
import argparse
import hashlib
import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path = [p for p in sys.path if Path(p or ".").resolve() != Path(__file__).resolve().parent]
sys.path.insert(0, str(ROOT))

from inplot import attractor_search as A  # noqa: E402
from inplot import focus as F  # noqa: E402

SCRIPT, SCRIPT_VERSION = "find_attractors.py", "2.0.0"


def link(lat, lon):
    return f"https://www.openstreetmap.org/?mlat={lat}&mlon={lon}#map=18/{lat}/{lon}"


def number(s):
    return pd.to_numeric(s, errors="coerce")


def propose(cfg, points):
    places = A.read_places(ROOT / cfg["places_file"], cfg["bbox"])
    print(f"{len(places):,} Overture places around Tegucigalpa\n")
    known = points.set_index("name")
    out = []
    for name, rule in cfg["names"].items():
        now = known.loc[name] if name in known.index else None
        has = now is not None and pd.notna(number(now["lat"])) and pd.notna(number(now["lon"]))
        print(f"{name}   " + (f"now: {now['lat']}, {now['lon']}, checked = {now['checked'] or 'empty'}" if has else "no position yet"))
        c = A.search(places, rule, cfg["same_spot_m"], cfg["show"])
        if c.empty:
            print("   nothing with that name\n")
            continue
        if has:
            here = A.metres(pd.DataFrame({"lat": [float(now["lat"])], "lon": [float(now["lon"])]}))[0]
            c["from_current_m"] = np.hypot(*(A.metres(c) - here).T).round()
        for k, (_, r) in enumerate(c.iterrows(), 1):
            extra = f", {r['same_name_near']} more with that name around it" if r["same_name_near"] else ""
            extra += f", {r['from_current_m']:.0f} m from the current one" if has else ""
            print(f"   {k}. {r['name']} ({r['label_path'].split(' > ')[-1] or 'no type'}{extra})\n      {link(r['lat'], r['lon'])}")
            out.append({"attractor": name, "number": k, **r.to_dict(), "link": link(r["lat"], r["lon"])})
        print()
    if not out:
        sys.exit("no candidates; check 'names' in config/attractor_places.json")
    path = ROOT / cfg["candidates"]
    path.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(out).to_csv(path, index=False, encoding="utf-8-sig")
    src = ROOT / cfg["places_file"]
    (path.parent / "find_attractors_provenance.json").write_text(json.dumps({
        "script": SCRIPT, "script_version": SCRIPT_VERSION, "finished_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "places": {"path": cfg["places_file"], "obtained_from": cfg["obtained_from"], "sha256": hashlib.sha256(src.read_bytes()).hexdigest()},
        "settings": cfg}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Nothing was changed. Open the links and save the right ones, for example:\n"
          f'    python scripts/find_attractors.py --accept "{out[0]["attractor"]}={out[0]["number"]}"')


def accept(cfg, points, target, choices):
    path = ROOT / cfg["candidates"]
    if not path.exists():
        sys.exit("run it first without --accept, to list the candidates")
    c = pd.read_csv(path, dtype=str, encoding="utf-8-sig").fillna("")
    done = []
    for x in choices:                                # check all of them before changing the file
        name, _, k = x.rpartition("=")
        r = c[(c["attractor"].str.casefold() == name.strip().casefold()) & (c["number"] == k.strip())]
        if r.empty:
            sys.exit(f"{x!r} is not in the list. Write it like \"Multiplaza=1\"; attractors: {', '.join(c['attractor'].unique())}")
        done.append(r.iloc[0])
    for r in done:
        i = points.index[points["name"] == r["attractor"]]
        if i.empty:
            points.loc[len(points)] = {k: "" for k in points.columns} | {"name": r["attractor"], "query": r["attractor"]}
            i = points.index[-1:]
        points.loc[i, ["lat", "lon", "source", "checked"]] = [r["lat"], r["lon"], f"Overture Maps {r['overture_release']}, {r['name']}, {r['id']}", "yes"]
        print(f"{r['attractor']}: {r['name']}, {r['lat']}, {r['lon']}")
    if target.exists():
        shutil.copy(target, target.with_name(target.name + ".bak"))
    points.to_csv(target, index=False, encoding="utf-8-sig")
    print(f"saved in {target.relative_to(ROOT)}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default="config/attractor_places.json")
    ap.add_argument("--accept", nargs="+", metavar="NAME=NUMBER")
    a = ap.parse_args()
    cfg = json.loads((ROOT / a.config).read_text(encoding="utf-8-sig"))
    pcfg = json.loads((ROOT / cfg["poster_config"]).read_text(encoding="utf-8-sig"))
    target = ROOT / pcfg["points"]
    points = F.points(target, pcfg["places"])
    if a.accept:
        accept(cfg, points, target, a.accept)
    else:
        propose(cfg, points)


if __name__ == "__main__":
    main()
