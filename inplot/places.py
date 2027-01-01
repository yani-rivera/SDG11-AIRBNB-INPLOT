"""The Overture places: read, cleaned and put into groups; and how many there are around some points."""

from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
from shapely import STRtree
from shapely.geometry import Point

from inplot import shared_points as SP
from inplot.building_search import simple

USED = ["name", "label_path", "confidence", "counted", "lat", "lon"]


def read(path: Path, cfg: dict, box, crs, keep=()) -> tuple[gpd.GeoDataFrame, dict]:
    """Places of the groups inside box (metres). Returns also how many were left out, and why."""
    if not path.exists():
        raise SystemExit(f"not found: {path}\nIt comes from {cfg['obtained_from']}")
    missing = set(USED) - set(pd.read_csv(path, nrows=0, encoding="utf-8-sig").columns)
    if missing:
        raise SystemExit(f"{path.name} has no column {sorted(missing)}")
    d = pd.read_csv(path, usecols=USED, dtype=str, encoding="utf-8-sig").fillna("")
    d = d[d["counted"].str.upper() == "TRUE"]
    for c in ("lat", "lon", "confidence"):
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d = d.dropna(subset=["lat", "lon"])
    g = gpd.GeoDataFrame(d, geometry=gpd.points_from_xy(d["lon"], d["lat"]), crs=4326).to_crs(crs)
    g = g.cx[box[0]:box[2], box[1]:box[3]]
    default = SP.is_default(g, cfg["default_point_min"], keep)
    kept = g[~default].copy()
    kept["group"] = ""
    for name, rule in cfg["groups"].items():
        for p in rule["patterns"]:
            kept.loc[(kept["group"] == "") & kept["label_path"].str.contains(p, regex=True), "group"] = name
    kept = kept[kept["group"] != ""]
    one = unique(kept, cfg["duplicate_m"])
    return one.reset_index(drop=True), {"default_point": int(default.sum()), "duplicate": len(kept) - len(one)}


def unique(g: gpd.GeoDataFrame, metres: float) -> gpd.GeoDataFrame:
    """The same name and group within this distance = one place."""
    seen, keep = {}, []
    g = g.sort_values("confidence", ascending=False, kind="stable")
    for i, n, k, p in zip(g.index, g["name"].map(simple), g["group"], g.geometry):
        if n and any(p.distance(q) <= metres for q in seen.get((n, k), [])):
            continue
        seen.setdefault((n, k), []).append(p)
        keep.append(i)
    return g.loc[keep]


def around(xy, places: gpd.GeoDataFrame, metres: float, groups) -> pd.DataFrame:
    """For each point (x, y), how many places of each group are nearer than this."""
    tree, kind = STRtree(places.geometry.values), places["group"].to_numpy()
    pts = [Point(p) for p in xy]
    a, b = tree.query(pts, predicate="dwithin", distance=metres)
    out = pd.DataFrame(0, index=range(len(pts)), columns=list(groups))
    if len(a):
        t = pd.crosstab(a, kind[b])
        out.loc[t.index, t.columns] = t.to_numpy()
    return out.assign(all=out.sum(axis=1))


def random_points(polys: gpd.GeoSeries, n: int, seed: int = 7) -> np.ndarray:
    """Points at random inside the neighborhoods, the same every time."""
    area, rng = polys.union_all(), np.random.default_rng(seed)
    x0, y0, x1, y1 = area.bounds
    out = np.empty((0, 2))
    while len(out) < n:
        c = rng.uniform((x0, y0), (x1, y1), (n * 5, 2))
        out = np.r_[out, c[gpd.GeoSeries(gpd.points_from_xy(*c.T)).within(area).to_numpy()]]
    return out[:n]
