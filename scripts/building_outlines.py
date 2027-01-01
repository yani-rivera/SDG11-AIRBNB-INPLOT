#!/usr/bin/env python3
"""building_outlines.py — which buildings have a good outline, and the file where you draw the missing ones in QGIS.

Usage (from the project root):
    python scripts/building_outlines.py
    python scripts/building_outlines.py --city SPS

It writes two files:
    catalogs/building_outlines_<city>.gpkg      layer "outlines", empty the first time. Draw here. It is yours: this script never changes it.
    output/outlines/positions_<city>.geojson    your buildings with the status of their outline (also as .csv, with links). Written again each time.

In QGIS: open both, and a satellite image. Edit the layer outlines and draw each building that is "not known". Copy its name from the
positions to the column building; in source write what you drew it from (e.g. "Google Satellite, seen 2026-12-28"). Save, and run this again.
"""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import geopandas as gpd  # noqa: E402

from inplot.downstairs.config import buildings, load  # noqa: E402
from inplot.roses import config, outlines  # noqa: E402
from inplot.source import Source, poster_config  # noqa: E402

SCRIPT, SCRIPT_VERSION = "building_outlines.py", "1.0.0"


def start_file(path: Path, crs) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    empty = gpd.GeoDataFrame({c: gpd.pd.Series([], dtype="str") for c in outlines.COLUMNS}, geometry=gpd.GeoSeries([], crs=crs), crs=crs)
    empty.to_file(path, layer=outlines.LAYER, driver="GPKG", geometry_type="MultiPolygon")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--city")
    a = ap.parse_args()
    src = Source(ROOT, poster_config(ROOT, "config/poster_map.json", a.city))
    cfg, dcfg = config.load("config/poster_roses.yaml", "building"), load("config/downstairs.yaml", src.city)
    crs = dcfg["area"]["metric_crs"]
    blds, out_of = buildings(dcfg, src.points)
    shapes = outlines.overture(cfg, src.city, crs)
    mine, notes = outlines.own(cfg, src.city, list(blds.building), crs)
    t = outlines.choose(cfg, blds, shapes, mine).drop(columns="row")
    path = outlines.own_file(cfg, src.city)
    new = not path.exists()
    if new:
        start_file(path, crs)

    at = blds.set_index("building").geometry.to_crs(4326)
    t["link"] = [f"https://www.google.com/maps?q={at[b].y:.6f},{at[b].x:.6f}&t=k&z=20" for b in t.building]
    folder = ROOT / "output/outlines"
    folder.mkdir(parents=True, exist_ok=True)
    order = {"not known": 0, "overture": 1, "yours": 2}
    t = t.sort_values(["status", "building"], key=lambda s: s.map(order) if s.name == "status" else s)
    t.to_csv(folder / f"positions_{src.city}.csv", index=False, encoding="utf-8-sig")
    gpd.GeoDataFrame(t, geometry=[at[b] for b in t.building], crs=4326).to_file(folder / f"positions_{src.city}.geojson", driver="GeoJSON")

    print(f"{SCRIPT} {SCRIPT_VERSION}: {src.city}\n")
    for r in t.itertuples():
        size = f"{r.m2:,.0f} m²" if r.m2 == r.m2 and r.m2 is not None else ""
        print(f"  {r.status:<10} {r.building:<28} {size if r.status != 'not known' else r.why}")
        if r.status == "not known":
            print(f"             {r.link}")
    for line in [*notes, *(f"not in this map: {x}" for x in out_of)]:
        print("  note:", line)
    n = int((t.status == "not known").sum())
    print(f"\n{n} to draw" if n else "\nevery building has an outline")
    print(f"  {'made, empty:' if new else 'yours, not changed:'} {path.relative_to(ROOT)}")
    print(f"  wrote {(folder / f'positions_{src.city}.geojson').relative_to(ROOT)}\n  wrote {(folder / f'positions_{src.city}.csv').relative_to(ROOT)}")


if __name__ == "__main__":
    main()
