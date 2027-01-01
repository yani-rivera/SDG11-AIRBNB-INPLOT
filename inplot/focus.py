"""The place in the centre of the petals: its position, and where the listings are, seen from it."""

import json
import time
import urllib.parse
import urllib.request
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
from shapely.geometry import Point

COLUMNS = ["name", "query", "lat", "lon", "source", "checked"]
NOT_YET = {"no", "n", "false", "0"}


def points(path: Path, places: dict) -> pd.DataFrame:
    """The positions catalog; places of the config that are not there yet are added. Filled rows are never changed."""
    t = pd.read_csv(path, dtype=str, encoding="utf-8-sig").fillna("") if path.exists() else pd.DataFrame(columns=COLUMNS)
    if not {"name", "lat", "lon"} <= set(t.columns):
        raise SystemExit(f"{path.name} needs the columns name, lat and lon")
    for c in COLUMNS:
        if c not in t.columns:
            t[c] = ""
    new = [{"name": n, "query": p.get("query", n), "lat": str(p.get("lat") or ""), "lon": str(p.get("lon") or ""),
            "source": p.get("source", ""), "checked": ""} for n, p in places.items() if n not in set(t["name"])]
    if new:
        t = pd.concat([t, pd.DataFrame(new)], ignore_index=True)
        path.parent.mkdir(parents=True, exist_ok=True)
        t.to_csv(path, index=False, encoding="utf-8-sig")
        print(f"{path.name}: {len(new)} places added")
    return t


def find(path: Path, t: pd.DataFrame, s: dict):
    """Looks up the places without a position in OpenStreetMap, and writes them with checked = no."""
    day = pd.Timestamp.now(tz="UTC").strftime("%Y-%m-%d")
    for i, r in t[(t["lat"].str.strip() == "") | (t["lon"].str.strip() == "")].iterrows():
        q = urllib.parse.urlencode({"q": r["query"] or r["name"], "format": "json", "limit": 1, "viewbox": s["viewbox"], "bounded": 1})
        try:
            with urllib.request.urlopen(urllib.request.Request(f"{s['url']}?{q}", headers={"User-Agent": s["user_agent"]}), timeout=30) as f:
                hit = json.load(f)
        except (OSError, ValueError) as e:
            raise SystemExit(f"could not reach OpenStreetMap: {e}. Try again in a few minutes") from None
        if not hit:
            print(f"{r['name']}: NOT FOUND, type lat and lon by hand")
        else:
            h = hit[0]
            t.loc[i, ["lat", "lon", "source", "checked"]] = [h["lat"], h["lon"], f"OpenStreetMap {h.get('osm_type', '')}/{h.get('osm_id', '')}, {day}, ODbL", "no"]
            print(f"{r['name']}: {h['display_name']}\n    https://www.openstreetmap.org/?mlat={h['lat']}&mlon={h['lon']}#map=17/{h['lat']}/{h['lon']}")
        time.sleep(1.1)                              # one request per second, as OpenStreetMap asks
    t.to_csv(path, index=False, encoding="utf-8-sig")
    print(f"\nOpen each link. If the place is right, change checked to yes in {path}; if not, correct lat and lon.")


def centre(t: pd.DataFrame, name: str, path: Path, crs) -> tuple[Point, dict]:
    r = t[t["name"].str.casefold() == name.casefold()]
    if r.empty:
        raise SystemExit(f"no place called {name!r}. Places: {', '.join(t['name'])}. Add yours to 'places' in the config")
    r = r.iloc[0]
    if not r["lat"].strip() or not r["lon"].strip():
        raise SystemExit(f"{r['name']} has no position yet. Run: python scripts/poster_petals.py --find   or fill lat and lon in {path}")
    if r["checked"].strip().lower() in NOT_YET:
        raise SystemExit(f"{r['name']} is not checked yet: open its link, and change checked to yes in {path}")
    try:
        lat, lon = float(r["lat"]), float(r["lon"])
    except ValueError:
        raise SystemExit(f"{r['name']}: lat and lon must be numbers in {path}") from None
    if not (12 < lat < 18 and -90 < lon < -82):
        raise SystemExit(f"{r['name']}: check lat and lon in {path} (Tegucigalpa is about 14.08, -87.20)")
    if not r["checked"].strip():
        print(f"WARNING: nobody has checked the position of {r['name']} ({lat}, {lon}); see {path}")
    return gpd.GeoSeries([Point(lon, lat)], crs=4326).to_crs(crs).iloc[0], {k: r[k] for k in COLUMNS}


def locate(listings: pd.DataFrame, polys, building_of: dict, exact: gpd.GeoSeries, c: Point, n_petals: int) -> pd.DataFrame:
    """Adds to each listing: how its place is known, distance (km) and petal. In the centre's own neighborhood a listing
    without a building has no direction (petal = -1)."""
    d = listings.copy()
    inside = polys.set_index("uid").geometry
    mid = inside.representative_point()
    b = d["listing_id"].map(building_of)
    d["how"] = np.where(b.isin(exact.index), "building", np.where(d["uid"].isin(mid.index) & (d["uid"] != ""), "neighborhood", ""))
    pt = [exact[x] if h == "building" else mid[u] if h else None for x, h, u in zip(b, d["how"], d["uid"])]
    d["x"], d["y"] = [p.x if p else np.nan for p in pt], [p.y if p else np.nan for p in pt]
    dx, dy = d["x"] - c.x, d["y"] - c.y
    d["km"] = np.hypot(dx, dy) / 1000
    w = 360 / n_petals
    petal = (np.floor((np.degrees(np.arctan2(dx, dy)) + w / 2) / w) % n_petals)
    home = set(inside.index[inside.covers(c)]) - {""}
    own = d["how"].eq("neighborhood") & d["uid"].isin(home)
    d["petal"] = petal.where(d["how"] != "").mask(own, -1).astype("Int64")
    d.loc[own, "km"] = 0.0
    return d


