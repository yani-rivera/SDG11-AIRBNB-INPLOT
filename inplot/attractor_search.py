"""Possible positions of the attractors among the Overture places. A person chooses; nothing is accepted here."""

from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd

from inplot.building_search import simple

USED = ["overture_release", "id", "name", "label_path", "confidence", "lat", "lon"]


def read_places(path: Path, bbox) -> pd.DataFrame:
    if not path.exists():
        raise SystemExit(f"not found: {path}")
    head = pd.read_csv(path, nrows=0, encoding="utf-8-sig").columns
    missing = set(USED) - set(head)
    if missing:
        raise SystemExit(f"{path.name} has no column {sorted(missing)}")
    d = pd.read_csv(path, usecols=USED, dtype=str, encoding="utf-8-sig").fillna("")
    for c in ("lat", "lon", "confidence"):
        d[c] = pd.to_numeric(d[c], errors="coerce")
    w, s, e, n = bbox
    return d[d["lon"].between(w, e) & d["lat"].between(s, n) & (d["name"] != "")].reset_index(drop=True)


def metres(d: pd.DataFrame) -> np.ndarray:
    g = gpd.GeoSeries(gpd.points_from_xy(d["lon"], d["lat"]), crs=4326).to_crs(32616)
    return np.c_[g.x, g.y]


def search(d: pd.DataFrame, rule: dict, same_spot_m: float, show: int) -> pd.DataFrame:
    """The best first: the exact name, then the expected type, then the one with most places of that name around it."""
    key = d["name"].map(simple)
    ways = [simple(w) for w in rule["any"]]
    has = pd.Series(False, index=d.index)
    for w in ways:
        has |= (" " + key + " ").str.contains(f" {w} ", regex=False)
    c = d[has].copy()
    if c.empty:
        return c
    c["exact"] = key[has].isin(ways)
    c["right_type"] = c["label_path"].str.contains(rule.get("type") or "$^", regex=True)
    xy = metres(c)
    c["same_name_near"] = [int((np.hypot(*(xy - p).T) <= same_spot_m).sum()) - 1 for p in xy]
    c["_length"] = c["name"].str.len()
    c = c.sort_values(["right_type", "exact", "same_name_near", "confidence", "_length"], ascending=[False, False, False, False, True], kind="stable")
    # one candidate per spot
    keep, spots = [], []
    for i, p in zip(c.index, metres(c)):
        if all(np.hypot(*(p - q)) > same_spot_m for q in spots):
            keep.append(i)
            spots.append(p)
    return c.loc[keep].head(show).drop(columns="_length")
