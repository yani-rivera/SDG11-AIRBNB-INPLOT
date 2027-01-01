"""Read the places, leave out default points and duplicates, and give each its table column."""
from collections import defaultdict

import geopandas as gpd
import pandas as pd

from inplot import shared_points as SP

from .config import resolve

CONTACT = ["phones", "emails", "socials", "websites", "address"]


def read(cfg: dict) -> pd.DataFrame:
    df = pd.read_csv(resolve(cfg["inputs"]["places"]["path"]), encoding="utf-8-sig", low_memory=False)
    df = df.drop(columns=CONTACT, errors="ignore")
    return df[df.counted.astype(str).str.lower() == "true"]


def load(cfg: dict, df: pd.DataFrame) -> tuple[gpd.GeoDataFrame, dict]:
    lost = SP.missing(df, cfg["keep_points"])
    if lost:
        raise SystemExit(f"keep_points: no place is at {lost}. Copy the point as scripts/shared_points.py writes it")
    w, s, e, n = cfg["area"]["bbox"]
    m = cfg["area"]["margin_deg"]
    df = df[df.lon.between(w - m, e + m) & df.lat.between(s - m, n + m)].copy()
    stats = {"places_in_area": len(df)}

    default = SP.is_default(df, cfg["cleaning"]["default_point_min"], cfg["keep_points"])
    df = df[~default]
    df["column"] = assign_columns(df.label_path.fillna(""), cfg["columns"])
    g = gpd.GeoDataFrame(df, geometry=gpd.points_from_xy(df.lon, df.lat), crs=4326)
    g = g.to_crs(cfg["area"]["metric_crs"]).sort_values(["confidence", "id"], ascending=[False, True])
    unique = drop_duplicates(g, cfg["cleaning"]["duplicate_m"])
    stats |= {"left_out_default_point": int(default.sum()), "left_out_duplicate": len(g) - len(unique)}
    return unique.reset_index(drop=True), stats


def assign_columns(paths: pd.Series, rules: dict) -> pd.Series:
    out = pd.Series(None, index=paths.index, dtype=object)
    for column, patterns in rules.items():
        for pattern in patterns:
            out[out.isna() & paths.str.contains(pattern, regex=True)] = column
    return out


def drop_duplicates(g: gpd.GeoDataFrame, metres: float) -> gpd.GeoDataFrame:
    keep, seen = [], defaultdict(list)
    names = g.name.fillna("").str.casefold().str.strip()      # accents and Ñ stay as they are
    for i, name, column, point in zip(g.index, names, g["column"].fillna(""), g.geometry):
        if name and any(point.distance(p) <= metres for p in seen[(name, column)]):
            continue
        seen[(name, column)].append(point)
        keep.append(i)
    return g.loc[keep]