def leave_out(listings: pd.DataFrame, names: list[str], labels: dict, building_of: dict) -> tuple[pd.DataFrame, list[tuple[str, int]]]:
    """Without the listings of these neighborhoods or buildings (any of their names; 'Colonia' and 'Torre' can be left out)."""
    def key(s):
        s = str(s).casefold().strip()
        return next((s[len(p):] for p in ("colonia ", "residencial ", "torre ") if s.startswith(p)), s)
    building = listings["listing_id"].map(building_of).fillna("")
    drop, left = pd.Series(False, index=listings.index), []
    for name in names:
        uids = {u for u, all_names in labels.items() if key(name) in [key(x) for x in str(all_names).split(" | ")] or name == u}
        hit = listings["uid"].isin(uids - {""}) | building.map(key).eq(key(name))
        if not hit.any():
            raise SystemExit(f"--without: no apartment is in {name!r}. Buildings: {', '.join(sorted(set(building) - {''}))}. Or a neighborhood, as written in the posters")
        left.append((name, int(hit.sum())))
        drop |= hit
    return listings[~drop].reset_index(drop=True), left


def petals(d: pd.DataFrame, n_petals: int, min_n: int) -> pd.DataFrame:
    g = d[d["petal"].ge(0).fillna(False)].groupby("petal")["price"]
    t = g.agg(n="size", median="median").reindex(range(n_petals))
    t["n"] = t["n"].fillna(0).astype(int)
    t.loc[t["n"] < min_n, "median"] = np.nan
    return t


def main_places(d: pd.DataFrame, n_petals: int, column: str, names: dict, most: int, least: int) -> list[list[str]]:
    """The places of this column (uid or building) with most listings in each direction: at most this many, with `least` or more in it."""
    g = d[d["petal"].ge(0).fillna(False) & d[column].fillna("").ne("")].groupby(["petal", column]).size()
    out = []
    for k in range(n_petals):
        v = g.loc[k].sort_values(ascending=False, kind="stable") if k in g.index.get_level_values(0) else {}
        out.append([names.get(u, u) for u, n in v.items() if n >= least][:most])
    return out


def spots(d: pd.DataFrame, names) -> dict:
    """The real place of the buildings that are named: name -> x, y and km from the centre. Only those with a position of their own."""
    wanted = {q for x in names for q in x}
    g = d[d["how"].eq("building") & d["building"].isin(wanted)].drop_duplicates("building")
    return {r.building: (r.x, r.y, r.km) for r in g.itertuples()}


def frame(d: pd.DataFrame, c: Point, half: float | None) -> tuple:
    """A square around the centre with 95 of every 100 listings; half (metres) = that size instead."""
    if half:
        return c.x - half, c.y - half, c.x + half, c.y + half
    p = d[d["how"] != ""]
    half = max(np.maximum((p["x"] - c.x).abs(), (p["y"] - c.y).abs()).quantile(.95) * 1.1 + 300, 1500)
    return c.x - half, c.y - half, c.x + half, c.y + half


def on_the_line(d: pd.DataFrame, c: Point, n_petals: int, share: float = 0.05, degrees: float = 3) -> list[tuple]:
    """Neighborhoods with many listings that sit almost on the line between two petals: a small move changes both."""
    w, out = 360 / n_petals, []
    g = d[d["how"].eq("neighborhood") & d["petal"].ge(0).fillna(False)].groupby("uid")
    for uid, r in g:
        a = np.degrees(np.arctan2(r["x"].iloc[0] - c.x, r["y"].iloc[0] - c.y)) % 360
        gap = abs((a + w / 2) % w)
        if min(gap, w - gap) < degrees and len(r) >= share * len(d):
            low = int(np.floor((a + w / 2 - degrees) / w) % n_petals)
            out.append((uid, len(r), low, (low + 1) % n_petals))
    return out


def named_in_titles(d: pd.DataFrame, titles: pd.DataFrame, promise: str, km: float) -> dict | None:
    """How many in 100 titles name the place: near it, farther out and in the whole city. None if the catalog lacks it."""
    if promise not in titles.columns:
        return None
    m = d.astype({"listing_id": str}).merge(titles[["id", promise]].astype({"id": str}), left_on="listing_id", right_on="id")
    on = m[m["how"] != ""]
    near, far = on.loc[on["km"] < km, promise], on.loc[on["km"] >= km, promise]
    if not len(near) or not len(far) or not m[promise].any():
        return None
    return {"n": int(m[promise].sum()), "city": m[promise].mean() * 100, "near": near.mean() * 100, "far": far.mean() * 100,
            "near_n": len(near), "far_n": len(far)}


def bands(d: pd.DataFrame, limits: list, lab: dict) -> list[tuple[str, pd.Series]]:
    """[(name, prices)] by distance."""
    e = [0, *limits, np.inf]
    out = []
    for a, b in zip(e, e[1:]):
        key = "band_first" if a == 0 else "band_last" if b == np.inf else "band"
        out.append((lab[key].format(a=a, b=b), d.loc[d["km"].ge(a) & d["km"].lt(b), "price"]))
    return out
