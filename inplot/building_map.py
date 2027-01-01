"""Buildings on the poster: which neighborhood each one is in, and where to draw it."""

from pathlib import Path

import geopandas as gpd
import pandas as pd

from inplot.map_data import fix_code

NOT_YET = {"no", "n", "false", "0"}


def complexes(path: Path, names: dict | None) -> list[str]:
    """Buildings whose kind is "complex": a group of low buildings, not a tower."""
    if not path.exists():
        return []
    t = pd.read_csv(path, dtype=str, encoding="utf-8-sig").fillna("")
    if "kind" not in t.columns:
        return []
    b = t.loc[t["kind"].str.strip().str.lower().isin({"complex", "complejo"}), "building"].map(fix_code)
    return sorted(set(b.replace({fix_code(k): fix_code(v) for k, v in (names or {}).items()})))


def why_approximate(old: pd.DataFrame, counts: pd.Series, exact, least: int, name: str) -> None:
    """Say what each building needs for its exact position."""
    rows = old.set_index("building")
    for b in counts[counts >= least].index.difference(list(exact)):
        if b not in rows.index:
            print(f"approximate: {b} (not in {name}: export again)")
            continue
        r = rows.loc[b]
        lat, lon = r["lat"].strip(), r["lon"].strip()
        reason = "lat and lon are empty" if not lat and not lon else "lat is empty" if not lat else "lon is empty" if not lon \
            else f"checked says {r['checked']!r}"
        print(f"approximate: {b} ({name}: {reason})")


def positions(path: Path, counts: pd.Series, home: dict, labels: dict, names: dict | None = None, least: int = 5) -> pd.DataFrame:
    """The checked positions. They are only read here: they are filled in and corrected in the Airbnb project."""
    old = pd.read_csv(path, dtype=str, encoding="utf-8-sig").fillna("")
    p = old[(old["lat"].str.strip() != "") & (old["lon"].str.strip() != "")
            & ~old["checked"].str.strip().str.lower().isin(NOT_YET)].copy()
    for c in ("lat", "lon"):
        p[c] = pd.to_numeric(p[c].str.strip(), errors="coerce")
    bad = p[p["lat"].isna() | p["lon"].isna() | ~p["lat"].between(12, 18) | ~p["lon"].between(-90, -82)]
    if len(bad):
        raise SystemExit(f"check lat and lon in {path.name} (Tegucigalpa is about 14.08, -87.20): {bad['building'].tolist()}")
    left = sorted(set(p["building"]) - set(counts.index)) if len(counts) else []
    if left:
        print(f"WARNING: {path.name} has a position for {left}, but no building is called that now. If you changed the display "
              "name, change it there too")
    no_source = p.loc[p["source"].str.strip() == "", "building"].tolist()
    if no_source:
        print(f"WARNING: positions without a source in {path.name}: {no_source}")
    p = p.drop_duplicates("building", keep="last").set_index("building")
    why_approximate(old, counts, p.index, least, path.name)
    return p


def to_points(t: pd.DataFrame, pos: pd.DataFrame, home: dict, polys: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """One point per building: its own position, else a point inside its neighborhood (position = approximate)."""
    inside = polys.set_index("uid").geometry.representative_point()
    exact = gpd.GeoSeries.from_xy(pos["lon"], pos["lat"], crs=4326).set_axis(pos.index).to_crs(polys.crs)
    geo, how = [], []
    for b in t["uid"]:
        geo.append(exact.get(b) if b in exact.index else inside.get(home.get(b)))
        how.append("exact" if b in exact.index else "approximate")
    m = gpd.GeoDataFrame(t.assign(position=how, SDG11UID=[home.get(b, "") for b in t["uid"]]), geometry=geo, crs=polys.crs)
    lost = m.loc[m.geometry.isna(), "uid"].tolist()
    if lost:
        print(f"WARNING: buildings with no position and no neighborhood on the map: {lost}")
    return m[m.geometry.notna()].reset_index(drop=True)
