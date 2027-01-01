#!/usr/bin/env python3
"""get_footprints.py — once per city: the outlines of the buildings near yours, from Overture Maps.

Usage (from the project root):
    pip install overturemaps
    python scripts/get_footprints.py
    python scripts/get_footprints.py --city SPS --again

It downloads the part of the city where your buildings are, keeps only the outlines within 150 m of them, and writes
data/places/footprints_<city>.geojson. A new tower may not be there: draw it, with scripts/building_outlines.py.
"""
import argparse
import importlib.util
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import geopandas as gpd  # noqa: E402

from inplot.downstairs.config import buildings, load  # noqa: E402
from inplot.roses import config, outlines  # noqa: E402
from inplot.source import Source, poster_config  # noqa: E402

KEEP_M = 150


def download(box, release: str, path: Path) -> None:
    if importlib.util.find_spec("overturemaps") is None:
        sys.exit("overturemaps is not installed here. Run: pip install overturemaps")
    subprocess.run([sys.executable, "-m", "overturemaps", "download", "--bbox=" + ",".join(f"{v:.5f}" for v in box), "-f", "geojson",
                    "-t", "building", "-r", release, "-o", str(path)], check=True)


def near(every: gpd.GeoDataFrame, blds: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    g = every[["id", "geometry"]].to_crs(blds.crs)
    return g[g.intersects(blds.buffer(KEEP_M).union_all())].to_crs(4326)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--city")
    ap.add_argument("--again", action="store_true", help="replace the file that is already here")
    a = ap.parse_args()
    src = Source(ROOT, poster_config(ROOT, "config/poster_map.json", a.city))
    cfg, dcfg = config.load("config/poster_roses.yaml", "building"), load("config/downstairs.yaml", src.city)
    out = outlines.file_of(cfg, src.city)
    if out.exists() and not a.again:
        sys.exit(f"{out} is already here. To replace it, add --again")
    blds, _ = buildings(dcfg, src.points)
    box = blds.buffer(KEEP_M).to_crs(4326).total_bounds
    with tempfile.TemporaryDirectory() as tmp:
        file = Path(tmp) / "buildings.geojson"
        print(f"downloading outlines, release {cfg['release']} (it can take some minutes)")
        download(box, cfg["release"], file)
        g = near(gpd.read_file(file), blds)
    if g.empty:
        sys.exit("no outlines near the buildings")
    out.parent.mkdir(parents=True, exist_ok=True)
    g.to_file(out, driver="GeoJSON")
    print(f"  wrote {out} ({len(g):,} outlines)")


if __name__ == "__main__":
    main()
