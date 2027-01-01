"""The places in each neighborhood of the map layer that has enough listings."""
import geopandas as gpd

from inplot import map_data as D
from inplot.downstairs import places

from . import count


def polygons(cfg: dict, pcfg: dict, src, root, crs) -> tuple[gpd.GeoDataFrame, list[str]]:
    """uid, name and shape of the neighborhoods with min_listings or more, counted as in the other posters."""
    months = D.periods(src.prices, pcfg)[0][1]
    n = D.listing_prices(src.prices.dropna(subset=["price"]), months, pcfg).query("uid != ''")["uid"].map(D.fix_code).value_counts()
    want = n[n >= cfg["min_listings"]].index
    g = D.load_polygons(D.gis_path(root, pcfg, pcfg["gis"]["file"]), pcfg).to_crs(crs)
    names = {D.fix_code(k): (v or k).split(" | ")[0] for k, v in src.labels.items()}
    notes = [f"{names.get(u, u)}: it is not in the map layer, so it is left out" for u in want if u not in set(g.uid)]
    g = g[g.uid.isin(want)].reset_index(drop=True)
    if g.empty:
        raise SystemExit(f"no neighborhood has {cfg['min_listings']} listings and a shape")
    g["building"] = [names.get(u, u) for u in g.uid]
    twice = g.building.duplicated(keep=False)
    g.loc[twice, "building"] = g.building[twice] + " (" + g.uid[twice] + ")"
    return g, notes


def load(cfg: dict, dcfg: dict, pcfg: dict, src, root, listed) -> tuple[list[dict], dict, list[str]]:
    g, notes = polygons(cfg, pcfg, src, root, dcfg["area"]["metric_crs"])
    wide = {**dcfg, "area": {**dcfg["area"], "bbox": g.to_crs(4326).total_bounds.tolist()}}      # all of them, also outside the study area
    found, stats = places.load(wide, listed)          # without the default points: many are the center of a neighborhood
    found = count.with_paths(found, cfg["groups"], cfg.get("move"))
    out = []
    for r in g.itertuples():
        got = found[found.intersects(r.geometry)].assign(in_it=True)
        km2 = r.geometry.area / 1e6
        out.append({"building": r.building, "label": r.building, "point": r.geometry.representative_point(), "done": {}, "shape": r.geometry,
                    "places": got, "tree": count.grow(got.path), "extra": {"SDG11UID": r.uid, "km2": round(km2, 3), "per_km2": round(len(got) / km2)}})
    return out, stats, notes
