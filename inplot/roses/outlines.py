"""Which outline is each building's: first yours, then the one of Overture under its position. A neighbour's outline is never taken in silence."""
import geopandas as gpd
import pandas as pd

from inplot.downstairs.config import resolve
from inplot.map_data import fix_code

LAYER, COLUMNS = "outlines", ("building", "source", "obtained")


def file_of(cfg: dict, city: str):
    return resolve(cfg["footprints"].format(city=city))


def own_file(cfg: dict, city: str):
    return resolve(cfg["own_outlines"].format(city=city))


def clean(g, crs):
    g = g[g.geometry.notna() & ~g.geometry.is_empty].to_crs(crs)
    g = g[g.geometry.geom_type.isin(["Polygon", "MultiPolygon"])].reset_index(drop=True)
    return g.assign(geometry=g.geometry.make_valid())


def overture(cfg: dict, city: str, crs) -> gpd.GeoDataFrame:
    path = file_of(cfg, city)
    if not cfg.get("obtained_from"):
        raise SystemExit("poster_roses.yaml: building.obtained_from is empty. Write where the footprints came from")
    if not path.exists():
        raise SystemExit(f"the outlines of the buildings are not here yet: {path}\nRun this once: python scripts/get_footprints.py")
    return clean(gpd.read_file(path), crs)


def own(cfg: dict, city: str, names, crs) -> tuple[gpd.GeoDataFrame, list[str]]:
    """The ones drawn by hand, one row per building (several pieces are joined)."""
    path, none = own_file(cfg, city), gpd.GeoDataFrame({c: [] for c in COLUMNS}, geometry=[], crs=crs)
    if not path.exists():
        return none, []
    g = gpd.read_file(path, layer=LAYER)
    if "building" not in g.columns:
        raise SystemExit(f"{path.name}: layer {LAYER} needs a column called building")
    g = clean(g.assign(**{c: g[c].fillna("").astype(str).str.strip() if c in g else "" for c in COLUMNS}), crs)
    if g.empty:
        return none, []
    known, notes = {fix_code(n).casefold(): n for n in names}, []
    g["name"] = g["building"].map(lambda b: known.get(fix_code(b).casefold()))
    for b in sorted(set(g.loc[g["name"].isna(), "building"])):
        notes.append(f"{path.name}: {b or 'an outline without a name'!r} is not a building of this map. The names are: {', '.join(sorted(names))}")
    g = g[g["name"].notna()].assign(building=lambda d: d["name"])
    for b in sorted(set(g.loc[g["source"] == "", "building"])):
        notes.append(f"{path.name}: {b} has no source. Write what you drew it from, e.g. the satellite image and its date")
    if g.empty:
        return none, notes
    return g[[*COLUMNS, "geometry"]].dissolve("building", as_index=False), notes


def choose(cfg: dict, blds, shapes, mine) -> pd.DataFrame:
    """One row per building: status (yours, overture, not known), why, its row in shapes or in mine, m2, and how far its position is."""
    yours, rows = {r.building: i for i, r in mine.iterrows()}, []
    for b in blds.itertuples():
        row = {"building": b.building, "status": "not known", "why": "", "row": None, "m2": None, "metres_away": None}
        if b.building in yours:
            g = mine.geometry.loc[yours[b.building]]
            rows.append({**row, "status": "yours", "row": yours[b.building], "m2": round(g.area), "metres_away": round(g.distance(b.geometry), 1)})
            continue
        away = shapes.distance(b.geometry)
        if len(away):
            on = shapes[away == 0]
            i = on.area.idxmax() if len(on) else away.idxmin()      # the largest, if they overlap
            m2, far = shapes.geometry.loc[i].area, float(away[i])
            row.update(m2=round(m2), metres_away=round(far, 1))
            if far > cfg["find_m"]:
                row["why"] = f"the nearest outline is {far:.0f} m from its position"
            elif m2 < cfg["min_outline_m2"]:
                row["why"] = f"the outline there has only {m2:.0f} m²"
            else:
                row.update(status="overture", row=i)
        else:
            row["why"] = "there are no outlines near"
        rows.append(row)
    return pd.DataFrame(rows).astype({"row": object})
